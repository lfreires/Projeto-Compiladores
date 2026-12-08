# Painel perimétrico

Interface de acompanhamento da FT-001, comandos de arme/desarme da FT-002, autenticação da FT-003, manutenção e diagnóstico da FT-004 e estatísticas da FT-005: Login, Painel, Histórico, Estatísticas, Diagnóstico e Auditoria. O estado exibido vem somente do overview reportado pela central. Pedidos de comando são acompanhados separadamente, até o resultado.

## Desenvolvimento

Ambiente usado na validação: Node.js 22.14.0 e pnpm 10.14.0. Execute nesta pasta:

```powershell
pnpm install
pnpm gen:api
$env:VITE_USE_FIXTURES="true"
pnpm dev
```

Abra `http://localhost:5173/?fixture=alarm`. Cenários: `alarm`, `offline`, `empty` e `maintenance`. Os dados vêm diretamente de `../contracts/api/examples/`, sem cópias locais e sem abrir SSE. As datas originais dos exemplos são preservadas; novos comandos simulados usam o horário do clique. O tempo relativo acompanha o relógio do navegador. O indicador `stale` continua sendo o valor do contrato, sem cálculo local.

O modo de demonstração começa no login. `bruno` entra como morador; os demais nomes usam o exemplo de admin. Qualquer senha preenchida funciona, exceto `errada`, que simula 401 no login e 403 no desarme. Para simular o bloqueio, abra `/login?login=blocked`; para bloquear a senha do desarme, entre a partir de `/?disarm=blocked`. A sessão de demonstração fica apenas em memória e acaba ao recarregar a página. Auditoria usa `auth/audit.list.json` e só abre para admin.

Para usar o backend, remova a variável da sessão com `Remove-Item Env:VITE_USE_FIXTURES -ErrorAction SilentlyContinue` e reinicie `pnpm dev`. Caso tenha criado um `.env` local, ajuste-o também. O proxy `/api` aponta para `http://localhost:8000`, incluindo `/api/stream`.

Para abrir no celular conectado à mesma rede do computador, use `pnpm dev:lan` e acesse `http://<IP-local-do-computador>:5173`. O terminal mostra o endereço da rede; o proxy continua encaminhando `/api` para o backend do computador.

## Comandos da central

O cartão oferece Armar quando a central está desarmada e Desarmar nos demais estados conhecidos. Desarmar exige confirmação e a senha do próprio usuário no diálogo. Senha incorreta mantém o diálogo aberto e limpa o campo; excesso de tentativas informa a espera. Sem retrato, offline ou com pedido pendente, o controle fica desabilitado e explica o motivo. O pedido nunca altera o estado mostrado por antecipação.

Cada clique confirmado prepara um UUID. Se a resposta se perder, o reenvio mantém esse UUID para consultar ou concluir o envio sem duplicar o comando; no desarme, a senha é solicitada de novo. A senha fica fora do pedido armazenado e do cache de mutações. HTTP 409 acompanha o pedido já em andamento; HTTP 503 informa que o servidor está sem conexão com o broker. O resultado e os últimos cinco pedidos mostram status, motivo, horário e solicitante, incluindo `painel` nos registros anteriores à autenticação.

Em fixtures, os comandos percorrem o ciclo localmente, sem rede. Use `?command=refuse` para recusa e `?command=silent` para ausência de confirmação; sem esse parâmetro, a central simulada confirma e disponibiliza um novo retrato. O histórico inicial e os resultados vêm dos exemplos `commands/` do contrato. O cenário `?fixture=offline` mantém os controles indisponíveis.

## Estatísticas e Histórico

Estatísticas abre para admin e morador, com a mesma central do Painel. A seleção fica em `device_id` na URL. Zona, período e inclusão de testes consultam `/api/stats`; contagens, proporções, tempos, série e posições vêm prontos da API. O painel apenas formata porcentagens, durações e datas. Testes começam excluídos; quando há somente disparos de teste, o aviso oferece incluí-los.

Os atalhos de 24 h, 7 dias (padrão) e 30 dias usam janelas móveis, atualizadas em cada consulta, preservando milissegundos para incluir eventos recebidos no mesmo segundo. O intervalo livre usa início e fim no fuso do navegador, enviados em ISO com fuso. Erros 422 aparecem no formulário. O gráfico respeita `bucket` e `timezone` da resposta e oferece todos os intervalos em tabela, inclusive os zerados. A tabela por zona permite rolagem horizontal no celular. Avisos SSE de evento, estado e conexão invalidam todas as consultas de estatísticas da central; os números não são somados localmente.

O Histórico mantém central, zona, tipo, período e inclusão de testes na URL. Um link com intervalo livre preserva as datas exatas; atalhos representam períodos relativos ao instante da consulta. São exibidos até 50 eventos, ordenados pelo recebimento mais recente, com início inclusivo e fim exclusivo. A chave de testes mantém o padrão já existente do Histórico (incluídos).

Em demonstração, Estatísticas usa os exemplos fixos do contrato: `stats.week.json` por padrão, `stats.zone.json` para zona 1 e `stats.only_test.json` para um intervalo de 24 h sem testes (este cenário tem precedência). Os filtros escolhem esses exemplos, sem recalcular seus números. A tela informa o período, a zona e a inclusão de testes efetivamente descritos no exemplo; por isso podem diferir dos controles. Os demais filtros não geram novas métricas simuladas. Já o Histórico aplica os filtros localmente sobre `events.list.json`, usando `received_at`. Esses exemplos não demonstram a atualização de estatísticas por um disparo real.

## Manutenção e Diagnóstico

O painel mostra a zona isolada pelo estado `ISOLADA`, o selo "Em falha" pela flag `fault` e "Degradada" por `deg` ou pelo estado `AL_DEG`. Os selos podem coexistir; falha e isolamento usam apresentação de manutenção. `AL_DEG` continua sendo alarme e a flag `al` pode aparecer como "Alarme ativo". O aviso de modo degradado usa somente `DeviceOverview.degraded`, sem inferência pelas zonas ou pelos sensores.

Eventos `fault` mostram "Falha ativada", "Falha encerrada" ou "Falha" conforme `fault_active` seja verdadeiro, falso ou ausente/nulo. `zone_fault` aparece como "Falha de zona"; códigos desconhecidos são preservados. O filtro de tipo do Histórico continua usando `fault`.

Diagnóstico abre somente para admin e compartilha a central selecionada. O acesso direto de morador mostra "Sem permissão" antes de montar consultas da central. Os dados usam o overview existente, atualizado a cada 15 s e pelos avisos SSE, incluindo `diag`; não há endpoint novo. Memória usa kB decimais (1000 bytes), Wi-Fi usa dBm e qualidade Bom (≥ −60), Regular (≥ −75) ou Fraco. Tempo ligado e horário são os do último diagnóstico recebido, sem avanço local do contador. Firmware, boot, motivo do reset e horários de conexão continuam disponíveis quando ainda não existe `diag`; offline mantém os últimos dados com aviso de desatualização. Valores ausentes são informados e resets desconhecidos são exibidos como vieram.

O cenário `?fixture=maintenance` carrega `device.maintenance.json` e acrescenta `events.faults.json` ao Histórico. Inclui falha, isolamento, alarme degradado e diagnóstico com fila/reconexões; para morador, `diag` continua nulo. O cenário `empty` permite conferir o estado de espera do Diagnóstico. Os menus preservam somente `device_id`, `fixture`, `command`, `login` e `disarm`, evitando transportar filtros de uma tela para outra. Links compartilháveis do Histórico continuam preservando seus próprios filtros.

## Organização

A sessão real usa somente o cookie HttpOnly da API, enviado com `credentials: 'same-origin'` pelo proxy do Vite. O painel não guarda token nem senha. `useMe()` fornece o usuário; rotas de dados só montam após a verificação. Um 401 fora do login limpa o cache e volta ao login, preservando apenas um destino interno seguro. O botão Sair funciona no cabeçalho desktop e no menu móvel, e só limpa o cache após o logout no servidor. Se o servidor não confirmar a saída, aparece uma falha com opção de tentar novamente. A preferência de tema é o único uso de `localStorage`.

- `src/api/schema.d.ts`: tipos gerados do OpenAPI, sem edição manual.
- `src/api/client.ts`: transporte HTTP e fixtures, com filtros iguais aos da API.
- `src/api/queries.ts`: consultas com chaves que incluem todos os filtros e mutação de comandos; overview a cada 15 segundos e comando pendente a cada 2 segundos, como reserva ao SSE.
- `src/api/live.ts`: avisos SSE invalidam os dados da central; reconexões recuperam consultas que possam ter perdido avisos.
- `src/lib/domain.ts`: rótulos, tons e ícones de todos os estados e eventos, com apresentação explícita para valores desconhecidos.
- `src/lib/zones.ts`: nomes das zonas e dos sensores A/B.
- `src/features/`: telas de acompanhamento, histórico e estatísticas; sem acesso direto a `fetch`.
- `src/app/`: layout e navegação, com seleção da central compartilhada entre as telas. Cada tela fornece seu próprio título e descrição ao `PageHeading`.

O tema escuro é o padrão. A preferência é salva neste navegador. A navegação lateral aparece a partir de 1024 px; em telas menores, o menu fica no cabeçalho. A grade de zonas usa uma, duas ou quatro colunas. No celular, eventos aparecem em cartões.

Tailwind v4, TanStack Query, React Router, lucide e date-fns seguem a stack definida. Os componentes Button, Skeleton e AlertDialog foram obtidos pela CLI do shadcn/ui. Base UI, `class-variance-authority`, `cn`, Geist e os estilos `shadcn`/`tw-animate-css` são dependências desses componentes e do tema gerado pela CLI.

Input e Label usam os componentes do mesmo registry oficial `base-nova`, sem dependências adicionais. O conteúdo foi obtido diretamente do registry após timeout da CLI.

Chart usa o mesmo registry oficial e adiciona apenas Recharts 3.8.0 e suas dependências transitivas. A rota de Estatísticas carrega o gráfico sob demanda. As barras mostram o total e, ao lado, quantos desses disparos foram degradados.

Prettier padroniza o código com largura de referência de 100 colunas, aspas simples e sem ponto e vírgula. Use `pnpm format` para aplicar e `pnpm format:check` para conferir; `pnpm lint` também verifica a formatação. O schema gerado e o lockfile são preservados pelas ferramentas que os geram. `shadcn`, `tailwindcss` e `@tailwindcss/vite` ficam em `devDependencies`, pois participam da geração e do build.

## Validação

```powershell
pnpm gen:api
pnpm lint
pnpm test
pnpm build
```

Vitest cobre estados, eventos, sensores, cenários de fixtures, filtros, falhas HTTP, sinais SSE, reconexão e apresentação dos estados de alarme, offline e vazio. Também cobre resultados e motivos de comandos, confirmação do desarme, reenvio com o mesmo UUID, HTTP 201/200/404/409/422/503 e rebusca até o resultado terminal sem SSE. A inspeção de navegador deve percorrer ambas as rotas, os três cenários e os dois temas em 375 px e 1440 px, além do diálogo de desarme, menu móvel e filtro “Incluir testes”.

Vitest também cobre sessão revogada e limpeza do cache, destinos internos seguros após login, login 401/429, senha no desarme (403/429), reenvio sem guardar credencial, papéis nos menus e na Auditoria, logout e expiração detectada pelo erro do SSE. A inspeção da FT-003 inclui Login, diálogo com senha e Auditoria nas mesmas larguras e temas.

Vitest cobre também parâmetros da API v0.4, intervalo com fuso, precisão de milissegundos nas janelas móveis, chave padrão de testes, aviso de ocultos e seu botão, proporção nula, durações, série horária/diária, filtros compartilháveis e invalidação de estatísticas pelo SSE. A inspeção da FT-005 inclui Estatísticas e Histórico em 375 px e 1440 px nos dois temas, tabela alternativa do gráfico e comparação com API real e simulador (CA-6, CA-7 e CA-8).

Vitest cobre também combinações dos selos de manutenção, modo degradado, falhas ativadas/encerradas sem confundir `false` com ausência, código desconhecido, limites de RSSI, kB, tempo ligado, resets, `diag` ausente e acesso por papel. Os links dos menus são verificados nos layouts móvel e desktop. A inspeção da FT-004 percorre Painel, Histórico e Diagnóstico em 375 px e 1440 px, nos dois temas, além dos dados da API real e do simulador.

As evidências de execução ficam nas tabelas das specs FT-001, FT-002, FT-003, FT-004 e FT-005. A validação com simulador e as medições ponta a ponta exigem integração com o backend; o LWT e os ensaios físicos da ESP32 exigem hardware. Testes isolados do frontend não demonstram esses critérios.
