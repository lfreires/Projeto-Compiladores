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

## 2. Alvo na GCP (FT-008 — decisão pendente P-03)

Restrições já conhecidas (D-009):
- A GCP não oferece broker MQTT gerenciado (Cloud IoT Core foi descontinuado em 2023; Pub/Sub não é MQTT).
  O broker precisa de TCP persistente → roda em **VM do Compute Engine**.
- O mesmo `docker compose` pode ser levado a uma VM, o que mantém local e nuvem idênticos.

Topologias candidatas (custos a confirmar na documentação oficial durante a FT-008):

| Opção | Componentes | Prós | Contras |
|---|---|---|---|
| A — VM única | Compute Engine com o compose (broker, backend, Postgres) + painel estático | Mais barata (VM pequena com faixa gratuita em algumas regiões dos EUA), idêntica ao local | Memória apertada; backup do banco manual |
| B — Gerenciada | VM só do broker + Cloud Run (backend) + Cloud SQL | Mais "nuvem" para o portfólio | Custo mensal maior; backend no Cloud Run precisa ficar sempre ativo para consumir MQTT |

Requisitos para qualquer opção:
- Orçamento com alertas na conta de faturamento. **Alertas avisam, não interrompem cobranças.**
- Inventário de recursos e procedimento de encerramento documentados (`docs/operations/`).
- Infraestrutura como código (Terraform) com variáveis sensíveis fora do Git.
- Nada é provisionado, habilitado ou implantado sem autorização explícita do usuário.
