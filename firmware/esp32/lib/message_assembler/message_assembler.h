// Remontagem de mensagens MQTT entregues em fragmentos (FT-002).
//
// A biblioteca MQTT pode entregar um payload em pedaços (índice + tamanho total), conforme os
// dados chegam pela rede. Este módulo junta os pedaços num buffer de tamanho fixo e só entrega
// a mensagem completa. Fragmento fora de ordem ou mensagem maior que o buffer: descartada.
// Uso exclusivo da tarefa gateway. Módulo puro: testável no PC.
#pragma once

#include <stddef.h>
#include <stdint.h>

#ifndef MESSAGE_ASSEMBLER_CAPACITY
#define MESSAGE_ASSEMBLER_CAPACITY 512  // um `cmd` do contrato tem ~200 bytes
#endif

enum class AssembleResult : uint8_t { Incomplete, Complete, Rejected };

void message_assembler_reset();

// `index` é a posição do fragmento na mensagem e `total` o tamanho da mensagem inteira.
AssembleResult message_assembler_feed(const uint8_t* chunk, size_t length, size_t index,
                                      size_t total);

// Válidos depois de um Complete, até o próximo feed.
const char* message_assembler_data();
size_t message_assembler_length();
