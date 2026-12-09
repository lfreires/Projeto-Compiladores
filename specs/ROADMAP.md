# Roadmap e índice de features

Ciclo de vida: `DRAFT → READY → IN_PROGRESS → IN_REVIEW → VALIDATED → DONE`.
Uma feature só sai de `DRAFT` com spec suficiente, contratos estáveis e critérios verificáveis.

## Etapa 1

| ID | Feature | Depende de | Decisão pendente | Status |
|---|---|---|---|---|
| [FT-001](features/FT-001-fluxo-vertical.md) | Fluxo vertical: botão → painel → e-mail | — | — | DONE |
| [FT-002](features/FT-002-comandos.md) | Comandos de arme e desarme | FT-001 (FT-003 p/ desarme) | — | DONE |
| [FT-003](features/FT-003-autenticacao.md) | Autenticação e autorização | FT-001 | — (D-019 a D-022) | DONE |
| [FT-004](features/FT-004-eventos-artificiais.md) | Eventos artificiais avançados + diagnóstico | FT-001 | — (D-026) | DONE |
| [FT-005](features/FT-005-historico-estatisticas.md) | Histórico filtrável e estatísticas | FT-001 | — (D-023 a D-025) | DONE |
| [FT-006](features/FT-006-notificacoes.md) | Notificações multicanal | FT-001 | P-05 | DRAFT |
| [FT-007](features/FT-007-agente-ia.md) | Agente de IA (texto e voz) | FT-002, FT-003, FT-005 | P-06 | DRAFT |
| [FT-008](features/FT-008-infra-gcp.md) | Infraestrutura na GCP | FT-001, FT-003 | — (D-035) | IN_PROGRESS |
| [FT-009](features/FT-009-interface-fpga.md) | Interface FPGA ↔ ESP32 | FT-001 | — (D-027) | IN_PROGRESS |
| [FT-010](features/FT-010-repositorio-ci.md) | Repositório no GitHub e CI | — | — | READY |
| [FT-011](features/FT-011-central-fpga.md) | Central perimetral na Basys 3 (VHDL) | FT-009 | — (D-028, D-029) | IN_PROGRESS |

## Mapa de paralelismo

```mermaid
flowchart LR
  F1[FT-001] --> F2[FT-002]
  F1 --> F3[FT-003]
  F1 --> F4[FT-004]
  F1 --> F5[FT-005]
  F1 --> F6[FT-006]
  F1 --> F9[FT-009]
  F3 --> F2
  F2 --> F7[FT-007]
  F3 --> F7
  F5 --> F7
  F3 --> F8[FT-008]
  F10[FT-010]
  F9 --> F11[FT-011]
```

- Dentro da FT-001: WS-C (painel) ∥ WS-A → WS-B (backend/simulador e depois firmware).
- Depois da FT-001, podem correr em paralelo: FT-003 ∥ FT-004 ∥ FT-005 ∥ FT-006 ∥ FT-009 (frentes de arquivos disjuntos).
- FT-008 só depois da FT-003: nada vai para a internet sem autenticação.
- FT-010 pode ser feita em paralelo a qualquer feature (só toca `.github/` e documentação de operação).

## Etapa 2 (a especificar)

MEF de zona (×4), MEF central e temporizações, Block Design e IPs, XDC/Tcl, integração dos
sensores, interface física (FT-009), watchdog externo, buzzer/sirene, contramedidas em bancada,
maquete e central de cabos, ensaios de timing e integração.
