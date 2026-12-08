// Protocolo FPGA ↔ ESP32 contra os vetores de contracts/fpga/test-vectors.json, gerados por uma
// implementação independente (tools/fpga_protocol.py). Os mesmos vetores servirão ao VHDL.
#include <ArduinoJson.h>
#include <stdio.h>
#include <string.h>
#include <unity.h>

#include <string>
#include <vector>

#include "fpga_link.h"

void setUp() {}
void tearDown() {}

static JsonDocument vectors;

static bool load_vectors() {
  // Executado a partir de firmware/esp32 (pio test); o arquivo é o do contrato.
  FILE* file = fopen("../../contracts/fpga/test-vectors.json", "rb");
  if (file == nullptr) return false;
  std::string text;
  char buffer[512];
  size_t read = 0;
  while ((read = fread(buffer, 1, sizeof(buffer), file)) > 0) text.append(buffer, read);
  fclose(file);
  return deserializeJson(vectors, text) == DeserializationError::Ok;
}

static std::vector<uint8_t> bytes(const char* hex) {
  std::vector<uint8_t> out;
  unsigned value = 0;
  int consumed = 0;
  while (sscanf(hex, " %2x%n", &value, &consumed) == 1) {
    out.push_back(static_cast<uint8_t>(value));
    hex += consumed;
  }
  return out;
}

// Passa os bytes pelo receptor e devolve os quadros completos, cada um remontado em bytes.
static std::vector<std::vector<uint8_t>> receive(const std::vector<uint8_t>& stream,
                                                 FpgaParser* parser) {
  std::vector<std::vector<uint8_t>> frames;
  for (uint8_t byte : stream) {
    if (!fpga_parser_push(parser, byte)) continue;
    std::vector<uint8_t> raw(FPGA_MAX_FRAME_BYTES);
    raw.resize(fpga_encode_frame(static_cast<FpgaFrameType>(parser->frame.type),
                                 parser->frame.payload, parser->frame.length, raw.data(),
                                 raw.size()));
    frames.push_back(raw);
  }
  return frames;
}

static FpgaFrame single_frame(const char* hex) {
  FpgaParser parser;
  fpga_parser_reset(&parser);
  const std::vector<uint8_t> stream = bytes(hex);
  for (size_t i = 0; i < stream.size(); ++i) {
    const bool done = fpga_parser_push(&parser, stream[i]);
    TEST_ASSERT_EQUAL_MESSAGE(i + 1 == stream.size(), done, hex);
  }
  return parser.frame;
}

static SensorReading expected_sensor(JsonVariantConst sensors, const char* key) {
  if (sensors.isNull() || sensors[key].isNull()) return SensorReading::Unknown;
  return sensors[key].as<bool>() ? SensorReading::Active : SensorReading::Inactive;
}

static void test_vectors_file_is_available() {
  TEST_ASSERT_TRUE_MESSAGE(load_vectors(), "contracts/fpga/test-vectors.json");
}

static void test_crc_matches_reference() {
  for (JsonObjectConst item : vectors["crc"].as<JsonArrayConst>()) {
    const std::vector<uint8_t> data = bytes(item["hex"]);
    TEST_ASSERT_EQUAL_HEX8(bytes(item["crc8"])[0], fpga_crc8(data.data(), data.size()));
  }
}

static void test_state_frames_decode_to_the_reference_report() {
  for (JsonObjectConst item : vectors["fpga_to_esp"].as<JsonArrayConst>()) {
    if (strcmp(item["type"], "STATE") != 0) continue;
    FpgaState state;
    TEST_ASSERT_TRUE_MESSAGE(fpga_decode_state(single_frame(item["hex"]), &state), item["name"]);
    JsonObjectConst expected = item["report"];
    TEST_ASSERT_EQUAL_STRING(expected["central_state"], central_state_name(state.report.central));
    TEST_ASSERT_EQUAL(expected["degraded"].as<bool>(), state.report.degraded);
    TEST_ASSERT_EQUAL(expected["test"].as<bool>(), state.test);
    TEST_ASSERT_EQUAL(item["seq"].as<int>(), state.seq);
    for (uint8_t i = 0; i < ZONE_COUNT; ++i) {
      JsonObjectConst zone = expected["zones"][i];
      const ZoneReport& got = state.report.zones[i];
      TEST_ASSERT_EQUAL_STRING(zone["state"], zone_state_name(got.state));
      TEST_ASSERT_EQUAL(zone["al"].as<bool>(), got.al);
      TEST_ASSERT_EQUAL(zone["deg"].as<bool>(), got.deg);
      TEST_ASSERT_EQUAL(zone["fault"].as<bool>(), got.fault);
      TEST_ASSERT_EQUAL(static_cast<int>(expected_sensor(zone["sensors"], "a")),
                        static_cast<int>(got.sensor_a));
      TEST_ASSERT_EQUAL(static_cast<int>(expected_sensor(zone["sensors"], "b")),
                        static_cast<int>(got.sensor_b));
    }
  }
}

static void test_ack_and_results_decode() {
  for (JsonObjectConst item : vectors["fpga_to_esp"].as<JsonArrayConst>()) {
    const FpgaFrame frame = single_frame(item["hex"]);
    if (strcmp(item["type"], "CMD_ACK") == 0) {
      uint8_t tag = 0;
      TEST_ASSERT_TRUE(fpga_decode_ack(frame, &tag));
      TEST_ASSERT_EQUAL(item["tag"].as<int>(), tag);
    } else if (strcmp(item["type"], "CMD_RESULT") == 0) {
      FpgaResult result;
      TEST_ASSERT_TRUE(fpga_decode_result(frame, &result));
      TEST_ASSERT_EQUAL(item["tag"].as<int>(), result.tag);
      TEST_ASSERT_EQUAL_STRING(item["outcome"], command_outcome_name(result.outcome));
      const char* reason = item["reason"].isNull() ? "" : item["reason"].as<const char*>();
      TEST_ASSERT_EQUAL_STRING(reason, result.reason);
      TEST_ASSERT_EQUAL_STRING(item["central_state"], central_state_name(result.central));
    }
  }
}

static void test_esp_frames_match_reference_bytes() {
  for (JsonObjectConst item : vectors["esp_to_fpga"].as<JsonArrayConst>()) {
    uint8_t out[FPGA_MAX_FRAME_BYTES];
    size_t length = 0;
    if (item["command"].isNull()) {
      length = fpga_encode_state_request(out, sizeof(out));
    } else {
      CommandType type;
      TEST_ASSERT_TRUE(command_type_parse(item["command"], &type));
      length = fpga_encode_command(item["tag"].as<uint8_t>(), type, out, sizeof(out));
    }
    const std::vector<uint8_t> expected = bytes(item["hex"]);
    TEST_ASSERT_EQUAL_MESSAGE(expected.size(), length, item["name"]);
    TEST_ASSERT_EQUAL_HEX8_ARRAY(expected.data(), out, length);
  }
}

static void test_streams_find_exactly_the_valid_frames() {
  for (JsonObjectConst item : vectors["streams"].as<JsonArrayConst>()) {
    FpgaParser parser;
    fpga_parser_reset(&parser);
    const auto frames = receive(bytes(item["hex"]), &parser);
    JsonArrayConst expected = item["frames"];
    TEST_ASSERT_EQUAL_MESSAGE(expected.size(), frames.size(), item["name"]);
    for (size_t i = 0; i < frames.size(); ++i) {
      const std::vector<uint8_t> want = bytes(expected[i]);
      TEST_ASSERT_EQUAL(want.size(), frames[i].size());
      TEST_ASSERT_EQUAL_HEX8_ARRAY(want.data(), frames[i].data(), want.size());
    }
    TEST_ASSERT_EQUAL_MESSAGE(item["crc_errors"].as<int>(), parser.crc_errors, item["name"]);
  }
}

static void test_invalid_payloads_are_rejected() {
  for (JsonObjectConst item : vectors["invalid_payloads"].as<JsonArrayConst>()) {
    const FpgaFrame frame = single_frame(item["hex"]);
    FpgaState state;
    FpgaResult result;
    TEST_ASSERT_FALSE_MESSAGE(fpga_decode_state(frame, &state), item["name"]);
    TEST_ASSERT_FALSE_MESSAGE(fpga_decode_result(frame, &result), item["name"]);
  }
}

// --- Etiquetas e retransmissão ------------------------------------------------------------------

static CommandRequest request(const char* cmd_id, CommandType type) {
  CommandRequest r{};
  strncpy(r.cmd_id, cmd_id, CMD_ID_LEN);
  r.type = type;
  return r;
}

static void test_unacknowledged_command_is_resent_then_dropped() {
  FpgaCommandTable table;
  fpga_commands_init(&table);
  const FpgaPending* started = fpga_commands_start(&table, request("a", CommandType::Disarm));
  TEST_ASSERT_NOT_NULL(started);
  const uint8_t tag = started->tag;
  TEST_ASSERT_EQUAL(1, tag);
  uint32_t now = 1000;
  for (uint8_t attempt = 1; attempt <= FPGA_COMMAND_TRIES; ++attempt) {
    const FpgaPending* due = fpga_commands_due(&table, now);
    TEST_ASSERT_NOT_NULL(due);
    TEST_ASSERT_EQUAL(tag, due->tag);  // retransmissão usa a mesma etiqueta (deduplicação)
    TEST_ASSERT_EQUAL(attempt, due->tries);
    TEST_ASSERT_NULL(fpga_commands_due(&table, now + FPGA_ACK_TIMEOUT_MS - 1));
    now += FPGA_ACK_TIMEOUT_MS;
  }
  TEST_ASSERT_NULL(fpga_commands_due(&table, now));  // abandonado após 3 envios
  char cmd_id[CMD_ID_LEN + 1];
  TEST_ASSERT_FALSE(fpga_commands_finish(&table, tag, cmd_id));
}

static void test_acknowledged_command_waits_for_its_result() {
  FpgaCommandTable table;
  fpga_commands_init(&table);
  const uint8_t tag = fpga_commands_start(&table, request("cmd-1", CommandType::Arm))->tag;
  TEST_ASSERT_NOT_NULL(fpga_commands_due(&table, 0));
  fpga_commands_ack(&table, tag);
  TEST_ASSERT_NULL(fpga_commands_due(&table, 1000));  // confirmado: não reenvia
  char cmd_id[CMD_ID_LEN + 1];
  TEST_ASSERT_TRUE(fpga_commands_finish(&table, tag, cmd_id));
  TEST_ASSERT_EQUAL_STRING("cmd-1", cmd_id);
  TEST_ASSERT_FALSE(fpga_commands_finish(&table, tag, cmd_id));  // resultado repetido
}

static void test_table_is_bounded_and_tags_skip_zero() {
  FpgaCommandTable table;
  fpga_commands_init(&table);
  table.last_tag = 254;
  TEST_ASSERT_EQUAL(255, fpga_commands_start(&table, request("a", CommandType::Arm))->tag);
  TEST_ASSERT_EQUAL(1, fpga_commands_start(&table, request("b", CommandType::Arm))->tag);
  for (uint8_t i = 2; i < FPGA_PENDING_COMMANDS; ++i) {
    TEST_ASSERT_NOT_NULL(fpga_commands_start(&table, request("c", CommandType::Arm)));
  }
  TEST_ASSERT_NULL(fpga_commands_start(&table, request("d", CommandType::Arm)));
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_vectors_file_is_available);
  RUN_TEST(test_crc_matches_reference);
  RUN_TEST(test_state_frames_decode_to_the_reference_report);
  RUN_TEST(test_ack_and_results_decode);
  RUN_TEST(test_esp_frames_match_reference_bytes);
  RUN_TEST(test_streams_find_exactly_the_valid_frames);
  RUN_TEST(test_invalid_payloads_are_rejected);
  RUN_TEST(test_unacknowledged_command_is_resent_then_dropped);
  RUN_TEST(test_acknowledged_command_waits_for_its_result);
  RUN_TEST(test_table_is_bounded_and_tags_skip_zero);
  return UNITY_END();
}
