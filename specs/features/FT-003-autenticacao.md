# FT-003 — Autenticação e autorização

| Campo | Valor |
|---|---|
| Status | IN_PROGRESS |
| Requisitos | RF-16 (credenciais de usuário separadas das de dispositivo), RF-20 (desarme com confirmação autenticada), RF-34 (mesmas regras para texto, voz e IA) |
| Contratos | [API v0.3 — Autenticação](../../contracts/api/README.md#autenticação-ft-003) e fixtures em `contracts/api/examples/auth/` |
| Depende de | FT-001, FT-002 |
| Decisões | D-019 (login próprio), D-020 (cookie de sessão, 12 h), D-021 (contas por script, senha no desarme), D-022 (papéis) |

## Objetivo
Só pessoas cadastradas usam o painel e a API. Cada comando registra quem pediu, e o desarme exige
a senha de novo. Para a central nada muda: ela continua decidindo sozinha (RNF-01).

## Regras

| Situação | Resultado |
|---|---|
| Qualquer rota `/api/**` sem sessão válida (exceto `health`, `auth/login` e `auth/logout`) | HTTP 401 |
| Usuário ou senha errados | HTTP 401 com a mesma mensagem nos dois casos (não revela se o usuário existe) |
| 5 falhas em 15 min para o mesmo usuário ou o mesmo IP (login ou senha do desarme) | HTTP 429 com `retry_after_s` até a janela esvaziar |
| Login certo | Cookie `perimeter_session` (`HttpOnly`, `SameSite=Strict`, `Path=/api`; `Secure` fora do local) |
| Sessão sem uso por 12 h | Expira; próxima chamada → 401 |
| Sair | Sessão apagada no servidor e cookie removido |
| Senha trocada ou conta desativada pelo script | Todas as sessões daquele usuário encerradas |
| `DISARM` sem `password` | HTTP 422 (junto com a regra do `confirm` da FT-002) |
| `DISARM` com senha errada | HTTP 403, nada criado nem publicado, tentativa na auditoria |
| `requested_by` do comando | Nome do usuário autenticado (substitui `painel`) |
| `morador` | Vê tudo e arma/desarma; `diag` do overview vem `null`; `GET /api/audit` → 403 |
| `admin` | Tudo, inclusive `diag` e auditoria |

Contas: criadas e mantidas só pelo script `python -m app.cli` (D-021). Senha com no mínimo
8 caracteres; nome de usuário `[a-z0-9._-]`, de 3 a 32 caracteres, guardado em minúsculas.

Auditoria (`audit_log`): login certo e errado, bloqueio por excesso de tentativas, saída, comando
pedido (com tipo e `cmd_id`) e senha errada no desarme. Nunca guarda senha.

Proteção contra CSRF: o cookie é `SameSite=Strict` e as rotas que alteram algo só aceitam JSON;
não há CORS liberado.

## Frentes de trabalho

| Frente | Branch | Arquivos/módulos (exclusivos) | Status |
|---|---|---|---|
| WS-A Backend | `ft-003/ws-a-backend` | `backend/**` (módulo `auth`, guarda nas rotas, `commands`), `contracts/api/**`, `infra/local/**`, `docs/architecture/{BACKEND,DATA_MODEL,SECURITY}.md`, `docs/operations/LOCAL_ENVIRONMENT.md` | IN_REVIEW |
| WS-C Painel | `ft-003/ws-c-frontend` | `frontend/**` | TODO |

- **WS-A:** tabelas `users`, `user_sessions`, `audit_log` (migração `0003`); hash Argon2id; limite de
  tentativas; rotas `auth/login`, `auth/logout`, `auth/me` e `audit`; guarda em todas as rotas
  existentes e no SSE; `password` no desarme; `requested_by` = usuário; `diag` por papel; script de contas.
- **WS-C:** tela `/login`; rotas protegidas e volta para a página pedida após o login; 401 em qualquer
  chamada leva ao login; nome, papel e botão Sair no cabeçalho; campo de senha no diálogo de desarme
  (403 e 429 tratados); modo fixtures com login simulado.

## Critérios de aceitação
- [ ] CA-1 Sem login, o painel mostra a tela de login e a API responde 401 (inclusive `/api/stream`).
- [ ] CA-2 Login certo abre o painel; errado mostra uma única mensagem genérica.
- [ ] CA-3 Na 6ª tentativa errada em 15 min: 429 e aviso de espera no painel.
- [ ] CA-4 Sair encerra a sessão: voltar com o navegador não mostra dados e a API responde 401.
- [ ] CA-5 Sessão ociosa além de 12 h expira (teste com o relógio controlado).
- [ ] CA-6 Desarme pede a senha: senha errada → 403 sem comando criado; certa → comando com `requested_by` = usuário.
- [ ] CA-7 Morador arma e desarma, não vê diagnóstico e recebe 403 em `/api/audit`; admin vê os dois.
- [ ] CA-8 Senha guardada só como hash Argon2id; nenhuma senha em log, auditoria ou resposta.
- [ ] CA-9 Trocar a senha ou desativar a conta pelo script derruba as sessões abertas.
- [ ] CA-10 Cookie com `HttpOnly` e `SameSite=Strict`; `Secure` quando `SESSION_COOKIE_SECURE=true`.

## Evidências
| Data | Frente | Comando / procedimento | Resultado |
|---|---|---|---|
| 2026-12-04 | WS-A | `uv run ruff check . ../tools`; `uv run pytest` com `TEST_DATABASE_URL` | ruff limpo; 133 testes. Novos: hash Argon2id e regras de senha, janela do limite de tentativas, 401 em todas as rotas protegidas e no stream (e teste que acusa rota nova sem guarda), fixtures `auth/`, e 14 de integração da API |
| 2026-12-04 | WS-A | Integração (`tests/integration/test_auth_api.py`) | CA-2 cookie e mensagem única · CA-3 6ª tentativa → 429 com `Retry-After` · CA-4 cookie antigo após Sair → 401 · CA-5 relógio avançado: 11 h 59 min renova, 12 h 2 min sem uso → 401 e sessão apagada · CA-6 senha de outra pessoa → 403 sem comando nem publicação; certa → `requested_by` = usuário; 5 senhas erradas no desarme → 429 · CA-7 `diag` `null` para morador, `/api/audit` 403 · CA-8 só `$argon2id$`, nenhuma senha na auditoria nem no `cmd` publicado · CA-9 troca de senha e desativação derrubam sessões · CA-10 `HttpOnly`, `SameSite=strict`, `Path=/api`, `Max-Age=43200`, `Secure` conforme a configuração |
| 2026-12-04 | WS-A | Migração `0003` no backend do Docker; `alembic check` | Upgrade 0002 → 0003 aplicado; modelos e migração sem diferença |
| 2026-12-04 | WS-A | Backend do Docker com `curl` e conta temporária (senha aleatória por `--password-stdin`, depois desativada) | Sem sessão: `devices` e `stream` 401, `health` 200 · login errado 401 genérico · login certo 200 com cookie `HttpOnly; Max-Age=43200; Path=/api; SameSite=strict` (local sem `Secure`) · `me`, `devices` e `stream` 200 · desarme com senha errada 403 · auditoria `disarm_password_failed`, `login`, `login_failed` · Sair 204 e depois 401 |
| 2026-12-05 | WS-A | Revisão cruzada: 4 apontamentos reproduzidos e corrigidos; `tests/integration/test_auth_hardening.py` (8 dos 11 casos falham no código anterior) | 422 só com `type`, `loc` e `msg` (sem `input`/`ctx`): senha nunca volta no login nem no desarme (CA-8) · tentativas em andamento contam no limite: 12 logins errados simultâneos → 5×401 e 7×429 (CA-3) · renovação da sessão aplicada por middleware a qualquer resposta (403, 404, SSE) · stream autentica com conexão devolvida ao pool antes de abrir: 3 streams com pool de 1 conexão, `checkedout()=0` e `/auth/me` 200 |
| 2026-12-05 | WS-A | `uv run ruff check . ../tools`; `uv run pytest` com `TEST_DATABASE_URL`; `app.openapi()` contra `contracts/api/openapi.json`; backend do Docker reconstruído | ruff limpo; 146 testes; contrato sem mudança; 422 do login sem a senha e stream sem sessão 401 no Docker |
