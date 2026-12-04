# FT-002 — Comandos de arme e desarme

| Campo | Valor |
|---|---|
| Status | DRAFT |
| Requisitos | RF-13 (comandos antigos), RF-18, RF-19, RF-20 |
| Contratos | MQTT v1 `cmd` e `cmd_result` (já especificados); API: novos endpoints (a definir) |
| Depende de | FT-001; FT-003 para o desarme autenticado |

## Objetivo
Do painel, pedir arme/desarme e acompanhar *pendente → confirmado | recusado | sem confirmação*,
com a resposta artificial do Debug Source no lugar da Basys 3.

## Escopo preliminar
- Backend: módulo `commands` (tabela `commands`, `cmd_id` UUID, validade curta, estado desejado separado do confirmado, timeout `NO_RESPONSE`, idempotência por `cmd_id`).
- Firmware: assina `cmd`; recusa expirado (`EXPIRED`) e repetido (`DUPLICATE`, devolvendo o resultado conhecido); publica `RECEIVED`; Debug Source responde `COMPLETED` conforme modo de resposta do console (`reply accept|refuse|silent`).
- Painel: botões Armar/Desarmar, diálogo de confirmação no desarme, indicação de pendência.

## Pontos a decidir antes de READY
- Validade padrão do comando e prazo de `NO_RESPONSE` (proposta: 15 s e 10 s).
- Relógio: a ESP32 avalia `expires_at` com SNTP; sem relógio sincronizado, recusa (`INVALID`)?

## Critérios de aceitação (preliminares)
- Comando vencido nunca é executado; comando repetido não executa duas vezes.
- Após reboot da ESP32, nenhum comando antigo é executado.
- Painel nunca mostra o estado pedido como se fosse o confirmado.
