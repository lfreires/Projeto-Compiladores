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
| Backend com `CERTIFICATE_VERIFY_FAILED ... Authority Key Identifier` | KI-01 | Corrigido na FT-001 WS-A; até lá o backend não conecta ao broker |
| `mqtt_connected: false` | Broker parado ou senha diferente | `docker compose ... ps` e conferir `infra/local/.env` |
