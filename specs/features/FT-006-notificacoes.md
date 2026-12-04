# FT-006 — Notificações multicanal

| Campo | Valor |
|---|---|
| Status | DRAFT |
| Requisitos | RF-27, RF-28, RF-29, RF-30 |
| Depende de | FT-001; decisão **P-05** |

## Objetivo
Alertar por dois canais distintos (ou dois contatos), sem duplicidade nem excesso.

## Escopo preliminar
- E-mail real (provedor SMTP/API a escolher) + segundo canal.
- Cadastro de contatos e canais (tela Configurações).
- Antirrepetição já existente (restrição única) + limite de frequência por incidente.

## Decisão pendente (P-05)
Segundo canal: Telegram (gratuito, API simples), WhatsApp (exige aprovação/Business API),
SMS (custo por mensagem). Critérios: custo, aprovação externa, confiabilidade, demonstrabilidade.
