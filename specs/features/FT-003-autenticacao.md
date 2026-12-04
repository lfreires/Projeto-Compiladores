# FT-003 — Autenticação e autorização

| Campo | Valor |
|---|---|
| Status | DRAFT |
| Requisitos | RF-16 (usuário), RF-20, RF-34 |
| Depende de | FT-001; decisão **P-04** |

## Objetivo
Somente usuários autenticados acessam o painel e a API; ações sensíveis (desarme) exigem confirmação.

## Escopo preliminar
- Login no painel; sessão/token na API; papéis mínimos (`admin`, `morador`).
- Auditoria de quem pediu cada comando (`audit_log`).
- Mesmas regras para texto, voz e agente de IA.

## Decisão pendente (P-04)
Firebase Authentication / Identity Platform (gerenciado, integra com GCP) x autenticação própria
(JWT + senha com hash). Critérios: custo, segurança, esforço, explicabilidade na arguição.
