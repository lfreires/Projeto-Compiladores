# Firmware do gateway ESP32

Gateway entre a central (Basys 3) e a nuvem: transporta retratos e eventos pelo contrato MQTT v1,
com fila de saída confirmada, reconexão progressiva e watchdog. Não implementa lógica de alarme.
Arquitetura: [`docs/architecture/FIRMWARE.md`](../../docs/architecture/FIRMWARE.md) ·
Pinagem: [`docs/hardware/ESP32_PINOUT.md`](../../docs/hardware/ESP32_PINOUT.md).

## Pré-requisitos

- VS Code + extensão **PlatformIO IDE** (ou PlatformIO Core).
- `include/secrets.h` gerado na raiz do repositório com `uv run tools/dev_setup.py`; depois preencha
  `WIFI_SSID` e `WIFI_PASSWORD`. O PC com o broker e a ESP32 precisam estar na mesma rede.

## Ambientes

| Ambiente | Conteúdo | Comando |
|---|---|---|
| `debug` (padrão) | Com Debug Source (4 botões + console); eventos marcados como teste | `pio run -e debug -t upload` |
| `release` | Sem Debug Source; origem real: a Basys 3 pela UART2 + GPIOs ([contrato](../../contracts/fpga/README.md), FT-009) | `pio run -e release` |

Sem a Basys 3, o build `release` pode ser exercitado com um adaptador USB-serial em **3,3 V**
(TXD → GPIO 16, RXD → GPIO 17, GND → GND) e o emulador `uv run tools/fpga_emulator.py --port COMx`.
| `native` | Testes unitários dos módulos puros no PC | `pio test -e native` (Linux) · `tools/test_firmware_native.ps1` (Windows) |

Monitor serial: `pio device monitor` (115200 baud). Análise estática: `pio check -e debug`.

Se a gravação falhar com *Wrong boot mode*, a placa não entra sozinha em modo de gravação:
segure **BOOT**, aperte e solte **EN**, solte **BOOT** e grave de novo. Cada tentativa do esptool
reinicia a placa, o que incrementa o `boot_id` — esperado.

## Botões e console (build `debug`)

Botões nos GPIO 32, 33, 25 e 26 (para GND) colocam as zonas 1–4 em `AL_NORMAL`.
No monitor serial, digite `help`:

| Comando | Efeito (retrato pronto, `origin=debug`, `test=true`) |
|---|---|
| `press <1-4>` | Zona → `AL_NORMAL` (igual ao botão) |
| `zone <1-4> <ESTADO>` | Zona → `ISOLADA`, `MONITORA`, `VIGIA`, `CONFIRMA`, `AL_NORMAL` ou `AL_DEG` |
| `central <ESTADO>` | Central → `DESARMADA`, `ARMADA`, `ATRASO` ou `DISPARO` |
| `arm` / `disarm` | Central armada com zonas `VIGIA` / desarmada com zonas `MONITORA` |
| `degraded on\|off` | Sinal `MODO_DEGRADADO` |
| `fault <1-4> on\|off` | Falha da zona (sinal `F_Z`): gera evento `fault` (`zone_fault`) ao ligar e ao desligar (FT-004) |
| `isolate <1-4> [off]` | Zona `ISOLADA` (ou de volta ao repouso da central) |
| `scenario simultaneous` | Zonas 1 e 2 em `AL_NORMAL` no mesmo retrato |
| `scenario degraded <1-4>` | Zona em `AL_DEG` (alarme degradado) |
| `recover` | Sem falhas nem isolamentos; zonas em repouso (`VIGIA` armada, `MONITORA` desarmada) |
| `reply accept\|refuse\|silent` | Como a central simulada responde a comandos do painel/API (padrão: accept) |
| `hang` | Trava a tarefa gateway; o watchdog reinicia a placa em 15 s (motivo `TASK_WDT`) |
| `status` | Retrato atual, conexão, `boot_id`, `seq`, fila e reconexões |

## LED de status (GPIO 2)

Aceso: conectado ao broker. Piscando: sem conexão (eventos ficam na fila e são enviados depois).
