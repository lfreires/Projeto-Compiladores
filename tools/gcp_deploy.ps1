# Implanta a central na VM da GCP (FT-008, D-035) pelo tunel do IAP.
#   .\tools\gcp_deploy.ps1            build do painel, pacote, copia e docker compose up na VM
#   .\tools\gcp_deploy.ps1 -SemBuild  reaproveita o frontend/dist ja gerado
# Pre-requisitos: terraform apply feito, uv run tools/gcp_setup.py, gcloud autenticado.
param([switch]$SemBuild)
$ErrorActionPreference = "Stop"

$raiz = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$gcp = Join-Path $raiz "infra\gcp"
$tf = Join-Path $gcp "terraform"

function Get-TfOutput([string]$nome) {
    $valor = & terraform "-chdir=$tf" output -raw $nome
    if ($LASTEXITCODE -ne 0 -or -not $valor) { throw "Saida '$nome' do Terraform nao encontrada (rode o apply)." }
    return $valor
}

$projeto = Get-TfOutput "project_id"
$zona = Get-TfOutput "zone"
$host_publico = Get-TfOutput "host"

foreach ($f in @(".env", "generated\server.crt", "generated\server.key", "generated\passwd", "generated\ca.crt")) {
    if (-not (Test-Path (Join-Path $gcp $f))) { throw "Falta infra\gcp\${f}: rode uv run tools/gcp_setup.py" }
}
if ((Get-Content (Join-Path $gcp ".env")) -notcontains "PUBLIC_HOST=$host_publico") {
    throw "infra\gcp\.env nao corresponde ao IP atual ($host_publico): rode uv run tools/gcp_setup.py"
}

if (-not $SemBuild) {
    Push-Location (Join-Path $raiz "frontend")
    try { pnpm build; if ($LASTEXITCODE -ne 0) { throw "build do painel falhou" } } finally { Pop-Location }
}

# Monta o pacote numa pasta temporaria (a CA privada, ca.key, nunca sai do PC).
$stage = Join-Path $env:TEMP "central-deploy"
if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
New-Item -ItemType Directory -Force "$stage\mosquitto", "$stage\generated", "$stage\backend", "$stage\site" | Out-Null

Copy-Item "$gcp\compose\docker-compose.yml", "$gcp\compose\Caddyfile", "$gcp\.env" $stage
Copy-Item "$raiz\infra\local\mosquitto\mosquitto.conf", "$raiz\infra\local\mosquitto\acl" "$stage\mosquitto"
Copy-Item "$gcp\generated\ca.crt", "$gcp\generated\server.crt", "$gcp\generated\server.key", "$gcp\generated\passwd" "$stage\generated"
foreach ($item in @("Dockerfile", "pyproject.toml", "uv.lock", "alembic.ini", "migrations", "app")) {
    Copy-Item -Recurse "$raiz\backend\$item" "$stage\backend"
}
Get-ChildItem -Recurse -Directory -Force "$stage\backend" -Filter "__pycache__" | Remove-Item -Recurse -Force
Copy-Item -Recurse "$raiz\frontend\dist\*" "$stage\site"

$pacote = Join-Path $env:TEMP "central.tgz"
if (Test-Path $pacote) { Remove-Item -Force $pacote }
tar -czf $pacote -C $stage .
if ($LASTEXITCODE -ne 0) { throw "falha ao empacotar" }
Remove-Item -Recurse -Force $stage
Write-Host ("Pacote: {0:N1} MB" -f ((Get-Item $pacote).Length / 1MB))

$alvo = @("--zone", $zona, "--project", $projeto, "--tunnel-through-iap")
gcloud compute scp $pacote "central:/tmp/central.tgz" @alvo
if ($LASTEXITCODE -ne 0) { throw "copia para a VM falhou" }

$remoto = @(
    "set -e",
    "cd /opt/central",
    "sudo rm -rf backend site",
    "sudo tar -xzf /tmp/central.tgz -C /opt/central --no-same-owner --no-same-permissions --no-overwrite-dir",
    "rm -f /tmp/central.tgz",
    "sudo chmod -R go-w /opt/central && sudo chmod 755 /opt/central",
    "sudo chmod 600 .env",
    # Mosquitto roda como uid 1883: chave, senhas e ACL so para ele.
    "sudo chown 1883:1883 generated/server.key generated/passwd mosquitto/acl",
    "sudo chmod 600 generated/server.key generated/passwd mosquitto/acl",
    # --force-recreate: os arquivos e a pasta site foram substituidos; conteineres antigos
    # continuariam presos as versoes apagadas (bind mount aponta para o arquivo antigo).
    "sudo docker compose up -d --build --force-recreate --remove-orphans",
    "sudo docker image prune -f >/dev/null",
    "sudo docker compose ps"
) -join " && "
gcloud compute ssh central @alvo --command $remoto
if ($LASTEXITCODE -ne 0) { throw "implantacao na VM falhou" }
Remove-Item -Force $pacote

Write-Host ""
Write-Host "Painel: https://$host_publico"
Write-Host "Broker: ${host_publico}:8883 (TLS, CA em infra\gcp\generated\ca.crt)"
