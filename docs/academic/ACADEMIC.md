# Entregas acadêmicas e preparação

Material de referência: `Projeto_Final_Sistemas_Embarcados_v8_4_zonas.pdf` (Prof. Newton Licciardi).
Critérios e pontuação: [TRACEABILITY.md › Rubricas](../requirements/TRACEABILITY.md#rubricas).

## Entregáveis

| Entregável | Exigência | Status |
|---|---|---|
| Repositório GitHub público | README, BD, Tcl, XDC, IPs, VHDL, firmware, aplicação, banco, figuras, montagem | Em construção |
| Relatório | Digital + cópia impressa no dia; tabelas de MEF, temporizações, testes, decisões | — |
| Vídeo no YouTube | Estados, transição por sensor, modo degradado e recuperação; link no relatório e no GitHub | — |
| Protótipo | Maquete, 4 zonas removíveis, central de cabos, Basys 3 encaixável | Etapa 2 |
| Demonstração | Vivado aberto e conectado à Basys 3; painel, dashboards e alertas acessíveis em PC e celular | — |
| Reserva de pares | Grupo G6 (P+O, R+U, V+F, M+C) | Definido |

**Prazo final:** pendente (P-01).

## Roteiro de demonstração (PDF, slide 33)

1. Sensores por zona: `01`/`10` → AL imediato; sem `11` até Tcorr → DEG; `11` no prazo → confirmação.
2. Falhas injetadas em cada MEF; GPIO, zona, motivo, alerta e saída do modo degradado.
3. Zonas removíveis: uma, várias e as quatro; isolar, desconectar, reconectar e diagnosticar.
4. Rede e watchdog: retirar Wi-Fi, travar tarefa, medir reset e retomada, comandos vencidos.
5. Saídas e estatísticas: buzzer/sirene, contramedidas com o professor, resposta do agente com dados conhecidos.
6. Limites de atraso 0 s e 120 s; duas zonas no mesmo ciclo; operação sem internet.

## Arguição individual — o que dominar

| Tema | Onde estudar |
|---|---|
| MEFs, Tcorr, degradação, prioridades | Etapa 2 (docs de FPGA) + contrato MQTT seção 4 |
| Interfaces FPGA–ESP32 e ESP32–nuvem | `contracts/fpga`, `contracts/mqtt` |
| Watchdog e recuperação | [FIRMWARE.md](../architecture/FIRMWARE.md) §8 |
| Fluxo de evento e comando | [SYSTEM_CONTEXT.md](../architecture/SYSTEM_CONTEXT.md) |
| Limites da LLM | O agente só explica números do backend; não decide, não executa sem autorização (RNF-03) |

## Modificações prováveis e onde fazer

| Pedido | Onde |
|---|---|
| Tempo (diag, backoff, watchdog, debounce) | `firmware/esp32/include/app_config.h` |
| Limiar de "desatualizado" | `STALE_AFTER_S` (backend, variável de ambiente) |
| Rótulo, cor ou ícone de um estado no painel | `frontend/src/lib/domain.ts` |
| Nome/sensores de uma zona no painel | `frontend/src/lib/zones.ts` e `backend/app/modules/notifications/email.py` |
| Regra de agrupamento de incidentes | `backend/app/modules/incidents/rules.py` |
| Tcorr, atraso, par de sensores (FPGA) | Etapa 2 |
