#include "fpga_link.h"

#include <string.h>

namespace {

constexpr uint8_t STEP_SYNC = 0;
constexpr uint8_t STEP_TYPE = 1;
constexpr uint8_t STEP_LENGTH = 2;
constexpr uint8_t STEP_PAYLOAD = 3;
constexpr uint8_t STEP_CRC = 4;

constexpr uint8_t CMD_PAYLOAD_BYTES = 2;
constexpr uint8_t ACK_PAYLOAD_BYTES = 1;
constexpr uint8_t RESULT_PAYLOAD_BYTES = 4;
// Sem CMD_RESULT depois da confirmação, a etiqueta volta a ficar livre (o gateway já terá
// respondido NO_RESPONSE pelo próprio prazo de 3 s).
constexpr uint32_t RESULT_TIMEOUT_MS = 5000;

// Códigos do protocolo (contracts/fpga/README.md §3); a ordem é a dos enums do domínio.
constexpr uint8_t CENTRAL_CODES = 4;
constexpr uint8_t ZONE_CODES = 6;
constexpr uint8_t OUTCOME_CONFIRMED = 1;
constexpr uint8_t OUTCOME_REFUSED = 2;
const char* const REASONS[] = {"", "already_in_state", "not_allowed", "busy"};
constexpr uint8_t REASON_CODES = sizeof(REASONS) / sizeof(REASONS[0]);

bool bit(uint8_t value, uint8_t index) { return (value >> index) & 1U; }

SensorReading sensor(uint8_t packed, uint8_t zone_index) {
  if (!bit(packed, zone_index)) return SensorReading::Unknown;  // nibble baixo: leitura válida
  return bit(packed, zone_index + 4) ? SensorReading::Active : SensorReading::Inactive;
}

}  // namespace

// --- Recepção ---------------------------------------------------------------------------------

void fpga_parser_reset(FpgaParser* parser) { memset(parser, 0, sizeof(*parser)); }

bool fpga_parser_push(FpgaParser* parser, uint8_t byte) {
  FpgaFrame& frame = parser->frame;
  switch (parser->step) {
    case STEP_SYNC:
      if (byte == FPGA_SYNC) parser->step = STEP_TYPE;
      return false;
    case STEP_TYPE:
      frame.type = byte;
      parser->step = STEP_LENGTH;
      return false;
    case STEP_LENGTH:
      if (byte > FPGA_MAX_PAYLOAD) {
        ++parser->length_errors;
        parser->step = STEP_SYNC;
        return false;
      }
      frame.length = byte;
      parser->received = 0;
      parser->step = byte == 0 ? STEP_CRC : STEP_PAYLOAD;
      return false;
    case STEP_PAYLOAD:
      frame.payload[parser->received++] = byte;
      if (parser->received == frame.length) parser->step = STEP_CRC;
      return false;
    default: {
      parser->step = STEP_SYNC;
      uint8_t body[2 + FPGA_MAX_PAYLOAD];
      body[0] = frame.type;
      body[1] = frame.length;
      memcpy(body + 2, frame.payload, frame.length);
      if (fpga_crc8(body, 2U + frame.length) != byte) {
        ++parser->crc_errors;
        return false;
      }
      return true;
    }
  }
}

// --- Montagem ---------------------------------------------------------------------------------

uint8_t fpga_crc8(const uint8_t* data, size_t length) {
  uint8_t crc = 0;
  for (size_t i = 0; i < length; ++i) {
    crc ^= data[i];
    for (uint8_t b = 0; b < 8; ++b) {
      crc = (crc & 0x80U) ? static_cast<uint8_t>((crc << 1) ^ 0x07U) : static_cast<uint8_t>(crc << 1);
    }
  }
  return crc;
}

size_t fpga_encode_frame(FpgaFrameType type, const uint8_t* payload, uint8_t length, uint8_t* out,
                         size_t capacity) {
  const size_t total = 4U + length;
  if (length > FPGA_MAX_PAYLOAD || capacity < total) return 0;
  out[0] = FPGA_SYNC;
  out[1] = static_cast<uint8_t>(type);
  out[2] = length;
  if (length > 0) memcpy(out + 3, payload, length);
  out[3 + length] = fpga_crc8(out + 1, 2U + length);
  return total;
}

size_t fpga_encode_command(uint8_t tag, CommandType type, uint8_t* out, size_t capacity) {
  const uint8_t code = type == CommandType::Arm ? 0 : 1;  // 0 = ARM, 1 = DISARM
  const uint8_t payload[CMD_PAYLOAD_BYTES] = {tag, code};
  return fpga_encode_frame(FpgaFrameType::Command, payload, CMD_PAYLOAD_BYTES, out, capacity);
}

size_t fpga_encode_state_request(uint8_t* out, size_t capacity) {
  return fpga_encode_frame(FpgaFrameType::StateRequest, nullptr, 0, out, capacity);
}

// --- Leitura ----------------------------------------------------------------------------------

bool fpga_decode_state(const FpgaFrame& frame, FpgaState* out) {
  if (frame.type != static_cast<uint8_t>(FpgaFrameType::State) ||
      frame.length != FPGA_STATE_PAYLOAD_BYTES) {
    return false;
  }
  const uint8_t* p = frame.payload;
  if (p[0] != FPGA_PROTOCOL_VERSION) return false;
  const uint8_t central = p[1] & 0x03U;
  const uint8_t zone_codes[ZONE_COUNT] = {
      static_cast<uint8_t>(p[2] & 0x0FU), static_cast<uint8_t>(p[2] >> 4),
      static_cast<uint8_t>(p[3] & 0x0FU), static_cast<uint8_t>(p[3] >> 4)};
  for (uint8_t code : zone_codes) {
    if (code >= ZONE_CODES) return false;
  }
  static_assert(CENTRAL_CODES == 4, "2 bits cobrem os 4 estados da central");

  FpgaState state{};
  state.report.central = static_cast<CentralState>(central);
  state.report.degraded = bit(p[1], 2);
  state.test = bit(p[1], 3);
  for (uint8_t i = 0; i < ZONE_COUNT; ++i) {
    ZoneReport& zone = state.report.zones[i];
    zone.state = static_cast<ZoneState>(zone_codes[i]);
    zone.al = bit(p[4], i);
    zone.deg = bit(p[4], i + 4);
    zone.fault = bit(p[5], i);
    zone.sensor_a = sensor(p[6], i);
    zone.sensor_b = sensor(p[7], i);
  }
  state.seq = p[8];
  *out = state;
  return true;
}

bool fpga_decode_ack(const FpgaFrame& frame, uint8_t* tag) {
  if (frame.type != static_cast<uint8_t>(FpgaFrameType::CmdAck) ||
      frame.length != ACK_PAYLOAD_BYTES || frame.payload[0] == 0) {
    return false;
  }
  *tag = frame.payload[0];
  return true;
}

bool fpga_decode_result(const FpgaFrame& frame, FpgaResult* out) {
  if (frame.type != static_cast<uint8_t>(FpgaFrameType::CmdResult) ||
      frame.length != RESULT_PAYLOAD_BYTES) {
    return false;
  }
  const uint8_t* p = frame.payload;
  if (p[0] == 0 || (p[1] != OUTCOME_CONFIRMED && p[1] != OUTCOME_REFUSED) ||
      p[2] >= REASON_CODES || p[3] >= CENTRAL_CODES) {
    return false;
  }
  out->tag = p[0];
  out->outcome = p[1] == OUTCOME_CONFIRMED ? CommandOutcome::Confirmed : CommandOutcome::Refused;
  out->reason = REASONS[p[2]];
  out->central = static_cast<CentralState>(p[3]);
  return true;
}

// --- Comandos pendentes -------------------------------------------------------------------------

void fpga_commands_init(FpgaCommandTable* table) { memset(table, 0, sizeof(*table)); }

const FpgaPending* fpga_commands_start(FpgaCommandTable* table, const CommandRequest& request) {
  for (FpgaPending& slot : table->slots) {
    if (slot.used) continue;
    table->last_tag = table->last_tag == 255 ? 1 : static_cast<uint8_t>(table->last_tag + 1);
    slot = FpgaPending{};
    slot.used = true;
    slot.tag = table->last_tag;
    slot.type = request.type;
    strncpy(slot.cmd_id, request.cmd_id, CMD_ID_LEN);
    slot.cmd_id[CMD_ID_LEN] = '\0';
    return &slot;
  }
  return nullptr;
}

const FpgaPending* fpga_commands_due(FpgaCommandTable* table, uint32_t now_ms) {
  for (FpgaPending& slot : table->slots) {
    if (!slot.used) continue;
    const uint32_t waited = now_ms - slot.sent_ms;
    if (slot.acked) {
      if (waited >= RESULT_TIMEOUT_MS) slot.used = false;
      continue;
    }
    if (slot.tries > 0 && waited < FPGA_ACK_TIMEOUT_MS) continue;
    if (slot.tries >= FPGA_COMMAND_TRIES) {
      slot.used = false;  // FPGA não confirmou: abandona
      continue;
    }
    ++slot.tries;
    slot.sent_ms = now_ms;
    return &slot;
  }
  return nullptr;
}

void fpga_commands_ack(FpgaCommandTable* table, uint8_t tag) {
  for (FpgaPending& slot : table->slots) {
    if (slot.used && slot.tag == tag) slot.acked = true;
  }
}

bool fpga_commands_finish(FpgaCommandTable* table, uint8_t tag, char cmd_id[CMD_ID_LEN + 1]) {
  for (FpgaPending& slot : table->slots) {
    if (!slot.used || slot.tag != tag) continue;
    memcpy(cmd_id, slot.cmd_id, CMD_ID_LEN + 1);
    slot.used = false;
    return true;
  }
  return false;
}
