# Contexto do sistema e fluxos

## Componentes

| Componente | Tecnologia | Onde roda (E1) | Onde roda (alvo) |
|---|---|---|---|
| Central | Basys 3 (VHDL, Vivado) | — (Etapa 2) | Maquete |
| Gateway | ESP32 WROOM-32, Arduino, PlatformIO | Bancada | Maquete |
| Broker | Mosquitto 2 (TLS 8883) | Docker no PC | VM na GCP (P-03) |
| Backend | Python 3.13, FastAPI | Docker no PC | GCP (P-03) |
| Banco | PostgreSQL 17 | Docker no PC | GCP (P-03) |
| E-mail | SMTP (Mailpit local) | Docker no PC | Provedor real (P-05) |
| Painel | React + Vite + shadcn/ui | Navegador | Hospedagem estática na GCP |

## Fronteiras de confiança

```mermaid
flowchart TB
  subgraph T0["Confiável: hardware local"]
    FPGA[Basys 3]
    ESP[ESP32]
  end
  subgraph T1["Rede local / internet (não confiável)"]
    NET((Wi-Fi / Internet))
  end
  subgraph T2["Servidor (confiável após autenticação)"]
    BRK[Broker + ACL]
    BE[Backend]
    DB[(Banco)]
  end
  subgraph T3["Cliente (não confiável)"]
    WEB[Navegador]
  end
  FPGA --- ESP
  ESP -- "TLS + usuário/senha por dispositivo" --> NET --> BRK
  BRK -- "TLS + usuário backend" --> BE --> DB
  WEB -- "HTTPS + sessão (FT-003)" --> BE
```

Toda entrada que cruza uma fronteira é validada contra o contrato (schema) antes de ser usada.

## Fluxo 1 — disparo (FT-001)

```mermaid
sequenceDiagram
  autonumber
  participant SRC as Debug Source<br/>(futuro: FPGA)
  participant GW as Gateway ESP32
  participant BR as Broker
  participant BE as Backend
  participant DB as PostgreSQL
  participant UI as Painel
  participant MAIL as E-mail
  SRC->>GW: retrato (zona 1 = AL_NORMAL)
  GW->>GW: compara com retrato anterior → 1 evento
  GW->>BR: event (QoS 1) + state (QoS 1, retido)
  BR-->>GW: PUBACK (só então sai da fila)
  BR->>BE: event / state
  BE->>DB: insere evento (único por device:boot:seq)
  BE->>DB: abre/atualiza incidente
  BE-->>UI: SSE "event"
  UI->>BE: GET /api/devices/{id}, /api/events
  BE-)MAIL: alerta (uma vez por incidente/zona)
```

## Fluxo 2 — comando (FT-002)

```mermaid
sequenceDiagram
  autonumber
  participant UI as Painel
  participant BE as Backend
  participant BR as Broker
  participant GW as ESP32
  participant C as Central (debug: resposta artificial)
  UI->>BE: POST comando (ARM/DISARM)
  BE->>BE: autoriza, gera cmd_id e validade
  BE->>BR: cmd (QoS 1, nunca retido)
  BR->>GW: cmd
  GW->>GW: valida validade e cmd_id repetido
  GW->>BR: cmd_result RECEIVED/FORWARDED
  GW->>C: pedido
  C-->>GW: aceito ou recusado
  GW->>BR: cmd_result COMPLETED/CONFIRMED|REFUSED + state
  BR->>BE: resultados
  BE-->>UI: SSE → painel deixa de mostrar "pendente"
  Note over BE: sem COMPLETED no prazo → NO_RESPONSE
```

## Fluxo 3 — perda de conectividade

1. ESP32 cai → broker publica o LWT `status{online:false}` (retido).
2. Backend marca offline e registra evento `device_offline`; painel mostra *offline* e a última atualização.
3. Eventos gerados durante a queda ficam na fila da ESP32 (limite: [FIRMWARE.md](FIRMWARE.md#5-fila-de-saída-outbox)).
4. Reconexão → `status{online:true}`, `state` atual e entrega da fila; o backend descarta repetidos.
