# Ambiente local

## Pré-requisitos

Windows 11 com Docker Desktop, [uv](https://docs.astral.sh/uv/), Node 22 + pnpm, VS Code com
PlatformIO IDE. A ESP32 e o PC na **mesma rede Wi-Fi**.

## Primeira vez

Na pasta principal do repositório:

```powershell
uv run tools/dev_setup.py
```

Gera senhas, CA, certificado do broker (com o IP do PC na rede) e `firmware/esp32/include/secrets.h`.
Depois edite **somente** `WIFI_SSID` e `WIFI_PASSWORD` no `secrets.h`.

## Subir o ambiente

```powershell
docker compose -f infra/local/docker-compose.yml --env-file infra/local/.env up -d --build
```

| Endereço | O quê |
|---|---|
| http://localhost:8000/docs | API (Swagger) |
| http://localhost:8000/api/health | Saúde do backend (`mqtt_connected`) |
| http://localhost:8025 | Caixa de e-mails de teste (Mailpit) |
| http://localhost:5173 | Painel (`cd frontend; pnpm dev`) |

## Contas do painel (FT-003)

O painel e a API exigem login. Contas só são criadas pelo script (D-021); a senha é pedida no
terminal, sem eco, com no mínimo 8 caracteres:

```powershell
docker compose -f infra/local/docker-compose.yml --env-file infra/local/.env exec backend python -m app.cli create-user ana --role admin --name "Ana"
docker compose -f infra/local/docker-compose.yml --env-file infra/local/.env exec backend python -m app.cli create-user bruno --role morador --name "Bruno"
```

Outros comandos: `set-password <usuário>` (encerra as sessões abertas), `disable-user`,
`enable-user` e `list-users`. Papéis: `admin` vê também o diagnóstico e a auditoria; `morador`
vê o painel e arma/desarma (D-022). No Swagger (`/docs`), faça `POST /api/auth/login` antes das
outras chamadas: o navegador guarda o cookie.

No ambiente local o cookie vai sem `Secure` (`SESSION_COOKIE_SECURE=false`), porque o acesso é
HTTP; fora dele o padrão é `true`.

## Simular um gateway (sem ESP32)

```powershell
uv run tools/simulate_device.py                                  # console interativo (digite help)
uv run tools/simulate_device.py --run "press 1; wait 1; press 2; disarm"
```

Publica como `central-sim`, com os mesmos gatilhos do console do firmware, mais `replay`
(reenvia o último evento com o mesmo `seq`) e `offline` (derruba a conexão para o broker publicar o LWT).
Também responde a comandos do painel/API como a central simulada: `reply accept` (padrão),
`reply refuse` ou `reply silent` (gateway responde `NO_RESPONSE` após 3 s).

## Testes de integração do backend

```powershell
cd backend
$env:TEST_DATABASE_URL = "postgresql+asyncpg://perimeter:<POSTGRES_PASSWORD do .env>@localhost:5432/perimeter_test"
uv run pytest
```

Sem a variável, os testes de integração são ignorados e só rodam unitários e de contrato.

## Parar

```powershell
docker compose -f infra/local/docker-compose.yml --env-file infra/local/.env down
```

Acrescente `-v` para apagar também banco e dados do broker (irreversível).

## Problemas comuns

| Sintoma | Causa | Solução |
|---|---|---|
| Avisos do Mosquitto sobre dono/permissão de `acl`/`passwd` | Arquivos montados do Windows | Esperado no ambiente local; não impede o funcionamento |
| ESP32 não conecta ao broker | IP do PC mudou ou firewall | Rode `uv run tools/dev_setup.py` de novo (regera certificado se o IP mudou), regrave a ESP32 e libere a porta 8883 no Firewall do Windows |
| Backend com `CERTIFICATE_VERIFY_FAILED ... Authority Key Identifier` | Certificados gerados antes da correção do KI-01 | `uv run tools/dev_setup.py --force-certs` e reiniciar `mosquitto` e `backend` (regrave a ESP32: a CA muda) |
| `mqtt_connected: false` | Broker parado ou senha diferente | `docker compose ... ps` e conferir `infra/local/.env` |
