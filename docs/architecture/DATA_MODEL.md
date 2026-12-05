# Modelo de dados

Fonte de verdade: modelos SQLAlchemy em `backend/app/modules/*/models.py` e migrações Alembic em
`backend/migrations/versions/`. Este documento explica o porquê.

```mermaid
erDiagram
  devices ||--o{ zone_status : "4 zonas"
  devices ||--o{ events : registra
  devices ||--o{ incidents : sofre
  incidents ||--o{ events : agrupa
  incidents ||--o{ notifications : gera
  users ||--o{ user_sessions : abre

  devices {
    string id PK "device_id do contrato"
    bool online
    timestamptz last_seen_at "base do frescor"
    int boot_id
    string central_state "último retrato"
    bool degraded
    int state_boot_id "ordem do retrato"
    int state_seq
    jsonb last_diag
  }
  zone_status {
    string device_id PK
    smallint zone PK "1..4"
    string state
    bool al
    bool deg
    bool fault
  }
  events {
    bigint id PK
    string event_uid UK "device:boot:seq"
    string type
    smallint zone
    string zone_state
    string origin "debug | fpga | backend"
    bool test
    timestamptz device_ts "relógio da ESP32"
    timestamptz received_at "relógio do backend"
    int incident_id FK
    jsonb payload "mensagem original"
  }
  incidents {
    int id PK
    string status "OPEN | CLOSED"
    smallint_array zones
    bool confirmed
    bool degraded
    bool test
  }
  notifications {
    int id PK
    int incident_id FK
    string kind "opened | zone_added"
    smallint zone
    string channel
    string status "pending | sent | failed"
  }
  users {
    int id PK
    string username UK "minúsculas"
    string role "admin | morador"
    string password_hash "Argon2id"
    bool active
  }
  user_sessions {
    string token_hash PK "SHA-256 do token do cookie"
    int user_id FK
    timestamptz last_used_at
    timestamptz expires_at "último uso + 12 h"
  }
  audit_log {
    bigint id PK
    timestamptz at
    string username "texto: guarda também tentativas de usuário inexistente"
    string action
    string target
    bool success
    jsonb detail "nunca senha"
  }
  condition_changes {
    int id PK
    string device_id FK
    smallint zone "null = central"
    string condition "degraded | fault"
    bool active
    bool test
    timestamptz at
  }
```

`commands` (FT-002) e `audit_log` guardam o usuário como texto (`requested_by`, `username`), sem
chave estrangeira: o histórico continua legível mesmo se a conta for desativada.

## Decisões

| Tema | Decisão | Motivo |
|---|---|---|
| Deduplicação | `events.event_uid` único | QoS 1 entrega "pelo menos uma vez" |
| Dois horários | `device_ts` e `received_at` | RF-21; relógio da ESP32 pode estar ausente (`null`) |
| Estado atual | Colunas em `devices` + `zone_status` | Leitura rápida do painel sem varrer eventos |
| Histórico | `events` imutável com `payload` original | Auditoria e reprocessamento |
| Disparos | Contagem de `incidents` | RF-22: confirmação não conta novo disparo |
| Testes | `test` em `events` e `incidents` | RF-24: excluir de estatísticas |
| Antirrepetição | Única `(incident_id, kind, zone, channel)` | RF-30 |
| Senhas | Só hash Argon2id em `users.password_hash` | CA-8 da FT-003 |
| Sessões | Só o hash do token em `user_sessions` | Vazamento do banco não entrega sessões válidas |
| Tempo degradado e em falha | Viradas em `condition_changes`, gravadas ao processar `state` | O firmware não gera evento quando só essas flags mudam; base da FT-005 ([STATISTICS.md](STATISTICS.md)) |

`commands` (FT-002): um registro por pedido de arme/desarme com status, motivo, horários de
emissão, validade, repasse e conclusão e o estado efetivo informado pela central. Índice único
parcial `uq_command_one_pending_per_device` impede dois comandos pendentes na mesma central.

Tabelas futuras: `contacts` (FT-006).

Migrações: toda alteração de modelo vem com migração Alembic (`uv run alembic revision --autogenerate`) revisada à mão.
