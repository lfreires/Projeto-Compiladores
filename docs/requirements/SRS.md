# SRS — Requisitos do sistema

Fonte de verdade dos requisitos. Cada requisito tem ID estável, origem e etapa.
Origem: `PDF-nn` = slide do material da disciplina; `PROF` = requisito complementar do professor;
`USR` = requisito do autor. Etapa: `E1` (software/gateway), `E2` (FPGA/física).
O mapeamento para features e testes está em [TRACEABILITY.md](TRACEABILITY.md).

## 1. Funcionais

### Detecção e central (FPGA)

| ID | Requisito | Origem | Etapa |
|---|---|---|---|
| RF-01 | Quatro zonas, cada uma com dois sensores dos pares reservados G6. | PDF-06, PDF-09 | E2 |
| RF-02 | Uma MEF por zona com os estados `ISOLADA`, `MONITORA`, `VIGIA`, `CONFIRMA`, `AL_NORMAL`, `AL_DEG`; `AL` sobe na primeira evidência válida. | PDF-12..14 | E2 |
| RF-03 | Sem confirmação pelo segundo sensor até `Tcorr` (padrão 0,1 s, ajustável), a zona entra em `AL_DEG`; `01↔10` ou retorno a `00` não reiniciam o contador; no limite, `RU=11` tem prioridade. | PDF-14 | E2 |
| RF-04 | `F=1` (falha diagnosticada) ativa `DEG` sem esperar `Tcorr`; qualquer evidência válida ainda dispara. | PDF-11, PDF-13 | E2 |
| RF-05 | `AL` retido até o desarme; `DEG` tardio retido até reconhecimento e teste válido. | PDF-13, PDF-14 | E2 |
| RF-06 | Injeção de falhas por zona (somente A, somente B, confirmação, sensor travado, falha de conexão) com indicação TESTE no painel. | PDF-15 | E2 (E1: painel) |
| RF-07 | Isolamento de zona (`EN=0`) exibido como `ISOLADA`, com cobertura reduzida e `MODO_DEGRADADO` ativo. | PDF-12, PDF-18 | E2 (E1: painel) |
| RF-08 | MEF central com prioridades; atraso configurável de 0 a 120 s iniciado pelo primeiro `AL_Z`; ao vencer, aciona som e contramedidas; com zero, atua no limite de ciclos definido. | PDF-20 | E2 |
| RF-09 | Display da Basys 3 indica `A` (armado), `d` (desarmado) e `U` (disparo). | PDF-20 | E2 |
| RF-10 | Alarme sonoro por buzzer (sirene 12 V opcional) com estágio de potência compatível. | PDF-20 | E2 |
| RF-11 | Matriz de contramedidas (cerca, estrobo, névoa) com ao menos duas saídas demonstradas com carga representativa, na presença do professor. | PDF-21..24 | E2 |

### Gateway ESP32

| ID | Requisito | Origem | Etapa |
|---|---|---|---|
| RF-12 | Interface FPGA–ESP32 transporta estado e eventos por zona com confirmação, `MODO_DEGRADADO`, pedidos de arme/desarme e `CMD_ACK` + resultado; prevê heartbeat, reset via EN e diagnóstico separado. | PDF-18, PDF-19 | E1 (contrato), E2 |
| RF-13 | Task Watchdog nas tarefas críticas, alimentado só após progresso verificado; motivo do reset registrado; após reinício, relê o estado da central, reconecta e não executa comandos antigos. | PDF-19, PDF-36 | E1 |
| RF-14 | Sem Wi-Fi: reconexão com espera progressiva; eventos preservados em fila local e entregues após a reconexão. | PDF-19, PDF-25 | E1 |
| RF-15 | Modo debug gera, por botões físicos e console serial, eventos artificiais no mesmo contrato da central real, sem implementar a lógica do FPGA; ausente nos builds de produção. | USR | E1 |

### Comunicação e segurança

| ID | Requisito | Origem | Etapa |
|---|---|---|---|
| RF-16 | MQTT obrigatório com TLS, validação do certificado do servidor e autenticação; credenciais de dispositivo e de usuário separadas. | PDF-25, PROF | E1 |
| RF-17 | QoS 1 com `event_id` e `cmd_id`; reenvios deduplicados; rede indisponível visível no painel. | PDF-25 | E1 |
| RF-18 | Comando com estado-alvo e validade curta; painel mostra *pendente* até a resposta e depois *confirmado*, *recusado* ou *sem confirmação*. | PDF-25, PDF-32 | E1 |
| RF-19 | Comando repetido com o mesmo `cmd_id` devolve o resultado conhecido, sem nova execução. | PDF-32 | E1 |
| RF-20 | Desarme exige confirmação autenticada. | PDF-32 | E1 |

### Backend, dados e painel

| ID | Requisito | Origem | Etapa |
|---|---|---|---|
| RF-21 | Histórico registra `event_id`, `incident_id`, sequência, horário do evento e do recebimento, zona, tipo, estado, degradação, motivo e indicador TESTE. | PDF-30 | E1 |
| RF-22 | Confirmação pelo segundo sensor atualiza o mesmo incidente; a contagem de disparos permanece única. | PDF-30 | E1 |
| RF-23 | Base de dados com histórico de uso, disparos, falhas e dados estatísticos. | PROF | E1 |
| RF-24 | Eventos de teste identificados e excluíveis das estatísticas. | USR, PDF-15 | E1 |
| RF-25 | Painel mostra arme/desarme, as quatro zonas, conexão, última atualização, isolamento e manutenção, distinguindo dado recente de antigo. | PDF-30 | E1 |
| RF-26 | Painel acessível em PC e celular. | PDF-04, PDF-39 | E1 |

### Notificações

| ID | Requisito | Origem | Etapa |
|---|---|---|---|
| RF-27 | Disparo gera alerta por e-mail, SMS ou WhatsApp. | PDF-30 | E1 |
| RF-28 | Ao menos dois canais distintos ou dois contatos cadastrados. | PROF | E1 |
| RF-29 | O alerta informa central, zona(s) violada(s), data/hora, tipo, estado do alarme, degradação, motivo e indicação de teste. | PROF, USR | E1 |
| RF-30 | Alertas não são duplicados nem excessivos. | USR | E1 |

### Inteligência artificial

| ID | Requisito | Origem | Etapa |
|---|---|---|---|
| RF-31 | Funções `consultar_eventos` e `calcular_estatisticas` por zona e período; o backend calcula contagens, proporção de disparos degradados e tempo em falha. | PDF-31 | E1 |
| RF-32 | O agente responde com período, números e uma ação coerente (ex.: verificar cabo, alinhamento, resposta do sensor). | PDF-31 | E1 |
| RF-33 | A IA contribui para análise e redução de falsos positivos. | PROF | E1 |
| RF-34 | Texto e voz chegam à mesma aplicação autenticada e às mesmas funções; arme/desarme por voz sob as mesmas regras do painel. | PDF-31, PDF-32, PDF-36 | E1 |

## 2. Não funcionais

| ID | Requisito | Origem |
|---|---|---|
| RNF-01 | A central continua decidindo sem Wi-Fi, ESP32, backend, nuvem ou IA. | PDF-02, PDF-25, PDF-36 |
| RNF-02 | Latência máxima de resposta local definida e timing do FPGA atendido. | PDF-03, PDF-36 |
| RNF-03 | IA nunca decide: o backend calcula, autoriza e valida; a IA não impede disparos nem oculta falhas. | PDF-03, USR |
| RNF-04 | Nenhuma credencial versionada; repositório público sem exposição de segredos ou infraestrutura sensível. | PDF-25, USR |
| RNF-05 | Infraestrutura principal na GCP, com custo viável e sem cobranças inesperadas (orçamento e alertas). | USR |
| RNF-06 | Todo o fluxo de software testável localmente, sem depender da GCP. | USR |
| RNF-07 | Código legível, modular e explicável; o autor modifica ao vivo um tempo, limiar, par de sensores, indicação ou comportamento do painel. | PDF-37, PDF-39, USR |
| RNF-08 | Maquete com zonas removíveis, conectores identificados, central de cabos e Basys 3 encaixável. | PDF-16, PDF-17, PROF |
| RNF-09 | GPIOs em 3,3 V, adaptação de sinais de 5 V; 12 V restrito ao estágio de potência; sinal separado de potência. | PDF-17 |
| RNF-10 | VHDL com metodologia (MEFs explícitas, IPs no Block Design), sem implementações intertravadas ou improvisadas. | PDF-05, PROF |
| RNF-11 | Repositório reproduzível: README, BD, Tcl, XDC, IPs, VHDL, firmware, aplicação, banco, figuras e instruções de montagem. | PDF-34 |
| RNF-12 | Relatório digital e impresso; vídeo no YouTube referenciado no relatório e no GitHub. | PDF-34 |
| RNF-13 | Na apresentação: Vivado aberto e conectado à Basys 3; aplicação, dashboards e alertas acessíveis. | PDF-39, PROF |
| RNF-14 | Limites e cotas da solução de nuvem documentados. | PDF-26 |
