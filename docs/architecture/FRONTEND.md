# Frontend — arquitetura e design

**Stack:** React + Vite + TypeScript (D-007) · Tailwind CSS v4 + shadcn/ui (D-013) · tema escuro
padrão com alternância para claro (D-014) · TanStack Query · React Router · lucide-react ·
date-fns (pt-BR) · tipos gerados do OpenAPI (`openapi-typescript`) · pnpm.
**Contrato:** [API REST + SSE](../../contracts/api/README.md).

## 1. Princípios de interface

1. **Estado em primeiro lugar.** Em 2 segundos o usuário sabe: a central está armada? Há alarme? Os dados são atuais?
2. **Cor nunca sozinha.** Todo estado tem ícone + texto + cor (acessibilidade e impressão).
3. **Desatualizado é visível.** Sem dado recente, o cartão esmaece e mostra "desatualizado — há X".
4. **Teste é inconfundível.** Tudo que vem de ensaio leva o selo `TESTE`.
5. **Pendente ≠ confirmado** (FT-002). Um pedido aparece como pendente até a central responder.

## 2. Telas

| Rota | Tela | Feature |
|---|---|---|
| `/` | **Painel**: central, conexão, última atualização, incidente ativo, 4 zonas, eventos recentes | FT-001 |
| `/historico` | **Histórico** de eventos com filtro "incluir testes" | FT-001 (lista), FT-005 (filtros) |
| `/estatisticas` | Estatísticas para admin e morador: central compartilhada com o painel, zona, 24 h / 7 dias / 30 dias ou intervalo livre no fuso do navegador; testes desligados por padrão com aviso de ocultos; indicadores, série no fuso da API e tabela por zona, sem recalcular métricas; SSE atualiza as consultas | FT-005 |
| `/assistente` | Agente de IA (texto e voz) | FT-007 |
| `/diagnostico` | Só admin: memória, Wi-Fi, fila, descartes, reconexões, tempo ligado e horário de `diag`; firmware, boot, reset e conexão da central selecionada. Morador recebe "Sem permissão" antes de montar consultas da central | FT-004 |
| `/configuracoes` | Contatos e canais de alerta | FT-006 |
| `/login` | Login por cookie de sessão; retorna ao caminho interno solicitado após entrar | FT-003 |
| `/auditoria` | Acessos e comandos; menu só para admin, acesso direto de morador recebe 403 | FT-003 |

Navegação: barra lateral no desktop (≥ 1024 px); barra superior com menu no celular.
Itens de features ainda não implementadas não aparecem.

Painel, Histórico e Auditoria só montam após `useMe()` confirmar a sessão. Um 401 fora do login
limpa consultas e mutações e redireciona para `/login?next=…`; o destino aceita apenas caminho
interno. Sair encerra a sessão no servidor antes de limpar o cache. O erro do SSE consulta
`/api/auth/me` para detectar sessão encerrada. Tokens e senhas não vão para o armazenamento do navegador.

## 3. Linguagem visual

**Tons semânticos** (tokens CSS do tema, iguais nos modos claro e escuro):

| Tom | Uso |
|---|---|
| `ok` (verde) | Zona em `VIGIA`; central `ARMADA`; online |
| `alarm` (vermelho) | `CONFIRMA`, `AL_NORMAL`, `AL_DEG`; central `DISPARO`; incidente aberto |
| `warning` (âmbar) | Degradado, `ATRASO`, desatualizado |
| `neutral` (azul acinzentado) | `MONITORA`, `DESARMADA` |
| `muted` (cinza) | `ISOLADA`, offline, sem dados |
| `test` (violeta) | Selo `TESTE` |

**Rótulos de estado** (fonte única: `src/lib/domain.ts`):

| Valor | Rótulo | Tom | Ícone (lucide) |
|---|---|---|---|
| `VIGIA` | Vigiando | ok | `ShieldCheck` |
| `MONITORA` | Monitorando | neutral | `Eye` |
| `ISOLADA` | Isolada — cobertura reduzida | muted | `ShieldOff` |
| `CONFIRMA` | Alarme — aguardando confirmação | alarm | `ShieldAlert` (pulsando) |
| `AL_NORMAL` | Alarme confirmado | alarm | `Siren` |
| `AL_DEG` | Alarme degradado | alarm + selo warning | `TriangleAlert` |
| `DESARMADA` | Desarmada | neutral | `Unlock` |
| `ARMADA` | Armada | ok | `Lock` |
| `ATRASO` | Atraso em contagem | warning | `Timer` |
| `DISPARO` | Disparo | alarm | `BellRing` |

Zonas exibem nome e sensores (`src/lib/zones.ts`): Z1 Presença + Óptico; Z2 Porta (reed) +
Ultrassom; Z3 Vibração + Pressão; Z4 Som + Toque.

Manutenção usa os campos reportados: `state=ISOLADA` indica cobertura reduzida; `fault` mostra
"Em falha" e `deg` mostra "Degradada", com selos cumulativos em tom `warning`. `AL_DEG` mantém
o alarme e a degradação visíveis. A flag `al` também pode exibir "Alarme ativo" quando o estado
não traz um rótulo de alarme. O aviso "Modo degradado: há zona isolada, em falha ou degradada"
depende somente de `DeviceOverview.degraded`; nenhuma flag é deduzida de sensores ou de comandos.

Animação apenas para alarme ativo e respeitando `prefers-reduced-motion`. Tipografia e espaçamento
padrão do shadcn/ui; números e horários com `tabular-nums`.

## 4. Organização do código

```text
frontend/src/
├── main.tsx, app/            providers (Query, tema), router, AppShell (layout + navegação)
├── api/
│   ├── schema.d.ts           GERADO de contracts/api/openapi.json (não editar)
│   ├── client.ts             fetch tipado + tratamento de erro
│   ├── queries.ts            hooks TanStack Query (useDevices, useDevice, useEvents, …)
│   └── live.ts               SSE /api/stream → invalida queries; estado da conexão
├── features/
│   ├── dashboard/            CentralCard, ConnectionStatus, IncidentBanner, ZoneGrid, ZoneCard
│   └── history/              EventTable, EventRow
├── components/
│   ├── ui/                   componentes shadcn (gerados pela CLI)
│   └── StatusBadge, TestBadge, RelativeTime, ThemeToggle, EmptyState, ErrorState
└── lib/                      domain.ts (rótulos/tons), zones.ts, format.ts (datas pt-BR)
```

Regras:
- Componentes de tela não chamam `fetch`: usam hooks de `api/queries.ts`.
- Rótulos, tons e ícones de estado vêm só de `lib/domain.ts` (ponto único de modificação na arguição).
- Toda consulta trata três estados: carregando (skeleton), erro (mensagem + tentar de novo) e vazio.
- Desenvolvimento: proxy do Vite `/api → http://localhost:8000`. Sem backend, usar os exemplos de
  `contracts/api/examples/` como fixtures.

## 5. Responsividade e acessibilidade

- Validado em 375 px (celular) e 1440 px (desktop); grade de zonas 1 → 2 → 4 colunas.
- Contraste AA nos dois temas; navegação por teclado; foco visível.
- Banner de incidente com `aria-live="assertive"`; mudanças de zona com `aria-live="polite"`.
