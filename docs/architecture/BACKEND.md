# Backend — arquitetura

**Stack:** Python 3.13 · FastAPI · Pydantic 2 · SQLAlchemy 2 (async) + Alembic · aiomqtt · sse-starlette · aiosmtplib · uv (D-005, D-006).
**Contratos:** consome [MQTT v1](../../contracts/mqtt/README.md); expõe a [API](../../contracts/api/README.md).

## 1. Módulos (monólito modular)

```text
backend/app/
├── main.py                  composição: routers, consumidor MQTT, /api/health, /api/stream
├── cli.py                   script de contas (python -m app.cli)
├── core/                    config (variáveis de ambiente), db (engine/sessão), bus (avisos SSE)
├── contracts/mqtt_v1.py     modelos Pydantic espelhando o JSON Schema
└── modules/
    ├── auth/                usuários, sessão, papéis, limite de tentativas, auditoria (FT-003)
    ├── ingest/              consumidor MQTT + handlers por tipo de mensagem
    ├── devices/             estado conhecido da central e das zonas + frescor; API
    ├── events/              histórico imutável; API
    ├── incidents/           regras puras (rules.py) + aplicação (service.py); API
    ├── notifications/       montagem e envio do alerta, registro único por alerta
    └── stats/               consultar_eventos e calcular_estatisticas (FT-005); viradas de condição
```

Regra de dependência: `ingest` orquestra os demais; `devices`, `events`, `incidents` e
`notifications` não se importam entre si, exceto modelos de leitura para a API.
`auth` é usado pelas rotas de todos os módulos (dependência `current_user`), mas não importa nenhum deles.
`stats` só lê `events`, `incidents` e `condition_changes`; `ingest` grava as viradas de condição.
Módulo futuro: `assistant` (FT-007), que chamará as funções de `stats`.
Consultas SQL equivalentes a cada estatística: [STATISTICS.md](STATISTICS.md).

## 2. Ingestão

- Um único consumidor MQTT (`MqttListener`), reconexão com espera progressiva até 30 s.
- Para cada mensagem: valida com o modelo do contrato → confere `device_id` do payload com o do
  tópico → abre **uma transação** → handler. Mensagem inválida é descartada, registrada em log e
  contada em `/api/health` (`rejected_messages`); nunca derruba o consumidor.
- Processamento sequencial: não há corrida entre handlers.

| Mensagem | Efeito |
|---|---|
| `event` | Insere com `event_uid` único (repetido → ignorado); aplica regras de incidente; dispara alerta se for novo disparo ou nova zona |
| `state` | Substitui o retrato só se `(boot_id, seq)` for mais novo; atualiza as 4 zonas |
| `status` | Online/offline; ignora LWT de boot anterior; registra `device_online`/`device_offline` no histórico |
| `diag` | Guarda o último diagnóstico |

Todas atualizam `last_seen_at`.

## 2.1 Comandos (FT-002)

Módulo `commands`: `rules.py` (ciclo de vida puro), `service.py` (criar/publicar, aplicar respostas,
vencer), `router.py` (API v0.2).

- **Criação:** valida o pedido, grava o comando e só confirma a transação depois que o broker
  aceitou a publicação (QoS 1, sem retenção). Broker fora → 503 e nada gravado.
- **Idempotência:** o `cmd_id` vem do painel; o mesmo pedido devolve o comando existente sem
  republicar (RF-19).
- **Um pendente por central:** garantido por índice único parcial no banco
  (`status IN ('PENDING','FORWARDED')`), não só por código — duas requisições simultâneas não passam.
- **Respostas (`cmd_result`):** aplicadas por `rules.apply_result`; a primeira resposta terminal
  vale, respostas atrasadas são ignoradas.
- **Vencimento:** tarefa em segundo plano, a cada 1 s, marca `NO_RESPONSE` (`gateway_silent`) nos
  comandos sem resultado após `expires_at` (15 s, D-015) e avisa o painel pelo SSE `command`.

## 2.2 Autenticação (FT-003)

Módulo `auth`: `passwords.py` (Argon2id), `limiter.py` (tentativas), `service.py` (contas, sessão,
auditoria; sem FastAPI), `deps.py` (`current_user`, `require_admin`, cookie), `router.py` (login,
saída, `me`, auditoria). Decisões D-019 a D-022.

- **Guarda:** `main.py` inclui os routers de dados com `dependencies=[Depends(current_user)]`; só
  `health`, `auth/login` e `auth/logout` ficam abertos. Um teste falha se surgir rota nova sem guarda.
- **Sessão:** token aleatório de 256 bits no cookie `HttpOnly`; o banco guarda só o SHA-256 dele
  (`user_sessions`). Validade de 12 h renovada pelo uso, no máximo uma escrita por minuto.
  Trocar a senha ou desativar a conta apaga as sessões do usuário.
- **Login:** mesma resposta e mesmo custo de tempo para usuário inexistente, senha errada ou conta
  desativada (hash fictício). Hash antigo é refeito com os parâmetros atuais no login.
- **Tentativas:** 5 falhas em 15 min por usuário ou por IP → 429. Fica na memória do processo:
  vale para uma instância; com várias (FT-008) teria de ir para o banco.
- **Desarme:** a senha do próprio usuário é conferida antes de qualquer regra de comando; errada →
  403, nada gravado nem publicado. `requested_by` = `username`.
- **Papéis:** `diag` só para `admin`; `/api/audit` exige `admin`.
- **Tempo real:** o stream exige sessão e a reconfere a cada 60 s.

## 3. Incidentes

Regras em `modules/incidents/rules.py` (puras e testadas) — tabela em
[FT-001](../../specs/features/FT-001-fluxo-vertical.md#regras-do-backend). Um incidente = um disparo.

## 4. Frescor (RF-25)

`stale = !online || agora - last_seen_at > STALE_AFTER_S` (75 s = 2,5 × período do `diag`).
Calculado na leitura, não armazenado.

## 5. Notificações

- Disparadas fora da transação de ingestão (falha de SMTP não afeta o registro do evento).
- Restrição única `(incident_id, kind, zone, channel)` impede duplicidade (RF-30).
- Status `pending → sent | failed`, com erro registrado.
- Conteúdo: [`notifications/email.py`](../../backend/app/modules/notifications/email.py) (RF-29).

## 6. Tempo real

`GET /api/stream` (Server-Sent Events) envia apenas avisos (`event`, `state`, `status`, `diag`,
`command`) com `device_id`; o painel rebusca pela API. Perder um aviso só atrasa a atualização.
Exige sessão (FT-003).

## 7. Configuração

Somente variáveis de ambiente (`app/core/config.py`). Nenhum valor sensível em arquivo versionado.

## 8. Problemas conhecidos

| ID | Descrição | Tratamento |
|---|---|---|
| KI-01 | ~~Python 3.13 rejeitava o certificado de desenvolvimento do broker ("Missing Authority Key Identifier").~~ | **Resolvido (FT-001 WS-A):** `tools/dev_setup.py` gera SKI/AKI; regenerar com `--force-certs`. |
| KI-02 | O backend precisa rodar em contêiner Linux: `aiomqtt` não funciona com o event loop padrão do Windows. | Documentado; `docker compose` é o caminho oficial. |
