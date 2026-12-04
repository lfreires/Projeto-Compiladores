# SDD — Documento de design do software

Ponto de entrada da arquitetura. Cada seção aponta para o documento que é fonte de verdade.

| Documento | Conteúdo |
|---|---|
| [SYSTEM_CONTEXT.md](SYSTEM_CONTEXT.md) | Componentes, fronteiras de confiança e fluxos principais |
| [FIRMWARE.md](FIRMWARE.md) | Gateway ESP32: módulos, tarefas, fila, watchdog, Debug Source |
| [BACKEND.md](BACKEND.md) | FastAPI: módulos, ingestão, incidentes, frescor, notificações, API |
| [FRONTEND.md](FRONTEND.md) | React: telas, organização, estado, design system |
| [DATA_MODEL.md](DATA_MODEL.md) | Tabelas e relacionamentos |
| [INFRASTRUCTURE.md](INFRASTRUCTURE.md) | Ambiente local e alvo na GCP |
| [SECURITY.md](SECURITY.md) | Ameaças, TLS, credenciais, ACL, repositório público |
| [`contracts/`](../../contracts/) | Contratos MQTT, API e FPGA (fonte de verdade das interfaces) |
| [DECISIONS.md](../decisions/DECISIONS.md) | Decisões aprovadas e pendentes |

## Visão em uma página

```mermaid
flowchart LR
  subgraph Casa["Casa (alarme local — funciona sozinho)"]
    S[8 sensores<br/>4 zonas] --> F[Basys 3<br/>MEFs + central]
    F --> B[Buzzer / sirene<br/>contramedidas]
  end
  subgraph GW["Gateway"]
    E[ESP32<br/>sem lógica de alarme]
  end
  F <-->|UART/GPIO<br/>contrato FPGA| E
  E <-->|MQTT + TLS<br/>contrato MQTT v1| M[(Broker<br/>Mosquitto)]
  subgraph Cloud["Backend (local hoje, GCP depois)"]
    M <--> API[Backend FastAPI<br/>monólito modular]
    API --> DB[(PostgreSQL)]
    API --> N[Notificações<br/>2 canais]
    API --> AI[Agente IA<br/>funções do backend]
  end
  API <-->|REST + SSE<br/>contrato API| UI[Painel React<br/>PC e celular]
```

## Responsabilidades e limites de confiança

| Camada | Responsável por | Nunca faz |
|---|---|---|
| Basys 3 | Decidir alarme, degradação, prazos e saídas; aceitar ou recusar comandos | Depender de rede |
| ESP32 | Transportar estados, eventos e comandos; fila offline; watchdog; diagnóstico | Calcular estados de MEF ou decidir alarme |
| Broker | Entregar mensagens com autenticação e ACL | Guardar comandos (`cmd` nunca retido) |
| Backend | Validar, deduplicar, persistir, organizar incidentes, notificar, autorizar, calcular estatísticas | Inventar estado; tratar desejado como confirmado |
| Painel | Exibir estado confirmado, frescor e pendências; coletar intenção do usuário | Decidir nada |
| Agente IA | Explicar dados do backend e propor ações | Executar sem autorização, inventar números, impedir disparos |

## Decisões estruturantes

- **Separação da origem dos eventos** (RF-15): firmware tem uma única interface `EventSource`
  com duas implementações (Debug e FPGA). Ambas entregam *retratos* da central; o gateway gera
  eventos comparando retratos. Trocar a origem não altera MQTT, backend ou painel.
- **Snapshot + eventos** (contrato MQTT): `state` retido dá o estado atual a qualquer consumidor;
  `event` dá o histórico. O backend detecta dado desatualizado pelo silêncio do dispositivo.
- **Duas confirmações de comando** (RF-18): recebimento pelo gateway ≠ execução pela central.
- **Monólito modular** (D-005): módulos com fronteiras claras num único processo; sem filas
  externas, microsserviços ou Kubernetes.
