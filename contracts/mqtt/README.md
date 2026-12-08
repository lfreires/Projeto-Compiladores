# Contrato MQTT v1

**Status:** aprovado (D-008) · **Versão:** `v1` · **Schema formal:** [`schemas/mqtt-v1.schema.json`](schemas/mqtt-v1.schema.json) · **Exemplos:** [`examples/`](examples/)

Este documento é a fonte de verdade da comunicação ESP32 ↔ nuvem. Firmware, backend e
ferramentas de teste DEVEM respeitar o schema; qualquer mudança exige nova versão ou
alteração coordenada (regra R2 de `docs/engineering/ENGINEERING_GUIDELINES.md`).

## 1. Princípios

1. **A central (Basys 3) é a autoridade do estado.** A ESP32 apenas transporta o que a central
   reporta. No modo debug, os botões injetam relatórios prontos marcados `origin: "debug"` —
   a ESP32 nunca calcula estados de MEF.
2. **Entrega confirmada:** toda mensagem relevante usa QoS 1. QoS 1 pode duplicar mensagens;
   o consumidor deduplica pela identidade do evento.
3. **Comandos nunca são retidos** no broker (evita reexecução de comando antigo).
4. **Estado desejado ≠ estado confirmado:** só `state`/`cmd_result` vindos da central alteram
   o estado confirmado exibido.

## 2. Tópicos

Raiz: `perimeter/v1/{device_id}/` — `device_id` segue `^[a-z0-9][a-z0-9-]{2,31}$` (ex.: `central-01`).

| Sufixo | Direção | Conteúdo | QoS | Retain |
|---|---|---|---|---|
| `event` | ESP → nuvem | Acontecimento discreto (mudança de zona, de central, falha) | 1 | não |
| `state` | ESP → nuvem | Retrato completo da central e das 4 zonas | 1 | **sim** |
| `status` | ESP → nuvem | Online/offline (o offline é o LWT publicado pelo broker) | 1 | **sim** |
| `cmd` | nuvem → ESP | Pedido de armar/desarmar | 1 | **nunca** |
| `cmd_result` | ESP → nuvem | Recebimento do comando e resultado efetivo | 1 | não |
| `diag` | ESP → nuvem | Saúde do gateway (heap, RSSI, fila, reconexões) | 0 | não |

`state` é publicado a cada mudança e a cada (re)conexão. `diag` é publicado periodicamente
(padrão 30 s) e funciona como heartbeat de aplicação.

## 3. Identidade, ordem e deduplicação

| Campo | Regra |
|---|---|
| `boot_id` | `uint32` persistido na NVS e incrementado a cada boot da ESP32. |
| `seq` | `uint32` iniciado em 1 a cada boot, compartilhado por `event`, `state` e `cmd_result`. |
| Identidade do evento | `"{device_id}:{boot_id}:{seq}"` — chave única no backend (`event_uid`). |
| `ts` | Horário UTC ISO-8601 com milissegundos, obtido via SNTP; `null` enquanto o relógio não sincronizou. O backend sempre registra também o horário de recebimento. |
| `uptime_ms` | Tempo desde o boot; ordena mensagens mesmo sem relógio. |

## 4. Valores de domínio

Os nomes de estados seguem o material da disciplina (PDF, slides 12–14 e 20) para rastreabilidade.

**Estado da zona (`zone_state`)**

| Valor | Significado | Alarme? |
|---|---|---|
| `ISOLADA` | Zona desabilitada (EN = 0); cobertura reduzida | não |
| `MONITORA` | Central desarmada, diagnóstico ativo | não |
| `VIGIA` | Armada, sem evidência | não |
| `CONFIRMA` | Uma evidência; aguardando confirmação até Tcorr | **sim** |
| `AL_NORMAL` | Alarme confirmado pelos dois sensores | **sim** |
| `AL_DEG` | Alarme sem confirmação no prazo ou com falha (degradado) | **sim** |

**Estado da central (`central_state`)**: `DESARMADA`, `ARMADA`, `ATRASO` (contando o atraso de 0–120 s), `DISPARO` (som e contramedidas ativos).

`degraded` corresponde ao sinal `MODO_DEGRADADO` (há zona degradada ou isolada).

`origin`: `debug` (botões/console da ESP32) ou `fpga` (Basys 3).
`test`: `true` para eventos de ensaio — sempre `true` quando `origin = debug`. Eventos de teste
podem ser excluídos das estatísticas.

## 5. Mensagens

Todos os payloads são JSON UTF-8 com o campo `schema` identificando tipo e versão.

### 5.1 `event` — `perimeter.event/1`

| `type` | Campos adicionais obrigatórios |
|---|---|
| `zone_state_changed` | `zone` (1–4), `zone_state` |
| `central_state_changed` | — |
| `fault` | `fault_code`, `fault_active`; `zone` opcional. Gerado quando a flag `fault` de uma zona muda (FT-004); `fault_code` `zone_fault` |

Campos opcionais: `reason` (texto curto, ex.: `debug_button`), `sensors` (`{a, b}` booleanos ou `null`).

```json
{
  "schema": "perimeter.event/1",
  "device_id": "central-01",
  "boot_id": 12, "seq": 345,
  "ts": "2026-12-03T14:05:12.345Z", "uptime_ms": 734512,
  "origin": "debug", "test": true,
  "type": "zone_state_changed",
  "zone": 1, "zone_state": "AL_NORMAL",
  "central_state": "ARMADA", "degraded": false,
  "reason": "debug_button"
}
```

### 5.2 `state` — `perimeter.state/1`
Envelope + `central_state`, `degraded` e `zones` (exatamente 4 itens `{zone, state, al, deg, fault, sensors?}`).

### 5.3 `status` — `perimeter.status/1`
`{schema, device_id, online, boot_id}` + opcionais `fw_version`, `reset_reason`, `ts`.
O LWT registrado na conexão é `{"schema":"perimeter.status/1","device_id":"…","online":false,"boot_id":N}`.

### 5.4 `diag` — `perimeter.diag/1`
`free_heap`, `min_free_heap`, `wifi_rssi`, `outbox_depth`, `outbox_dropped`, `mqtt_reconnects`.

### 5.5 `cmd` — `perimeter.cmd/1` *(implementação: FT-002)*
`{schema, cmd_id (UUID), type: "ARM"|"DISARM", issued_at, expires_at, requested_by}`.
A ESP32 recusa comandos expirados e `cmd_id` já vistos.

### 5.6 `cmd_result` — `perimeter.cmd_result/1` *(implementação: FT-002)*
Dois estágios distintos, conforme exigido (recebimento ≠ execução):

| `stage` | `outcome` possíveis | Quem decide |
|---|---|---|
| `RECEIVED` | `FORWARDED`, `EXPIRED`, `DUPLICATE`, `INVALID` | ESP32 (transporte) |
| `COMPLETED` | `CONFIRMED`, `REFUSED`, `NO_RESPONSE` | Central (execução) |

Motivos (`reason`) padronizados — campo opcional já previsto no schema:

| `outcome` | `reason` | Quando |
|---|---|---|
| `INVALID` | `bad_payload` | Comando não segue o schema `perimeter.cmd/1` |
| `INVALID` | `clock_not_synced` | Gateway ainda sem relógio NTP para conferir a validade (D-016) |
| `EXPIRED` | `expired` | `expires_at` já passou ao chegar no gateway |
| `DUPLICATE` | `duplicate` | `cmd_id` já recebido neste boot; nada é executado de novo |
| `REFUSED` | definido pela central (debug: `debug_refused`) | Central recusou |
| `NO_RESPONSE` | `central_silent` | Central não respondeu em 3 s após o repasse |

## 6. Segurança

- TLS obrigatório (porta 8883); a ESP32 valida o certificado do broker pela CA.
- Um usuário MQTT por dispositivo (username = `device_id`), outro para o backend.
- ACL: dispositivo só publica em `perimeter/v1/{seu_id}/{event,state,status,cmd_result,diag}`
  e só assina `perimeter/v1/{seu_id}/cmd`. Backend assina tudo e publica apenas em `…/cmd`.
- Nenhuma credencial ou chave é versionada.

## 7. Versionamento

Mudança compatível (campo opcional novo): mantém `/1`. Mudança incompatível: novo `schema`
(`perimeter.event/2`) e, se necessário, nova raiz de tópicos (`perimeter/v2/`).
