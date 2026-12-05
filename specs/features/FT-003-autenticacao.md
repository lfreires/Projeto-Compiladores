# FT-003 — Autenticação e autorização

| Campo | Valor |
|---|---|
| Status | DONE |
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
| WS-A Backend | `ft-003/ws-a-backend` | `backend/**` (módulo `auth`, guarda nas rotas, `commands`), `contracts/api/**`, `infra/local/**`, `docs/architecture/{BACKEND,DATA_MODEL,SECURITY}.md`, `docs/operations/LOCAL_ENVIRONMENT.md` | DONE |
| WS-C Painel | `ft-003/ws-c-frontend` | `frontend/**` | DONE |

- **WS-A:** tabelas `users`, `user_sessions`, `audit_log` (migração `0003`); hash Argon2id; limite de
  tentativas; rotas `auth/login`, `auth/logout`, `auth/me` e `audit`; guarda em todas as rotas
  existentes e no SSE; `password` no desarme; `requested_by` = usuário; `diag` por papel; script de contas.
- **WS-C:** tela `/login`; rotas protegidas e volta para a página pedida após o login; 401 em qualquer
  chamada leva ao login; nome, papel e botão Sair no cabeçalho; campo de senha no diálogo de desarme
  (403 e 429 tratados); modo fixtures com login simulado.

## Critérios de aceitação
- [x] CA-1 Sem login, o painel mostra a tela de login e a API responde 401 (inclusive `/api/stream`).
- [x] CA-2 Login certo abre o painel; errado mostra uma única mensagem genérica.
- [x] CA-3 Na 6ª tentativa errada em 15 min: 429 e aviso de espera no painel.
- [x] CA-4 Sair encerra a sessão: voltar com o navegador não mostra dados e a API responde 401.
- [x] CA-5 Sessão ociosa além de 12 h expira (teste com o relógio controlado).
- [x] CA-6 Desarme pede a senha: senha errada → 403 sem comando criado; certa → comando com `requested_by` = usuário.
- [x] CA-7 Morador arma e desarma, não vê diagnóstico e recebe 403 em `/api/audit`; admin vê os dois.
- [x] CA-8 Senha guardada só como hash Argon2id; nenhuma senha em log, auditoria ou resposta.
- [x] CA-9 Trocar a senha ou desativar a conta pelo script derruba as sessões abertas.
- [x] CA-10 Cookie com `HttpOnly` e `SameSite=Strict`; `Secure` quando `SESSION_COOKIE_SECURE=true`.

## Evidências
| Data | Frente | Comando / procedimento | Resultado |
|---|---|---|---|
| 2026-12-04 | WS-A | `uv run ruff check . ../tools`; `uv run pytest` com `TEST_DATABASE_URL` | ruff limpo; 133 testes. Novos: hash Argon2id e regras de senha, janela do limite de tentativas, 401 em todas as rotas protegidas e no stream (e teste que acusa rota nova sem guarda), fixtures `auth/`, e 14 de integração da API |
| 2026-12-04 | WS-A | Integração (`tests/integration/test_auth_api.py`) | CA-2 cookie e mensagem única · CA-3 6ª tentativa → 429 com `Retry-After` · CA-4 cookie antigo após Sair → 401 · CA-5 relógio avançado: 11 h 59 min renova, 12 h 2 min sem uso → 401 e sessão apagada · CA-6 senha de outra pessoa → 403 sem comando nem publicação; certa → `requested_by` = usuário; 5 senhas erradas no desarme → 429 · CA-7 `diag` `null` para morador, `/api/audit` 403 · CA-8 só `$argon2id$`, nenhuma senha na auditoria nem no `cmd` publicado · CA-9 troca de senha e desativação derrubam sessões · CA-10 `HttpOnly`, `SameSite=strict`, `Path=/api`, `Max-Age=43200`, `Secure` conforme a configuração |
| 2026-12-04 | WS-A | Migração `0003` no backend do Docker; `alembic check` | Upgrade 0002 → 0003 aplicado; modelos e migração sem diferença |
| 2026-12-04 | WS-A | Backend do Docker com `curl` e conta temporária (senha aleatória por `--password-stdin`, depois desativada) | Sem sessão: `devices` e `stream` 401, `health` 200 · login errado 401 genérico · login certo 200 com cookie `HttpOnly; Max-Age=43200; Path=/api; SameSite=strict` (local sem `Secure`) · `me`, `devices` e `stream` 200 · desarme com senha errada 403 · auditoria `disarm_password_failed`, `login`, `login_failed` · Sair 204 e depois 401 |
| 2026-12-05 | WS-A | Revisão cruzada: 4 apontamentos reproduzidos e corrigidos; `tests/integration/test_auth_hardening.py` (8 dos 11 casos falham no código anterior) | 422 só com `type`, `loc` e `msg` (sem `input`/`ctx`): senha nunca volta no login nem no desarme (CA-8) · tentativas em andamento contam no limite: 12 logins errados simultâneos → 5×401 e 7×429 (CA-3) · renovação da sessão aplicada por middleware a qualquer resposta (403, 404, SSE) · stream autentica com conexão devolvida ao pool antes de abrir: 3 streams com pool de 1 conexão, `checkedout()=0` e `/auth/me` 200 |
| 2026-12-05 | WS-A | `uv run ruff check . ../tools`; `uv run pytest` com `TEST_DATABASE_URL`; `app.openapi()` contra `contracts/api/openapi.json`; backend do Docker reconstruído | ruff limpo; 146 testes; contrato sem mudança; 422 do login sem a senha e stream sem sessão 401 no Docker |
| 2026-12-04 | WS-C | Branch `ft-003/ws-c-frontend` criada com `git switch -c ft-003/ws-c-frontend 79718c9`; `cd frontend; pnpm install; pnpm gen:api` | Base exata do contrato v0.3, sem incorporar commits posteriores do backend. Tipos gerados incluem LoginIn, UserOut, AuditOut, TooManyAttempts e password em CommandCreate. Instalação concluída; aviso de script de instalação do esbuild ignorado pelo pnpm, sem impedir build. |
| 2026-12-04 | WS-C | `pnpm gen:api`; comparação de `git hash-object src/api/schema.d.ts` antes/depois | Regeneração idempotente; hash 9800b1601779378c0510318876192552f7f54244 inalterado. Nenhuma alteração em contracts. |
| 2026-12-04 | WS-C | `cd frontend; pnpm lint; pnpm test; pnpm build` (16:55, UTC−03) | Lint aprovado, incluindo Prettier e ESLint sem avisos; 137 testes em 10 arquivos aprovados (4,73 s); TypeScript e Vite aprovados. JS 500,75 kB / 159,84 kB gzip; CSS 8,69 kB gzip. Vite avisa que o chunk JS excede 500 kB; limite preservado, aviso não impede o build. |
| 2026-12-04 | WS-C | Vitest: cliente, sessão, rotas, comandos e SSE | Cobertos 401 global com limpeza de consultas/mutações, proteção mesmo com cache antigo, next externo ignorado, login 401/429, desarme sem senha/403/429, reenvio com mesmo cmd_id e senha solicitada novamente, papéis nos dois menus e na Auditoria, logout com cache limpo e ausência de armazenamento de sessão no navegador. Erro SSE consulta auth/me; 401 revoga acesso e fecha o stream. Falhas de rede e 429 no desarme validados com mocks/fixtures, sem induzir queda no ambiente compartilhado. |
| 2026-12-04 | WS-C | CA-1/CA-2: Chrome em `http://127.0.0.1:5176`, `VITE_USE_FIXTURES=false`, Docker da pasta principal; contas de teste criadas por `python -m app.cli create-user` | Histórico sem sessão redirecionou a login com next interno; login de teste-admin voltou ao Histórico e conectou SSE. Login inválido exibiu apenas “Usuário ou senha inválidos.” e limpou a senha. Probes HTTP sem cookie: devices, events, commands, auth/me, audit e stream responderam 401. Credenciais temporárias não foram gravadas em arquivos. |
| 2026-12-04 | WS-C | CA-3: seis POST /api/auth/login inválidos para teste-bloqueio na mesma janela; 1º e 6º pelo painel, 2º a 5º por Python dentro do contêiner | Cinco respostas 401; na sexta, 429 e aviso “Aguarde 13 minutos” no painel. Preparação pelo contêiner exercita a chave de usuário sem saturar o IP compartilhado. Não foi necessário alterar limitador ou esperar a janela expirar. |
| 2026-12-04 | WS-C | CA-4: botão Sair no painel real, Voltar no Chrome; probes HTTP com cookies revogados | Painel voltou ao login e Voltar não mostrou dados. Sessões adicionais de admin e morador encerradas pela API retornaram 204; auth/me com os mesmos cookies retornou 401. Também conferidos Sair e Voltar no menu móvel em fixtures. |
| 2026-12-04 | WS-C | CA-6: simulador `uv run "D:\CamelCaseSolutions\Projetos\Projeto Newton\tools\simulate_device.py"`, somente central-sim; desarme pelo painel real | Senha errada: 403, diálogo permaneceu aberto e campo ficou vazio; cmd_id da falha consultado a partir da auditoria retornou 404, sem comando criado. Senha certa: comando b56c213e-ce5b-4ebd-b067-7640f2fcaab5 CONFIRMED, requested_by=teste-admin, estado DESARMADA reportado pelo simulador. Comandos antigos continuaram mostrando painel. |
| 2026-12-04 | WS-C | CA-7: login real como admin e morador; Auditoria pela navegação e acesso direto; probes por papel | Admin viu tabela de auditoria e registro da senha errada. Morador não viu item Auditoria e recebeu “Sem permissão” no acesso direto (403); todos os diag vieram null. Pela API autenticada do morador, ARM 4c34b44b-e457-4ec6-9319-f684e58a1ef7 e DISARM fbc5294c-cf01-46f5-93f1-f696547d33af receberam 201 e terminaram CONFIRMED com requested_by=teste-morador. |
| 2026-12-04 | WS-C | Chrome/DevTools em 375 px e 1440 px, temas claro/escuro, `VITE_USE_FIXTURES=true` em 5175 | Login, diálogo com senha e Auditoria conferidos nas quatro combinações. Sem transbordamento da página; tabela tem rolagem horizontal própria. Menu móvel exibiu nome, papel e Sair. Login de bruno abriu papel morador; retorno para Auditoria mostrou sem permissão. Cancelar fechou o diálogo; erro manteve diálogo aberto e limpou a senha; confirmação simulada mostrou autoria e resultado. Fixtures testadas sem fetch/EventSource. |
| 2026-12-04 | WS-C | Limites da validação | Sem ensaio da expiração real de 12 h (CA-5), troca/desativação de conta (CA-9), produção HTTPS ou nova bancada física; não são declarados aprovados por estes testes do painel. Sem comandos enviados à central física; sem push, merge ou pull request. Pendente revisão cruzada; WS-C em IN_REVIEW. |
| 2026-12-05 | WS-C | Ajustes da revisão: feedback do desarme, política de retry e tratamento da senha | Erro de mutação limpo ao abrir/fechar o diálogo quando não há reenvio pendente; motivo e pedido preservados em falha recuperável. Regra compartilhada entre consultas padrão e Auditoria: 4xx sem retry; status 0 e 5xx com uma nova tentativa. Removidas atribuições locais e delete que não apagam strings da memória; campo continua limpo após envio e senha continua fora do estado e das variáveis de mutação. |
| 2026-12-05 | WS-C | Navegador com Vite em 5177 e servidor HTTP simulado em 5190, usando exemplos do contrato; sem usar backend compartilhado | 403 → Cancelar → cartão sem aviso → reabrir sem aviso e campo vazio. Falha de rede → Cancelar → aviso e botão de reenvio preservados → reabrir mantendo motivo e campo vazio. Nova entrada de senha concluiu o reenvio com o mesmo cmd_id e confirm=true. Aba e processos próprios de teste encerrados. |
| 2026-12-05 | WS-C | `cd frontend; pnpm lint; pnpm test; pnpm build`; `git diff --check` | Prettier e ESLint aprovados, sem avisos; 143 testes em 10 arquivos aprovados (5,85 s), incluindo status 0/401/503 em consultas padrão e Auditoria, além do pedido armazenado sem senha e UUID preservado no reenvio. TypeScript/Vite aprovados; JS 159,83 kB gzip. Permanece o aviso de chunk JS acima de 500 kB. Nenhum contrato alterado ou commit do backend incorporado; sem push, merge ou pull request. |
| 2026-12-05 | Integração | Merge de `ft-003/ws-a-backend` e `ft-003/ws-c-frontend` no `main`; checks repetidos no `main` | Conflito só na spec (linhas acrescentadas pelas duas frentes). Backend: ruff limpo, 146 testes. Painel: `pnpm gen:api` sem diferença, lint, 143 testes e build ok |
