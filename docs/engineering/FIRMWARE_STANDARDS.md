# Padrões do firmware (ESP32, Arduino + PlatformIO)

O firmware é C++ (Arduino), escrito em **estilo C disciplinado**: funções livres, structs e enums,
sem hierarquias de classes nem padrões de orientação a objetos artificiais (D-004).

## Organização

- Um módulo por pasta em `lib/<modulo>/`: `<modulo>.h` (interface pública documentada) e `<modulo>.cpp`.
- Prefixo do módulo em todo símbolo público: `event_outbox_push()`, `net_is_connected()`, `report_diff_compute()`.
- Estado interno do módulo é `static` no `.cpp` (encapsulamento); nada de variáveis globais públicas.
- `src/main.cpp` só compõe: inicializa módulos na ordem, cria tarefas, encerra o `loopTask`.
- Módulos puros (`domain`, `report_diff`, `codec`, `event_outbox`) não incluem `Arduino.h` nem FreeRTOS,
  para compilar no ambiente `native` e serem testados no PC.

## Tipos e constantes

- Larguras fixas (`uint8_t`, `uint32_t`, `int32_t`), `bool` para flags, `size_t` para tamanhos.
- `enum class` para estados de domínio (`ZoneState`, `CentralState`) com conversão para texto em um único lugar (`domain`).
- Máscaras de bits com nomes (`constexpr uint8_t ZONE_FLAG_AL = 1u << 0;`), nunca literais soltos.
- Toda constante de tempo, pino ou tamanho em `include/app_config.h`, com unidade no nome (`DIAG_PERIOD_MS`, `WDT_TIMEOUT_S`).

## Memória e concorrência

- Sem `malloc`/`new` após o boot; buffers estáticos com capacidade definida.
- Sem `String` do Arduino em caminhos repetitivos (fragmenta o heap); usar buffers `char[]` com `snprintf`.
- Comunicação entre tarefas **somente** por filas FreeRTOS; uma tarefa é dona de cada recurso
  (o `gateway` é o único que toca MQTT e outbox).
- Nada de `delay()` longo em tarefas com watchdog; usar `vTaskDelay` dentro do período do laço.

## Erros

- Funções que podem falhar retornam `bool` (sucesso) ou um `enum class ...Result`; o chamador sempre trata.
- Falha registrada com `ESP_LOGW/E(TAG, "evento chave=valor")` e, quando relevante, contabilizada no `diag`.
- Nunca reiniciar a placa por conta própria para "resolver" erro: isso é papel do watchdog.

## Estilo

- `clang-format` (arquivo `.clang-format` do firmware, base Google, 100 colunas).
- Funções curtas (≈ 40 linhas no máximo); laços de tarefa legíveis de cima a baixo.
- Comentário de cabeçalho em cada `.h`: responsabilidade do módulo e regras de uso.

## Verificação

| Check | Comando |
|---|---|
| Compila (debug e release) | `pio run -e debug -e release` |
| Testes no PC | `pio test -e native` (Windows: `tools/test_firmware_native.ps1`) |
| Análise estática | `pio check -e debug` (cppcheck) |
