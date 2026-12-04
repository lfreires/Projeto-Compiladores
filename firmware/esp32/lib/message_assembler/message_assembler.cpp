#include "message_assembler.h"

#include <string.h>

namespace {

char buffer[MESSAGE_ASSEMBLER_CAPACITY];
size_t received = 0;        // bytes já copiados da mensagem atual
size_t expected_total = 0;  // tamanho anunciado da mensagem atual (0 = nenhuma em curso)

AssembleResult reject() {
  message_assembler_reset();
  return AssembleResult::Rejected;
}

}  // namespace

void message_assembler_reset() {
  received = 0;
  expected_total = 0;
}

AssembleResult message_assembler_feed(const uint8_t* chunk, size_t length, size_t index,
                                      size_t total) {
  if (index == 0) {  // primeiro fragmento: começa uma mensagem nova, descartando a anterior
    message_assembler_reset();
    if (total == 0 || total > MESSAGE_ASSEMBLER_CAPACITY) return reject();
    expected_total = total;
  }
  // Fragmento que não continua exatamente de onde o anterior parou: mensagem corrompida.
  if (expected_total == 0 || total != expected_total || index != received ||
      length > expected_total - received) {
    return reject();
  }
  memcpy(buffer + received, chunk, length);
  received += length;
  return received == expected_total ? AssembleResult::Complete : AssembleResult::Incomplete;
}

const char* message_assembler_data() { return buffer; }

size_t message_assembler_length() { return received; }
