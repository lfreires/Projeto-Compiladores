#include "command_guard.h"

#include <ctype.h>
#include <string.h>

namespace {

char seen[COMMAND_GUARD_HISTORY][CMD_ID_LEN + 1];
uint8_t next_slot = 0;

// Compara e memoriza sempre a forma em minúsculas: "6F1C…" e "6f1c…" são o mesmo comando.
void canonical(const char* cmd_id, char out[CMD_ID_LEN + 1]) {
  size_t i = 0;
  for (; i < CMD_ID_LEN && cmd_id[i] != '\0'; ++i) {
    out[i] = static_cast<char>(tolower(static_cast<unsigned char>(cmd_id[i])));
  }
  out[i] = '\0';
}

bool already_seen(const char* cmd_id) {
  for (const auto& id : seen) {
    if (strcmp(id, cmd_id) == 0) return true;
  }
  return false;
}

void remember(const char* cmd_id) {
  strncpy(seen[next_slot], cmd_id, CMD_ID_LEN);
  seen[next_slot][CMD_ID_LEN] = '\0';
  next_slot = static_cast<uint8_t>((next_slot + 1) % COMMAND_GUARD_HISTORY);
}

}  // namespace

void command_guard_init() {
  memset(seen, 0, sizeof(seen));
  next_slot = 0;
}

GuardVerdict command_guard_check(const DecodedCommand& command, bool clock_synced, int64_t now_ms) {
  char cmd_id[CMD_ID_LEN + 1];
  canonical(command.cmd_id, cmd_id);
  if (already_seen(cmd_id)) return {CommandOutcome::Duplicate, "duplicate"};
  // Sem relógio não há como saber a idade do comando: recusar sem memorizar.
  if (!clock_synced) return {CommandOutcome::Invalid, "clock_not_synced"};
  remember(cmd_id);
  if (command.expires_at_ms <= now_ms) return {CommandOutcome::Expired, "expired"};
  return {CommandOutcome::Forwarded, nullptr};
}
