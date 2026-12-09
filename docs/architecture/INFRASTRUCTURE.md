# Infraestrutura

## 1. Ambiente local (Etapa 1 — atual)

Definido em [`infra/local/docker-compose.yml`](../../infra/local/docker-compose.yml). Operação: [LOCAL_ENVIRONMENT.md](../operations/LOCAL_ENVIRONMENT.md).

| Serviço | Imagem | Porta no PC | Exposição |
|---|---|---|---|
| `mosquitto` | `eclipse-mosquitto:2.0.20` | 8883 (TLS) | **Rede local** (a ESP32 precisa alcançar) |
| `postgres` | `postgres:17-alpine` | 5432 | Só `127.0.0.1` |
| `mailpit` | `axllent/mailpit` | 8025 (web), 1025 (SMTP) | Só `127.0.0.1` |
| `backend` | build de `backend/` | 8000 | Só `127.0.0.1` |
| painel | `pnpm dev` (fora do Docker) | 5173 | Local; `--host` para testar no celular |

Segredos e certificados são gerados por `tools/dev_setup.py` em `infra/local/.env` e
`infra/local/generated/` (fora do Git).

## 2. GCP (FT-008, D-035)

Uma VM `e2-micro` em `us-east1` roda o mesmo conjunto do ambiente local em
[`infra/gcp/compose`](../../infra/gcp/compose/docker-compose.yml), com o Caddy na frente do painel e
da API. Infraestrutura em Terraform ([`infra/gcp/terraform`](../../infra/gcp/terraform/main.tf)).
Operação: [GCP.md](../operations/GCP.md); encerramento: [GCP_TEARDOWN.md](../operations/GCP_TEARDOWN.md).

| Serviço | Porta pública | Observação |
|---|---|---|
| `caddy` | 80, 443 | Painel estático + `/api` na mesma origem; HTTPS automático para `<ip>.sslip.io` |
| `mosquitto` | 8883 (TLS) | CA própria da nuvem (`tools/gcp_setup.py`), separada da local |
| `backend` | — | Atrás do Caddy; `SESSION_COOKIE_SECURE=true` |
| `postgres` | — | Volume na VM; backup manual por `pg_dump` |
| `mailpit` | — | Só `127.0.0.1` da VM, por túnel SSH (e-mail real na FT-006) |

Por que assim (D-009, D-035):
- A GCP não oferece broker MQTT gerenciado (Cloud IoT Core foi descontinuado em 2023; Pub/Sub não é
  MQTT). O broker precisa de TCP persistente, então roda numa VM do Compute Engine.
- Uma VM só, com o mesmo `docker compose`, mantém local e nuvem idênticos e cabe na faixa gratuita
  (paga-se só o IP externo, ≈ US$ 3,65/mês). A opção gerenciada (Cloud Run + Cloud SQL) custaria
  bem mais e exigiria o backend sempre ativo para consumir o MQTT.
- Rede própria (`central-vpc`), sem as regras padrão da rede `default`; SSH só pelo IAP.
- Orçamento de R$ 60/mês (≈ US$ 10) com alertas. **Alertas avisam, não interrompem cobranças.**
