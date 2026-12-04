# FT-004 — Eventos artificiais avançados e diagnóstico

| Campo | Valor |
|---|---|
| Status | DRAFT |
| Requisitos | RF-06 e RF-07 (lado do painel), RF-15, RF-25 |
| Depende de | FT-001; decisão **P-07** |

## Objetivo
Exercitar, sem FPGA, todos os estados que a central poderá reportar: degradação, falhas,
isolamento, alarmes simultâneos, recuperação, perda de conexão.

## Escopo preliminar
- Firmware (Debug Source): cenários prontos via console (`scenario simultaneous`, `scenario degraded 3`, `fault <zona> <codigo> on|off`, `isolate <zona>`, `recover`).
- Painel: estados de manutenção (isolada, falha, degradada) e tela **Diagnóstico** (`diag`, reset, fila, reconexões).
- Backend: eventos `fault` no histórico.

## Decisão pendente (P-07)
Gatilhos: só console serial (proposta), botões extras ou combinações de botões.
