# Firmware ESP32 — arquitetura

**Plataforma:** ESP32 WROOM-32 (D-002) · Arduino-ESP32 via PlatformIO (D-004) · espMqttClient (QoS 1, TLS, LWT) · ArduinoJson 7.
**Padrões de código:** [FIRMWARE_STANDARDS.md](../engineering/FIRMWARE_STANDARDS.md) · **Pinagem:** [ESP32_PINOUT.md](../hardware/ESP32_PINOUT.md).

## 1. Papel

Gateway IoT. Recebe *retratos* da central, transforma em mensagens do
[contrato MQTT v1](../../contracts/mqtt/README.md), entrega com confirmação e repassa comandos.
**Não** implementa MEF, correlação de sensores, temporizações de alarme ou regras de detecção (regra R1 de `docs/engineering/ENGINEERING_GUIDELINES.md`).

## 2. Estrutura

```text
firmware/esp32/
├── platformio.ini        ambientes: debug (com Debug Source), release (sem), native (testes no PC)
├── include/
│   ├── app_config.h      TODAS as constantes: pinos, tempos, tamanhos, tópicos
│   └── secrets.h         gerado por tools/dev_setup.py (fora do Git)
├── src/main.cpp          composição: inicia módulos e tarefas; nada de lógica
├── lib/                  um módulo por pasta (lib/<nome>/<nome>.h/.cpp)
│   ├── domain/           tipos do domínio: ZoneState, CentralState, CentralReport + conversão p/ texto
│   ├── report_diff/      compara dois retratos → lista de mudanças (puro)
│   ├── codec/            JSON do contrato (puro)
│   ├── event_outbox/     fila de saída com reenvio até PUBACK (puro)
│   ├── event_source/     interface comum das origens (retratos e, no sentido contrário, comandos)
│   ├── command_guard/    validação de comandos: repetido, relógio, validade (puro)
│   ├── message_assembler/ remonta payloads MQTT entregues em fragmentos (puro)
│   ├── debug_source/     botões + console serial (só no build debug)
│   ├── fpga_link/        protocolo UART com a Basys 3: quadros, CRC, etiquetas (puro, testado no PC)
│   ├── fpga_source/      origem real: UART2 + HEARTBEAT + MODO_DEGRADADO (só no build release)
│   ├── device_info/      boot_id (NVS), motivo do reset, versão, relógio SNTP
│   ├── net/              Wi-Fi + sessão MQTT (espMqttClientSecure)
│   ├── watchdog/         Task Watchdog (API esp_task_wdt)
│   └── gateway/          tarefa principal: orquestra tudo acima
└── test/                 testes Unity (ambiente native): domain, report_diff, codec, event_outbox
```

Módulos marcados como **puros** não usam Arduino nem FreeRTOS: compilam e são testados no PC
(`pio test -e native`; no Windows, `tools/test_firmware_native.ps1` roda em contêiner Linux).
Isso concentra a lógica testável longe do hardware.

## 3. Separação da origem dos eventos

```mermaid
flowchart LR
  DBG[debug_source<br/>botões + console] -->|CentralReport| Q[[report_queue<br/>FreeRTOS]]
  FPGA[fpga_source<br/>FT-009: UART/GPIO] -->|CentralReport| Q
  Q --> GW[gateway]
  GW --> DIFF[report_diff] --> CODEC[codec] --> OB[outbox] --> NET[net / MQTT]
```

- Contrato interno único: `CentralReport` (retrato completo: central, `degraded`, 4 zonas com
  estado, `al`, `deg`, `fault`, sensores opcionais) + `origin` + `reason`.
- Uma origem chama `event_source_publish(const SourceReport*)`; o gateway não sabe quem enviou.
- A FT-009 adiciona `fpga_source` sem tocar `gateway`, `codec`, `outbox`, `net`, backend ou painel.
- O build `release` não compila `debug_source` (RF-15): o símbolo `DEBUG_SOURCE` só existe no ambiente `debug`.

## 4. Tarefas e concorrência

| Tarefa | Prioridade | Função | Watchdog |
|---|---|---|---|
| `gateway` | 3 | Consome `report_queue`, gera eventos, serviço Wi-Fi/MQTT, esvazia outbox, `diag` periódico | Sim |
| `debug_source` | 2 | Varre botões (10 ms, debounce 30 ms) e lê o console serial | Sim |
| `fpga_source` | 2 | Lê a UART2 (a cada 5 ms), repassa comandos com retransmissão, alterna o `HEARTBEAT` | Sim |
| `loopTask` (Arduino) | — | Encerrada após o `setup()` | — |

**Regra de concorrência:** apenas a tarefa `gateway` toca MQTT, outbox e retrato atual. As
demais só se comunicam pela `report_queue`. Sem mutex, sem dados compartilhados.

## 5. Fila de saída (outbox)

- Capacidade fixa (`OUTBOX_CAPACITY`, padrão 32 × 512 bytes), sem `malloc` após o boot.
- Mensagem `event`/`cmd_result` entra como *pendente*; ao publicar vira *em voo* com o
  `packetId`; só sai da fila no PUBACK. Ao desconectar, *em voo* volta a *pendente* (reenvio).
- Cheia: descarta a mais antiga e incrementa `outbox_dropped` (aparece no `diag`).
- A fila fica em RAM: um reinício (watchdog, queda de energia) perde o que estava pendente.
  Após o boot, o retrato atual é republicado (`state`), então o estado conhecido se recupera;
  o histórico daquele intervalo, não. Persistir a fila em flash fica como melhoria futura.
- `state` não usa a fila: publica-se o retrato mais recente (retido) na reconexão e a cada mudança.
- `diag` (QoS 0) só é enviado conectado.
- Reenvios são seguros: o backend deduplica por `device_id:boot_id:seq`.
- O cliente MQTT (espMqttClient) também guardaria cópias próprias das publicações QoS 1; elas
  são descartadas na desconexão (`clearQueue`) e o cliente não publica sem sessão
  (`EMC_ALLOW_NOT_CONNECTED_PUBLISH=0`), para que a outbox seja a única responsável pelo reenvio.

## 6. Identidade, tempo e reinício

- `boot_id`: contador na NVS incrementado a cada boot; `seq` reinicia em 1.
- Relógio por SNTP; `ts = null` até sincronizar; `uptime_ms` sempre presente.
- Motivo do reset (`esp_reset_reason`) publicado no `status` online e registrado em log.
- Após reinício: publica `status` online, relê o retrato da origem (FT-009: pede estado ao
  FPGA) e só então publica `state`. Comandos recebidos antes disso são recusados (FT-002).

## 7. Conectividade

- Wi-Fi e MQTT com espera progressiva: 1 s, 2 s, 4 s… até 30 s (cada tentativa de Wi-Fi tem ainda
  10 s para associar antes de contar como falha).
- A conexão TLS é síncrona e bloqueia a tarefa `gateway`; por isso os prazos são limitados a
  `TCP_CONNECT_TIMEOUT_S` (3 s) e `TLS_HANDSHAKE_TIMEOUT_S` (6 s). Os padrões da biblioteca
  (30 s + 120 s) faziam o watchdog reiniciar a placa sempre que o broker estava fora do ar
  (encontrado no teste de bancada da FT-001).
- MQTT: TLS validando a CA (`MQTT_CA_CERT`), usuário = `device_id`, keepalive 15 s,
  LWT `status{online:false}` retido, `clientId` = `device_id`.
- Assinatura: `perimeter/v1/{device_id}/cmd` (FT-002).

## 7.1 Comandos (FT-002)

1. `net` assina `perimeter/v1/{device_id}/cmd` a cada sessão; `message_assembler` junta os
   fragmentos que a biblioteca MQTT entregar (buffer fixo de 512 bytes) e só a mensagem completa
   segue para a tarefa `gateway`.
2. `codec_decode_command` exige todos os campos do contrato (inclusive `issued_at` e
   `requested_by`), recusa datas impossíveis e normaliza o `cmd_id` para minúsculas;
   `command_guard_check` decide o estágio RECEIVED:
   repetido → `DUPLICATE`; sem relógio → `INVALID` (`clock_not_synced`, D-016); vencido →
   `EXPIRED`; caso contrário → `FORWARDED`. O resultado vai pela outbox (`cmd_result`).
3. Comando `FORWARDED` segue para a origem pela `event_source`; a resposta da central volta pelo
   mesmo módulo e é publicada como estágio COMPLETED. Sem resposta em 3 s
   (`CENTRAL_RESPONSE_TIMEOUT_MS`) → `NO_RESPONSE` (`central_silent`).
4. Debug Source: `reply accept|refuse|silent` (D-017). Aceitar aplica o mesmo retrato pronto de
   `arm`/`disarm` e publica o retrato antes do resultado.

Após um reinício, o histórico de `cmd_id` começa vazio; comandos antigos não voltam porque o broker
não guarda comandos (sessão limpa, `cmd` nunca retido) e qualquer reenvio tardio já está vencido.

## 8. Watchdog (RF-13)

- Task Watchdog com timeout `WDT_TIMEOUT_S` (15 s) e *panic* → reinício. O valor é dimensionado
  pelo maior bloqueio legítimo (conexão TCP + TLS = 9 s) mais folga; um `static_assert` em
  `app_config.h` impede compilar se essa relação for quebrada.
- Cada tarefa inscrita alimenta o watchdog **só ao fim de uma iteração completa** (progresso verificado), nunca num laço de espera.
- Comando de console `hang` (somente debug) trava a tarefa `gateway` de propósito para demonstrar o reset (rubrica: watchdog).

## 9. Debug Source (FT-001)

Mapeamento de botões e comandos de console: [FT-001](../../specs/features/FT-001-fluxo-vertical.md#debug-source-firmware).
Princípio: cada gatilho injeta um retrato **pronto** (fixture). Nada é calculado a partir de regras do FPGA.

## 10. Logging

`ESP_LOGx(TAG, ...)` com `TAG` por módulo; formato `evento chave=valor` (ex.: `outbox push seq=12 depth=3`).
Nível pelo `CORE_DEBUG_LEVEL` em `platformio.ini`. Console serial a 115200 baud.

## 11. Pontos de modificação na arguição

| Pedido provável | Onde alterar |
|---|---|
| Tempo de diag, backoff, watchdog, debounce | `include/app_config.h` |
| Pino de um botão | `include/app_config.h` |
| Novo comando de console | `lib/debug_source/` |
| Novo campo no evento | contrato MQTT (coordenado) → `lib/codec/` |
