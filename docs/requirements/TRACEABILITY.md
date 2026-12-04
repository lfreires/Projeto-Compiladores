# Rastreabilidade

Requisito ([SRS](SRS.md)) → feature ([roadmap](../../specs/ROADMAP.md)) → evidência.
Atualize a coluna **Evidência** quando o teste for de fato executado (regra R5 de `docs/engineering/ENGINEERING_GUIDELINES.md`).

## Requisitos da Etapa 1

| Requisito | Feature(s) | Verificação | Evidência |
|---|---|---|---|
| RF-12 interface FPGA–ESP32 (contrato) | FT-009 | Vetores de teste do protocolo | — |
| RF-13 watchdog e recuperação | FT-001 (WDT), FT-002 (comandos antigos), FT-009 (reler estado) | Travamento injetado (`hang`) + motivo do reset no `status` | 2026-12-04: ESP32 real, reset TASK_WDT publicado |
| RF-14 fila offline e reconexão | FT-001 | CA-8 da FT-001 | 2026-12-04: ESP32 real com broker parado 20 s |
| RF-15 modo debug | FT-001 (botões/console), FT-004 (cenários) | Build de produção sem o Debug Source | 2026-12-04: release sem símbolos do Debug Source |
| RF-16 MQTT/TLS/autenticação | FT-001 (dispositivo), FT-003 (usuário) | Conexão recusada sem certificado/credencial | — |
| RF-17 QoS 1 e deduplicação | FT-001 | CA-2 da FT-001 | 2026-12-04: integração + simulador (`replay`) |
| RF-18 ciclo de vida do comando | FT-002 | Testes de comando pendente/confirmado/recusado/expirado | — |
| RF-19 `cmd_id` idempotente | FT-002 | Reenvio do mesmo comando | — |
| RF-20 desarme autenticado | FT-002, FT-003 | Desarme sem confirmação é negado | — |
| RF-21 campos do histórico | FT-001, FT-005 | Teste de persistência | — |
| RF-22 incidente único | FT-001 | `test_incident_rules.py`, integração (CA-5, CA-6) | 2026-12-04: unitários, integração e simulador |
| RF-23 base estatística | FT-005 | Consultas agregadas | — |
| RF-24 exclusão de testes | FT-005 | Estatística com/sem `test` | — |
| RF-25 painel | FT-001, FT-004 | CA-3 e CA-7 da FT-001 | — |
| RF-26 PC e celular | FT-001 | Inspeção em 375 px e 1440 px | — |
| RF-27 alerta por e-mail | FT-001 | CA-4 da FT-001 | 2026-12-04: e-mail recebido no Mailpit (simulador) |
| RF-28 dois canais | FT-006 | Alerta recebido nos dois canais | — |
| RF-29 conteúdo do alerta | FT-001, FT-006 | `test_alert_email.py` + Mailpit | 2026-12-04: unitário e e-mail real conferido |
| RF-30 sem alertas repetidos | FT-001, FT-006 | Restrição única + teste | 2026-12-04: confirmação não gera e-mail (CA-6) |
| RF-31..RF-34 IA | FT-005 (funções), FT-007 (agente) | Perguntas com resposta conhecida | — |
| RNF-01 central independente | E2 + FT-009 | Demonstração sem internet | — |
| RNF-03 IA não decide | FT-007 | Revisão + testes de autorização | — |
| RNF-04 segredos | FT-001, FT-010 | Varredura de segredos no CI | — |
| RNF-05 / RNF-14 GCP e custos | FT-008 | Orçamento, alertas e inventário de recursos | — |
| RNF-06 teste local | FT-001 | Stack local + simulador | 2026-12-04: fluxo completo sem GCP |
| RNF-07 código explicável | todas | Revisão cruzada | — |
| RNF-11 reprodutibilidade | FT-010 | Instalação do zero seguindo o README | — |

Requisitos `E2` (RF-01..RF-11, RNF-02, RNF-08..RNF-10, RNF-13) serão rastreados quando as
features da Etapa 2 forem especificadas.

## Rubricas

Critérios de avaliação (PDF, slides 35–38) tratados como requisitos. Nível alvo: Completo (100%).

| Rubrica | Critério | Pts | Evidência planejada | Features |
|---|---|---|---|---|
| 1 Documentação | MEFs e requisitos | 8 | Tabelas de MEF, temporização e diagnóstico (Etapa 2) + SRS | E2, este pacote |
| 1 Documentação | Testes e resultados | 8 | Testbench, ensaios de falha/recuperação/integração, seções de evidência | todas |
| 1 Documentação | GitHub e reprodução | 8 | Fontes, BD/Tcl, IPs, XDC, firmware, app, instruções | FT-010, E2 |
| 1 Documentação | Relatório e YouTube | 6 | Relatório digital/papel, vídeo com MEFs e casos | final |
| 2 Protótipo | Quatro zonas e MEFs | 10 | Qualquer sensor dispara, DEG e recuperação corretos | E2 |
| 2 Protótipo | FPGA e Block Design | 8 | IPs integrados, timing, prioridades e latência | E2 |
| 2 Protótipo | Integração remota | 8 | MQTT protegido, painel, histórico, estatísticas, comando por voz | FT-001..FT-007 |
| 2 Protótipo | Maquete e cabos | 6 | Casa física, identificação, central de cabos, zonas removíveis | E2 |
| 2 Protótipo | Watchdog da ESP32 | 4 | Travamento injetado, reset, retomada, nenhum comando indevido | FT-001, FT-002 |
| 2 Protótipo | Som e contramedidas | 4 | Buzzer/sirene + duas contramedidas com o professor | E2 |
| 3 Arguição | Explicação técnica | 12 | Domínio de MEFs, interfaces, temporização, degradação e limites da LLM | [ACADEMIC](../academic/ACADEMIC.md) |
| 3 Arguição | Modificação solicitada | 12 | Alterar tempo, limiar, par, indicação ou painel ao vivo | RNF-07 |
| 3 Arguição | Diagnóstico | 6 | Analisar falha com evidências | logs + diag |

Roteiro de aceitação do sistema (PDF, slide 33) também exige: limites de atraso 0 e 120 s, duas
zonas disparando no mesmo ciclo, retirada do Wi-Fi e comandos vencidos.
