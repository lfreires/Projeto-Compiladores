# Cria uma conta do painel na VM da GCP (FT-008).
#   .\tools\gcp_create_user.ps1 admin -Papel admin -Nome "Administrador"
# A senha e digitada aqui, sem eco. Ela vai para a VM num arquivo temporario copiado pelo tunel do
# IAP (o PuTTY do gcloud no Windows nao repassa a entrada padrao de forma confiavel) e o arquivo e
# apagado nas duas pontas. Nunca aparece na linha de comando nem em log.
param(
    [Parameter(Mandatory = $true)][string]$Usuario,
    [ValidateSet("admin", "morador")][string]$Papel = "morador",
    [string]$Nome = $Usuario
)
$ErrorActionPreference = "Stop"

if ($Usuario -notmatch '^[a-z0-9._-]{3,32}$') { throw "usuario invalido (letras minusculas, numeros, . _ -)" }
if ($Nome -notmatch '^[\w .-]{1,60}$') { throw "nome invalido" }

$tf = Join-Path (Resolve-Path (Join-Path $PSScriptRoot "..")).Path "infra\gcp\terraform"
$projeto = & terraform "-chdir=$tf" output -raw project_id
$zona = & terraform "-chdir=$tf" output -raw zone
if (-not $projeto -or -not $zona) { throw "saidas do Terraform nao encontradas" }

function Read-Senha([string]$rotulo) {
    $seguro = Read-Host -AsSecureString $rotulo
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($seguro)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
}

$senha = Read-Senha "Senha para '$Usuario' (minimo 8 caracteres)"
if ($senha.Length -lt 8) { throw "a senha precisa ter pelo menos 8 caracteres" }
if ($senha -ne (Read-Senha "Repita a senha")) { throw "as senhas nao conferem" }

$alvo = @("--zone", $zona, "--project", $projeto, "--tunnel-through-iap", "--quiet",
          "--strict-host-key-checking=no")
$nomeArquivo = "conta-" + [guid]::NewGuid().ToString("N")
$local = Join-Path $env:TEMP $nomeArquivo
$remotoArquivo = "/tmp/$nomeArquivo"
try {
    [IO.File]::WriteAllText($local, "$senha`n")   # UTF-8 sem BOM
    $senha = $null
    gcloud compute scp $local "central:$remotoArquivo" @alvo
    if ($LASTEXITCODE -ne 0) { throw "copia para a VM falhou" }
} finally {
    if (Test-Path $local) { Remove-Item -Force $local }
}

$remoto = "chmod 600 $remotoArquivo; cd /opt/central && " +
          "sudo docker compose exec -T backend python -m app.cli create-user $Usuario " +
          "--role $Papel --name '$Nome' --password-stdin < $remotoArquivo; " +
          "rc=`$?; shred -u $remotoArquivo; exit `$rc"
gcloud compute ssh central @alvo --command $remoto
if ($LASTEXITCODE -ne 0) { throw "criacao da conta falhou (codigo $LASTEXITCODE)" }
