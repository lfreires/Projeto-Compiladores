# FT-001 — Fluxo vertical: botão → painel → e-mail

| Campo | Valor |
|---|---|
| Status | READY (WS-A parcialmente implementada) |
| Requisitos | RF-13 (watchdog), RF-14, RF-15, RF-16, RF-17, RF-21, RF-22, RF-25, RF-26, RF-27, RF-29, RF-30, RNF-04, RNF-06 |
| Contratos | [MQTT v1](../../contracts/mqtt/README.md) (`event`, `state`, `status`, `diag`) · [API v0.1](../../contracts/api/README.md) |
| Depende de | — |
| Decisões | D-001, D-004 a D-014 |

## Objetivo
Pressionar um botão físico na ESP32 e ver, no ambiente local, o evento persistido, o painel
atualizado em tempo real e um e-mail de alerta identificando a zona e marcado como TESTE.

## Contexto
Arquitetura: [SDD](../../docs/architecture/SDD.md) e [fluxo 1](../../docs/architecture/SYSTEM_CONTEXT.md#fluxo-1--disparo-ft-001).
Ambiente: [LOCAL_ENVIRONMENT.md](../../docs/operations/LOCAL_ENVIRONMENT.md).

## Escopo
- Firmware: Wi-Fi, MQTT/TLS (QoS 1, LWT), `boot_id`/`seq`, SNTP, outbox, watchdog, Debug Source (4 botões + console), publicação de `event`, `state`, `status`, `diag`.
- Infra local: Mosquitto (TLS, usuário por dispositivo, ACL), PostgreSQL, Mailpit, backend em Docker.
- Backend: ingestão validada, deduplicação, estado conhecido + frescor, incidentes, e-mail, API REST e SSE.
- Painel: Painel (central, conexão, última atualização, incidente, 4 zonas, eventos recentes) e Histórico.
- Ferramentas: setup de segredos/certificados e simulador de dispositivo.

## Fora de escopo
Comandos (FT-002), login (FT-003), cenários avançados e tela de diagnóstico (FT-004),
estatísticas e filtros (FT-005), segundo canal (FT-006), IA (FT-007), GCP (FT-008), FPGA (FT-009), CI (FT-010).

## Frentes de trabalho

| Frente | Branch | Arquivos/módulos (exclusivos) | Status |
|---|---|---|---|
| WS-A Backend + simulador | `ft-001/ws-a-backend` | `backend/**`, `tools/**`, `infra/local/**` | IN_PROGRESS |
| WS-B Firmware | `ft-001/ws-b-firmware` | `firmware/esp32/**` | READY |
| WS-C Painel | `ft-001/ws-c-frontend` | `frontend/**` | IN_REVIEW |

Ordem e paralelismo: WS-C começa imediatamente usando as fixtures de `contracts/api/examples/`.
WS-A vem antes de WS-B (o firmware precisa de broker e backend funcionando para ser validado).
A integração WS-A + WS-C acontece quando o simulador estiver pronto.

### WS-A — fechar backend e simulador
Já existe: ingestão, incidentes, e-mail, API, SSE, migração, 30 testes unitários/contrato.
Falta:
1. Corrigir KI-01 (certificado sem AKI/SKI) em `tools/dev_setup.py`; regenerar; backend conecta ao broker.
2. `tools/simulate_device.py`: reproduz os mesmos gatilhos do Debug Source como `central-sim`, mais `replay` (duplicidade) e `offline` (LWT).
3. Teste de contrato da API: fixtures de `contracts/api/examples/` validadas pelos modelos de resposta.
4. Teste de integração com Postgres real (handlers: duplicidade, ordem do `state`, LWT antigo).
5. Validar CA-2, CA-4, CA-5, CA-6 e CA-7 com o simulador; registrar evidências.

### WS-B — firmware
Arquitetura e padrões: [FIRMWARE.md](../../docs/architecture/FIRMWARE.md), [FIRMWARE_STANDARDS.md](../../docs/engineering/FIRMWARE_STANDARDS.md), [ESP32_PINOUT.md](../../docs/hardware/ESP32_PINOUT.md).
Ambientes `debug`, `release` e `native`; testes Unity para `domain`, `report_diff`, `codec`, `outbox`.

### WS-C — painel
Arquitetura e design: [FRONTEND.md](../../docs/architecture/FRONTEND.md) · contrato: [API](../../contracts/api/README.md).

Entregáveis:
1. Projeto Vite em `frontend/` com scripts `dev`, `build`, `lint` (ESLint, zero avisos), `test` (Vitest)
   e `gen:api` (`openapi-typescript ../contracts/api/openapi.json -o src/api/schema.d.ts`).
2. Proxy do Vite `/api → http://localhost:8000` (inclusive o SSE `/api/stream`).
3. **Modo fixtures:** com `VITE_USE_FIXTURES=true`, o cliente devolve os JSON de `contracts/api/examples/`;
   `?fixture=alarm|offline|empty` escolhe o overview (`device.alarm.json`, `device.offline_stale.json`,
   `device.never_reported.json`). Sem SSE nesse modo.
4. **AppShell:** barra lateral (≥ 1024 px) / barra superior com menu (celular); itens Painel e Histórico;
   alternância de tema; indicadores de tempo real (SSE) e de `/api/health`.
5. **Painel (`/`):** seleção da central (padrão: a primeira de `GET /api/devices`); cartão da central
   (`central_state`, `degraded`, online/offline, "atualizado há X", selo TESTE, aviso Desatualizado);
   banner de incidente aberto (`aria-live="assertive"`); grade das 4 zonas (1 → 2 → 4 colunas) com
   rótulo/tom/ícone do estado, `deg`/`fault` e sensores A/B quando informados; estado vazio quando
   `zones` vier vazio; 10 eventos mais recentes com link para o Histórico.
6. **Histórico (`/historico`):** eventos (`limit=100`) com horário do dispositivo e do recebimento, tipo
   legível, zona, estado, origem, selo TESTE e incidente; alternância "incluir testes"; cartões no celular.
7. **Tempo real:** `EventSource('/api/stream')` invalida as consultas do `device_id` avisado; o overview
   também é rebuscado a cada 15 s (o `stale` é calculado pelo backend no momento da consulta).
8. `src/lib/domain.ts` (rótulos, tons, ícones — fonte única) e `src/lib/zones.ts`, com testes Vitest
   cobrindo todos os valores de `zone_state`, `central_state` e `EventOut.type`.
9. Carregando (skeleton), erro (mensagem + tentar novamente) e vazio em todas as consultas.

Critérios da frente: lint, testes e build sem avisos; os três cenários de fixture corretos nos dois temas
em 375 px e 1440 px; nenhum tipo da API declarado à mão; nenhum componente de tela chamando `fetch`.

## Debug Source (firmware)
Gera **retratos prontos** (fixtures), nunca calcula estados de MEF. Cada ação substitui o retrato
reportado; o gateway compara com o anterior, emite um `event` por campo alterado e publica `state`.
Tudo sai com `origin: "debug"` e `test: true`.

| Gatilho | Retrato injetado |
|---|---|
| Botão 1–4 (GPIO 32, 33, 25, 26; para GND) | Zona N → `AL_NORMAL` |
| `arm` | Central `ARMADA`, zonas `VIGIA` |
| `disarm` | Central `DESARMADA`, zonas `MONITORA` |
| `zone <n> <ESTADO>` | Zona n → estado informado |
| `central <ESTADO>` | Central → estado informado |
| `degraded on\|off` | Sinal `MODO_DEGRADADO` |
| `hang` | Trava a tarefa `gateway` (demonstração do watchdog) |
| `status` / `help` | Mostra retrato e diagnóstico / ajuda |

Retrato no boot: central `ARMADA`, zonas `VIGIA`, `degraded = false`.
Os gatilhos avançados (falhas, cenários simultâneos) são da FT-004 (P-07).

## Regras do backend

**Incidente** (um disparo). Estados de alarme: `CONFIRMA`, `AL_NORMAL`, `AL_DEG`.

| Situação | Ação | Notifica? |
|---|---|---|
| Zona entra em alarme sem incidente aberto | Abre incidente | Sim (`opened`) |
| Outra zona entra em alarme com incidente aberto | Adiciona a zona ao incidente | Sim (`zone_added`) |
| Mesma zona muda entre estados de alarme (ex.: `CONFIRMA → AL_NORMAL`) | Atualiza confirmação/degradação; **não** conta novo disparo | Não |
| Central → `DESARMADA` | Fecha o incidente aberto | Não |

**Frescor:** desatualizado se offline ou sem mensagem há mais de 75 s.
**Deduplicação:** `event_uid = device_id:boot_id:seq` único; repetição ignorada sem erro.
**Ordem do `state`:** só substitui o retrato se `(boot_id, seq)` for mais novo.

## Critérios de aceitação
- [ ] CA-1 Botão 1 gera `zone_state_changed` zona 1 `AL_NORMAL` válido pelo schema.
- [ ] CA-2 Evento recebido duas vezes é persistido uma única vez.
- [ ] CA-3 O painel mostra a zona 1 em alarme em até 2 s, sem recarregar a página.
- [ ] CA-4 E-mail chega ao Mailpit com central, zona(s), horário, tipo, estados, degradação, motivo e marca TESTE.
- [ ] CA-5 Botão 2 com incidente aberto adiciona a zona 2 ao mesmo incidente (1 disparo, 2 zonas, 2 e-mails).
- [ ] CA-6 `CONFIRMA → AL_NORMAL` na mesma zona não abre novo incidente nem envia e-mail.
- [ ] CA-7 Desligar a ESP32 faz o painel mostrar *offline* (LWT) e a última atualização; sem mensagens por 75 s → *desatualizado*.
- [ ] CA-8 Eventos gerados sem rede são entregues após a reconexão, sem duplicar no banco.
- [ ] CA-9 Nenhum segredo no repositório.
- [ ] CA-10 Comando `hang` provoca reset pelo watchdog; o `status` online seguinte traz o motivo `TASK_WDT`.
- [ ] CA-11 Build `release` compila sem o Debug Source.
- [ ] CA-12 Painel utilizável em 375 px e 1440 px, nos temas escuro e claro.

## Casos de teste
| Tipo | Local | Cobre |
|---|---|---|
| Contrato MQTT | `backend/tests/test_contract_examples.py` | Schema ↔ exemplos ↔ Pydantic |
| Contrato API | `backend/tests/test_api_examples.py` (WS-A) | Fixtures ↔ modelos de resposta |
| Unitário | `backend/tests/test_incident_rules.py`, `test_alert_email.py` | CA-5, CA-6, CA-4 (conteúdo) |
| Integração | Stack local + `tools/simulate_device.py` | CA-2, CA-4, CA-5, CA-6, CA-7 |
| Unitário firmware | `firmware/esp32/test/` (`pio test -e native`) | diff, codec, outbox |
| Hardware | ESP32 real | CA-1, CA-3, CA-7, CA-8, CA-10 |
| Frontend | Vitest (`lib/domain.ts`) + inspeção nos dois tamanhos e temas | CA-3, CA-12 |

## Restrições arquiteturais
- Firmware não implementa lógica do FPGA (regra R1 de `docs/engineering/ENGINEERING_GUIDELINES.md`).
- Contratos não mudam nesta feature sem aprovação do usuário.

## Evidências
| Data | Frente | Comando / procedimento | Resultado |
|---|---|---|---|
| 2026-12-03 | WS-A | `cd backend && uv run ruff check . && uv run pytest` | ruff ok; 30 testes passando |
| 2026-12-03 | WS-A | Backend em Docker: `GET /api/health` | API ok; `mqtt_connected: false` (KI-01) |
| 2026-12-04 | WS-C | `cd frontend; pnpm install; pnpm gen:api` | Dependências instaladas; tipos gerados do OpenAPI existente; contrato preservado. |
| 2026-12-04 | WS-C | Primeira execução de `pnpm lint` e `pnpm test` | Lint apontou exportação não componente no Button; 1 de 38 testes falhou por reutilização do corpo de Response no mock HTTP. Ambos corrigidos e reexecutados abaixo. |
| 2026-12-04 | WS-C | `cd frontend; pnpm gen:api; pnpm lint; pnpm test; pnpm build` (nova rodada de lint/test/build após inclusão do teste de contraste) | Geração ok; ESLint com zero avisos; 60 testes em 5 arquivos aprovados; TypeScript strict e build Vite aprovados sem avisos. Cobertura de estados, tipos de evento, sensores, fixtures, filtros, falhas HTTP, SSE/reconexão e 22 pares de contraste de texto AA. |
| 2026-12-04 | WS-C | `$env:VITE_USE_FIXTURES='true'; pnpm dev --port 5173 --strictPort`; inspeção de `/` e `/historico` com `?fixture=alarm`, `offline` e `empty`, temas escuro/claro, 375 px e 1440 px | 24 combinações de rota/cenário/tema/tamanho verificadas; sem rolagem horizontal. Alarme/pendência/isolamento e TESTE visíveis; offline preserva estado e avisa Desatualizado; cenário vazio aguarda retrato e não inventa zonas. Histórico usa cartões no celular e tabela no desktop. Menu móvel, navegação preservando cenário, alternância de tema, filtro de testes (4 → 2 eventos) e foco por teclado verificados. Grade intermediária de 2 colunas verificada em 800 px. Console sem erros/avisos na inspeção. |
| 2026-12-04 | WS-C | Integração com backend, simulador e ESP32 reais — não executada nesta frente | Pendente demonstrar CA-3 ponta a ponta (até 2 s) e CA-7 com LWT/75 s reais. Fixtures e testes isolados de SSE não substituem essa validação. CA-12 demonstrado em fixtures; revisão da frente pendente. |
| 2026-12-04 | WS-C | Ajustes da revisão: formatação e separação do layout; acesso por rede local; organização de dependências e títulos | Itens 1–4 atendidos: Prettier com referência de 100 colunas, aspas simples e sem ponto e vírgula; `format:check` integrado ao lint; Sidebar, MobileNav, DeviceSelector e PageHeading separados; títulos definidos pelas telas; ferramentas de build em devDependencies; `dev:lan` documentado. Seleção na URL (item 5) permanece opcional. |
| 2026-12-04 | WS-C | `cd frontend; pnpm format; pnpm gen:api; git diff --exit-code -- src/api/schema.d.ts; pnpm lint; pnpm test; pnpm build` | Formatação aplicada e verificada; geração sem diferença no schema; ESLint com zero avisos; 60/60 testes em 5 arquivos; TypeScript e build aprovados sem avisos. |
| 2026-12-04 | WS-C | `$env:VITE_USE_FIXTURES='true'; pnpm dev:lan --port 5174 --strictPort`; acesso HTTP pelo IP Wi-Fi e inspeção das duas rotas, três fixtures, dois temas e 375/1440 px | Servidor escutando em `0.0.0.0`; endereço Wi-Fi respondeu HTTP 200 e carregou o painel no navegador. 24 combinações sem rolagem horizontal, com título único correto e seletor presente; menu móvel, fechamento ao navegar e filtro de testes (4 → 2 cartões) verificados; console sem erros/avisos. Não executado em celular físico. |
| 2026-12-04 | WS-C | `$env:VITE_USE_FIXTURES='false'; pnpm dev --port 5175 --strictPort`; navegação com backend real | Servidor/broker e SSE conectados; seleção entre `central-01` e `central-sim` funcionando e preservada entre Painel e Histórico; títulos corretos e histórico carregado; console sem erros/avisos. Sem novos comandos na ESP32 nesta rodada. |
| 2026-12-04 | WS-C | Revisão cruzada recebida: ensaio externo de `press 2` na ESP32 até o painel | CA-3 reportado pelo revisor em até 1,99 s (limite superior incluindo abertura da serial). Evidência recebida, não reexecutada nesta rodada de ajustes. |
