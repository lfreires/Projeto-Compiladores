# Registro de decisões

Fonte de verdade das decisões do projeto. Cada decisão aprovada recebe um ID `D-NNN`.
Decisões com impacto arquitetural amplo serão promovidas a ADR (`docs/decisions/ADR-NNN-*.md`)
quando o Spec Definition Package completo for montado.

| ID | Decisão | Status |
|---|---|---|
| D-001 | Ritmo acelerado: fluxo vertical local primeiro | Aprovada |
| D-002 | ESP32 clássica WROOM-32 | Aprovada |
| D-003 | Equipe de uma pessoa | Aprovada |
| D-004 | Firmware Arduino (C++), espMqttClient, PlatformIO | Aprovada |
| D-005 | Backend Python + FastAPI, monólito modular | Aprovada |
| D-006 | PostgreSQL | Aprovada |
| D-007 | Frontend React web responsivo, sem app nativo | Aprovada |
| D-008 | Contrato MQTT v1 com QoS 1 | Aprovada |
| D-009 | Google Cloud Platform como nuvem; desenvolvimento local em Docker | Aprovada |
| D-010 | Spec Definition Package completo antes do desenvolvimento paralelo | Aprovada |
| D-011 | FT-001 dividida em três frentes paralelas: backend, firmware e painel | Aprovada |
| D-012 | Frentes paralelas em git worktrees, uma branch por frente, integração por pull request | Aprovada |
| D-013 | Frontend com shadcn/ui + Tailwind CSS | Aprovada |
| D-014 | Tema escuro por padrão com alternância para claro | Aprovada |
| D-015 | Validade dos comandos: 15 s | Aprovada |
| D-016 | Gateway recusa comandos enquanto o relógio não sincronizou | Aprovada |
| D-017 | Debug Source responde a comandos no modo escolhido no console (aceita, recusa, silêncio) | Aprovada |
| D-018 | Repositório no GitHub (`lfreires/Projeto-Compiladores`), privado durante o desenvolvimento | Aprovada |
| D-019 | Autenticação própria: usuário e senha no PostgreSQL, senha com hash Argon2 (resolve P-04) | Aprovada |
| D-020 | Sessão em cookie HttpOnly no servidor, expira após 12 h sem uso | Aprovada |
| D-021 | Contas criadas só por script; desarme pede a senha de novo | Aprovada |
| D-022 | Papéis `admin` e `morador`: os dois armam e desarmam; só o admin vê diagnóstico e auditoria | Aprovada |
| D-023 | Nas estatísticas, um disparo é um incidente (várias zonas no mesmo episódio contam 1; por zona, conta cada zona envolvida) | Aprovada |
| D-024 | Eventos de teste ficam fora das estatísticas por padrão, com chave "Incluir testes" e aviso quando só há dados de teste | Aprovada |
| D-025 | Período por atalhos (24 h, 7 dias, 30 dias) ou início/fim livres; gráficos por hora até 48 h, senão por dia, no fuso de São Paulo | Aprovada |
| D-026 | Cenários de teste avançados (falha, isolamento, degradação, simultâneos, recuperação) só pelo console serial; os 4 botões seguem sendo as zonas (resolve P-07) | Aprovada |
| D-027 | Interface FPGA ↔ ESP32: UART para os dados + GPIOs dedicados (`HEARTBEAT`, `EN_RESET`, `MODO_DEGRADADO`) (resolve P-02) | Aprovada |
| D-028 | Projeto da Basys 3 no repositório: Block Design oficial gerado por script Tcl (módulos VHDL como blocos), top em VHDL com as mesmas ligações para a simulação com GHDL no CI (FT-011) | Aprovada |
| D-029 | Zona 3 passa a ser vibração (SW-420) + infravermelho reflexivo (FC-51/TCRT5000, saída ativa em 0), no lugar do sensor de força | Aprovada |
| D-030 | Atuadores por tipo de alarme: alarme degradado (um sensor só ou com falha) liga só o estrobo; alarme confirmado pelos dois sensores liga sirene, estrobo e névoa. Sirene e estrobo ficam até o desarme manual; a névoa liga por 15 s | Aprovada |
| D-031 | O IR reflexivo da zona 3 é lido como ativo em 1 (pull-down), conforme o módulo medido na bancada; complementa a D-029 | Substituída pela D-033 |
| D-032 | O ultrassom da zona 2 detecta objetos a menos de ~5 cm (antes 15 cm): a parede da bancada fica a ~7 cm do sensor | Aprovada |
| D-033 | Zona 3: vibração (SW-420) e IR são lidos como ativos em 0, com pull-up. Nos módulos da bancada, o LED de sinal (DO-LED) acende junto com o de energia quando o sensor detecta; esse é o estado ativo | Aprovada |
| D-034 | Reed da zona 2 é normalmente aberto: com a porta fechada o ímã fecha o contato e o pino lê 1. Lido como ativo em 0 com pull-down; fio solto = porta aberta (alarma) | Aprovada |
| D-035 | GCP: VM única e2-micro em `us-east1` com o docker compose, num projeto dedicado; painel em HTTPS pelo Caddy com `<ip>.sslip.io` e Let's Encrypt; broker na 8883 com a CA própria; SSH só via IAP; orçamento de R$ 60/mês (conta de faturamento em reais, ≈ US$ 10) com alertas (resolve P-03) | Aprovada |
| D-036 | Nome do projeto: "Projeto Embarcados" (README, painel, documentação e nome de exibição na GCP). O ID do projeto na GCP (`projeto-newton-2612`), a pasta local e o nome do repositório no GitHub ficam como estão (resolve P-10) | Aprovada |

## Decisões pendentes

| ID | Pergunta | Bloqueia | Proposta atual |
|---|---|---|---|
| P-01 | Qual o prazo final da disciplina? | Planejamento | — |
| P-02 | ~~Interface FPGA–ESP32: UART, GPIO paralelo ou UART + GPIOs dedicados?~~ (resolvida em D-027) | FT-009 | — |
| P-03 | ~~Topologia na GCP (VM única x VM + Cloud Run + Cloud SQL), região, orçamento~~ (resolvida em D-035) | FT-008 | — |
| P-04 | ~~Autenticação de usuários~~ (resolvida em D-019 a D-022) | FT-003 | — |
| P-05 | Canais de notificação (e-mail + Telegram, WhatsApp ou SMS) | FT-006 | — |
| P-06 | Estratégia de IA (modelo/serviço, funções, voz) | FT-007 | Gemini via Vertex AI + funções do backend |
| P-07 | ~~Gatilhos de eventos artificiais avançados (botões extras x console x combinações)~~ (resolvida em D-026) | FT-004 | — |
| P-08 | ~~Criação do repositório no GitHub~~ (resolvida em D-018); quando torná-lo público | Entrega final | Público na entrega |
| P-09 | Barreira óptica: FC-51 refletivo x emissor + receptor | Etapa 2 | — |
| P-10 | ~~Nome do projeto~~ (resolvida em D-036) | README | — |

---

## D-001 — Ritmo acelerado, fluxo vertical local primeiro
- **Contexto:** o usuário quer ESP32 + backend + front funcionando no mesmo dia (2026-12-03).
- **Alternativas:** processo completo de definição (7 rodadas) antes de codar; codar sem spec.
- **Justificativa:** spec mínima (contrato + feature) preserva o SDD sem bloquear a entrega.
- **Resultado:** FT-001 roda 100% local (Docker); demais rodadas seguem em paralelo.
- **Impactos:** prazo final da disciplina ainda **em aberto**; GCP, IA, UART e notificações reais ficam para features seguintes.

## D-002 — ESP32 clássica WROOM-32
- **Alternativas:** ESP32-S3 (USB-JTAG nativo), ESP32-C3/C6.
- **Justificativa:** placa disponível; recursos suficientes.
- **Impactos:** GPIO 34–39 só entrada e sem pull-up; evitar strapping (0, 2, 5, 12, 15) e flash (6–11) para entradas; UART2 (GPIO 16/17) reservada à Basys 3; fila offline limitada por 520 KB de SRAM. Modelo exato do DevKit a confirmar com `esptool`.

## D-003 — Equipe de uma pessoa
- **Impactos:** código priorizando explicabilidade (arguição individual); revisão humana única, logo CI, testes de contrato e revisão de código por pull request têm peso maior.

## D-004 — Firmware Arduino com espMqttClient, compilado pelo PlatformIO
- **Alternativas:** ESP-IDF puro (recomendado inicialmente), Arduino com módulos em C, PubSubClient.
- **Justificativa:** escolha do usuário pela familiaridade e velocidade. PlatformIO permite abrir tudo no VS Code e fixa versões de bibliotecas.
- **Mitigação:** PubSubClient publica só QoS 0; por isso usamos **espMqttClient** (QoS 1, TLS, LWT). Código modular em `.h/.cpp`, `main.cpp` apenas compõe os módulos; watchdog via API `esp_task_wdt` do IDF exposta pelo core.
- **Impactos:** código é C++ (estilo C sem hierarquias de classes); testes unitários via `pio test` no ambiente `native` quando aplicável.

## D-005 — Backend Python + FastAPI, monólito modular
- **Alternativas:** TypeScript (Fastify), Go.
- **Justificativa:** escolha do usuário; FastAPI é legível, tipado (Pydantic), gera OpenAPI e tem bom ecossistema de IA.
- **Impactos:** `aiomqtt`, SQLAlchemy 2 (async) + Alembic, `pytest`. Backend roda em contêiner Linux (o `aiomqtt` não funciona com o event loop padrão do Windows).

## D-006 — PostgreSQL
- **Alternativas:** Firestore, SQLite.
- **Justificativa:** dados relacionais (eventos ↔ incidentes ↔ comandos) e estatísticas em SQL verificável, base para as funções do agente de IA.
- **Impactos:** Docker local; hospedagem na GCP decidida na rodada de infraestrutura.

## D-007 — Frontend React web responsivo
- **Alternativas:** React + Capacitor, React Native (Expo), PWA.
- **Justificativa:** escolha do usuário. Responsivo atende "acessível em PC e celular" (PDF, slide 39).
- **Risco registrado:** o professor cita "desenvolvimento mobile e frameworks"; se cobrado, um PWA instalável resolve sem reescrita.
- **Impactos:** sem push nativo; canais de notificação tendem a ser e-mail + mensageria (a decidir).

## D-008 — Contrato MQTT v1 com QoS 1
- **Resultado:** ver [`contracts/mqtt/README.md`](../../contracts/mqtt/README.md).
- **Justificativa:** PDF slide 25 exige QoS 1, `event_id`, `cmd_id`, fila local e comandos com validade curta.

## D-009 — GCP como nuvem; desenvolvimento local em Docker
- **Alternativas:** Render (descartado: não expõe TCP para o broker MQTT e serviços gratuitos hibernam), plataformas IoT white-label (descartadas pelo usuário).
- **Justificativa:** GCP não oferece broker MQTT gerenciado (Cloud IoT Core descontinuado em 2023; Pub/Sub não é MQTT), portanto o broker (Mosquitto) roda em VM. O mesmo `docker compose` do ambiente local pode ser levado a uma VM.
- **Impactos:** topologia exata (VM única x VM + Cloud Run + Cloud SQL), custos e encerramento serão decididos na rodada de infraestrutura. Nada é provisionado sem autorização explícita.

## D-010 — SDD antes do desenvolvimento paralelo
- **Contexto:** a primeira tentativa misturou especificação e código no mesmo fluxo, sem pontos de revisão.
- **Resultado:** pacote completo (requisitos, arquitetura, contratos, padrões, features, prompts) aprovado antes de dividir o trabalho. Features sem decisão ficam `DRAFT`.

## D-011 — FT-001 em três frentes paralelas
- **Alternativas:** desenvolvimento sequencial; divisão por camada sem contratos.
- **Justificativa:** com os contratos MQTT e da API fixados, backend, firmware e painel evoluem de forma independente; o painel usa as fixtures da API enquanto o backend é concluído.
- **Resultado:** WS-A (backend + simulador), WS-B (firmware), WS-C (painel).

## D-012 — Worktrees e pull requests
- **Alternativas:** uma única pasta trocando de branch; uma branch única compartilhada.
- **Justificativa:** uma pasta só pode estar numa branch por vez; worktrees permitem frentes simultâneas sem interferência, compartilhando o mesmo histórico.
- **Resultado:** pasta principal (dona do Docker e dos segredos locais) + uma worktree por frente paralela; integração ao `main` por pull request revisado. Detalhes em [GIT_WORKFLOW.md](../engineering/GIT_WORKFLOW.md).

## D-013 — shadcn/ui + Tailwind CSS
- **Alternativas:** Mantine, MUI.
- **Justificativa:** visual moderno de dashboard, componentes dentro do projeto (personalizáveis), acessíveis, gráficos prontos para a FT-005.

## D-014 — Tema escuro padrão + claro alternável
- **Justificativa:** cores de estado se destacam na apresentação; modo claro para impressão do relatório.

## D-015 — Validade dos comandos: 15 s
- **Alternativas:** 10 s, 30 s.
- **Justificativa:** folga para rede e para diferença de relógio de alguns segundos entre servidor e
  gateway (medido: relógio do PC 4,4 s atrás do NTP), sem permitir execução de ordem antiga.
- **Impactos:** `expires_at = issued_at + 15 s`; sem resultado até lá, o comando vira *sem confirmação*.

## D-016 — Sem relógio sincronizado, comando recusado
- **Alternativas:** aceitar confiando que o broker não guarda comandos (sessão limpa).
- **Justificativa:** nunca executar um comando cuja idade não pode ser verificada (PDF, slides 19 e 25).
- **Impactos:** resposta `RECEIVED/INVALID` com motivo `clock_not_synced`; ocorre só nos primeiros segundos após o boot.

## D-017 — Resposta simulada escolhida no console
- **Alternativas:** sempre aceitar.
- **Justificativa:** demonstra os três resultados exigidos (confirmado, recusado, sem confirmação) antes da Basys 3.
- **Impactos:** comando `reply accept|refuse|silent` no Debug Source; respostas marcadas como teste;
  nenhuma regra de autorização da central é reproduzida (regra R1).

## D-018 — Repositório no GitHub
- **Contexto:** o usuário criou o repositório e autorizou o envio do `main` e das branches da FT-001.
- **Resultado:** remoto `origin`; privado enquanto o trabalho está em andamento; tornar público para a
  entrega (exigência do PDF, slide 34). Integração por pull request (D-012) e CI na FT-010.
- **Impactos:** minutos do GitHub Actions contam na cota mensal do plano gratuito enquanto for privado;
  o e-mail configurado no Git aparece nos commits quando o repositório ficar público.

## D-019 — Autenticação própria
- **Alternativas:** Firebase Authentication / Identity Platform.
- **Justificativa:** sem custo nem conta externa, funciona igual no ambiente local e na GCP (RNF-06),
  e cada passo (hash, sessão, autorização) é explicável na arguição.
- **Impactos:** tabelas `users`, `user_sessions` e `audit_log`; senha com Argon2id (`argon2-cffi`);
  a segurança do login passa a ser responsabilidade do projeto (limite de tentativas, mensagens
  que não revelam se o usuário existe).

## D-020 — Sessão em cookie protegido
- **Alternativas:** token JWT no `localStorage` enviado em cabeçalho.
- **Justificativa:** o JavaScript não lê o cookie (`HttpOnly`), o que impede roubo por script; o
  `EventSource` do tempo real envia o cookie sozinho, sem cabeçalho; sessão no servidor pode ser
  encerrada na hora (Sair, troca de senha, conta desativada).
- **Impactos:** `SameSite=Strict`; `Secure` ligado fora do ambiente local; validade renovada a cada
  uso, expira após 12 h ociosa.

## D-021 — Contas por script; senha de novo no desarme
- **Alternativas:** tela de usuários no painel; desarme só com o diálogo de confirmação.
- **Justificativa:** escopo menor para uma única casa; o RF-20 pede confirmação **autenticada**, e
  pedir a senha protege um painel esquecido aberto.
- **Impactos:** comando `python -m app.cli` (criar, trocar senha, desativar, listar); `DISARM` leva
  `password`, conferida pelo backend antes de publicar; senha errada → 403 e registro na auditoria.

## D-022 — Papéis
- **Alternativas:** morador só visualiza; sem papéis.
- **Justificativa:** os dois moradores precisam armar e desarmar; informações técnicas ficam com o admin.
- **Impactos:** `diag` do overview vem `null` para `morador`; `GET /api/audit` só para `admin`;
  a FT-004 usa o mesmo papel para o diagnóstico avançado.
