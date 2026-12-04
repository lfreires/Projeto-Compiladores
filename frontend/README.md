# Painel perimétrico

Interface de acompanhamento da FT-001 e comandos de arme/desarme da FT-002: Painel e Histórico. O estado exibido vem somente do overview reportado pela central. Pedidos de comando são acompanhados separadamente, até o resultado.

## Desenvolvimento

Ambiente usado na validação: Node.js 22.14.0 e pnpm 10.14.0. Execute nesta pasta:

```powershell
pnpm install
pnpm gen:api
$env:VITE_USE_FIXTURES="true"
pnpm dev
```

Abra `http://localhost:5173/?fixture=alarm`. Cenários: `alarm`, `offline` e `empty`. Os dados vêm diretamente de `../contracts/api/examples/`, sem cópias locais e sem abrir SSE. As datas originais dos exemplos são preservadas; novos comandos simulados usam o horário do clique. O tempo relativo acompanha o relógio do navegador. O indicador `stale` continua sendo o valor do contrato, sem cálculo local.

Para usar o backend, remova a variável da sessão com `Remove-Item Env:VITE_USE_FIXTURES -ErrorAction SilentlyContinue` e reinicie `pnpm dev`. Caso tenha criado um `.env` local, ajuste-o também. O proxy `/api` aponta para `http://localhost:8000`, incluindo `/api/stream`.

Para abrir no celular conectado à mesma rede do computador, use `pnpm dev:lan` e acesse `http://<IP-local-do-computador>:5173`. O terminal mostra o endereço da rede; o proxy continua encaminhando `/api` para o backend do computador.

## Comandos da central

O cartão oferece Armar quando a central está desarmada e Desarmar nos demais estados conhecidos. Desarmar exige confirmação no diálogo. Sem retrato, offline ou com pedido pendente, o controle fica desabilitado e explica o motivo. O pedido nunca altera o estado mostrado por antecipação.

Cada clique confirmado prepara um UUID. Se a resposta se perder, “Reenviar o mesmo pedido” mantém esse UUID para consultar ou concluir o envio sem duplicar o comando. HTTP 409 acompanha o pedido já em andamento; HTTP 503 informa que o servidor está sem conexão com o broker. O resultado e os últimos cinco pedidos mostram status, motivo, horário e solicitante.

Em fixtures, os comandos percorrem o ciclo localmente, sem rede. Use `?command=refuse` para recusa e `?command=silent` para ausência de confirmação; sem esse parâmetro, a central simulada confirma e disponibiliza um novo retrato. O histórico inicial e os resultados vêm dos exemplos `commands/` do contrato. O cenário `?fixture=offline` mantém os controles indisponíveis.

## Organização

- `src/api/schema.d.ts`: tipos gerados do OpenAPI, sem edição manual.
- `src/api/client.ts`: transporte HTTP e fixtures, com filtros iguais aos da API.
- `src/api/queries.ts`: consultas e mutação de comandos; overview a cada 15 segundos e comando pendente a cada 2 segundos, como reserva ao SSE.
- `src/api/live.ts`: avisos SSE invalidam os dados da central; reconexões recuperam consultas que possam ter perdido avisos.
- `src/lib/domain.ts`: rótulos, tons e ícones de todos os estados e eventos, com apresentação explícita para valores desconhecidos.
- `src/lib/zones.ts`: nomes das zonas e dos sensores A/B.
- `src/features/`: telas de acompanhamento e histórico; sem acesso direto a `fetch`.
- `src/app/`: layout e navegação, com seleção da central compartilhada entre as telas. Cada tela fornece seu próprio título e descrição ao `PageHeading`.

O tema escuro é o padrão. A preferência é salva neste navegador. A navegação lateral aparece a partir de 1024 px; em telas menores, o menu fica no cabeçalho. A grade de zonas usa uma, duas ou quatro colunas. No celular, eventos aparecem em cartões.

Tailwind v4, TanStack Query, React Router, lucide e date-fns seguem a stack definida. Os componentes Button, Skeleton e AlertDialog foram obtidos pela CLI do shadcn/ui. Base UI, `class-variance-authority`, `cn`, Geist e os estilos `shadcn`/`tw-animate-css` são dependências desses componentes e do tema gerado pela CLI.

Prettier padroniza o código com largura de referência de 100 colunas, aspas simples e sem ponto e vírgula. Use `pnpm format` para aplicar e `pnpm format:check` para conferir; `pnpm lint` também verifica a formatação. O schema gerado e o lockfile são preservados pelas ferramentas que os geram. `shadcn`, `tailwindcss` e `@tailwindcss/vite` ficam em `devDependencies`, pois participam da geração e do build.

## Validação

```powershell
pnpm gen:api
pnpm lint
pnpm test
pnpm build
```

Vitest cobre estados, eventos, sensores, cenários de fixtures, filtros, falhas HTTP, sinais SSE, reconexão e apresentação dos estados de alarme, offline e vazio. Também cobre resultados e motivos de comandos, confirmação do desarme, reenvio com o mesmo UUID, HTTP 201/200/404/409/422/503 e rebusca até o resultado terminal sem SSE. A inspeção de navegador deve percorrer ambas as rotas, os três cenários e os dois temas em 375 px e 1440 px, além do diálogo de desarme, menu móvel e filtro “Incluir testes”.

As evidências de execução ficam nas tabelas das specs FT-001 e FT-002. A validação com simulador e as medições ponta a ponta exigem integração com o backend; o LWT e os ensaios físicos da ESP32 exigem hardware. Testes isolados do frontend não demonstram esses critérios.
