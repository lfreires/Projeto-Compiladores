#include <ArduinoJson.h>
#include <string.h>
#include <unity.h>

#include "codec.h"

void setUp() {}
void tearDown() {}

static CentralReport sample_report() {
  CentralReport report{};
  report.central = CentralState::Armada;
  for (ZoneReport& zone : report.zones) {
    zone.state = ZoneState::Vigia;
    zone.sensor_a = SensorReading::Unknown;
    zone.sensor_b = SensorReading::Unknown;
  }
  report.zones[0] = {ZoneState::AlNormal, true, false, false, SensorReading::Active,
                     SensorReading::Active};
  return report;
}

static MessageMeta sample_meta(const char* ts) {
  return {"central-01", 12, 345, ts, 734512, Origin::Debug, true};
}

static JsonDocument parse(const char* json) {
  JsonDocument doc;
  TEST_ASSERT_EQUAL(DeserializationError::Ok, deserializeJson(doc, json).code());
  return doc;
}

static void test_zone_event_matches_contract_example() {
  char out[384];
  const Change change{ChangeKind::Zone, 1, false};
  const size_t length = codec_encode_event(sample_meta("2026-12-03T14:05:12.345Z"),
                                           sample_report(), change, "debug_button", out,
                                           sizeof(out));
  TEST_ASSERT_GREATER_THAN(0, length);
  JsonDocument doc = parse(out);
  TEST_ASSERT_EQUAL_STRING("perimeter.event/1", doc["schema"]);
  TEST_ASSERT_EQUAL_STRING("central-01", doc["device_id"]);
  TEST_ASSERT_EQUAL(12, doc["boot_id"].as<uint32_t>());
  TEST_ASSERT_EQUAL(345, doc["seq"].as<uint32_t>());
  TEST_ASSERT_EQUAL_STRING("2026-12-03T14:05:12.345Z", doc["ts"]);
  TEST_ASSERT_EQUAL(734512, doc["uptime_ms"].as<uint32_t>());
  TEST_ASSERT_EQUAL_STRING("debug", doc["origin"]);
  TEST_ASSERT_TRUE(doc["test"].as<bool>());
  TEST_ASSERT_EQUAL_STRING("zone_state_changed", doc["type"]);
  TEST_ASSERT_EQUAL(1, doc["zone"].as<int>());
  TEST_ASSERT_EQUAL_STRING("AL_NORMAL", doc["zone_state"]);
  TEST_ASSERT_EQUAL_STRING("ARMADA", doc["central_state"]);
  TEST_ASSERT_FALSE(doc["degraded"].as<bool>());
  TEST_ASSERT_EQUAL_STRING("debug_button", doc["reason"]);
}

static void test_fault_event_carries_code_and_whether_it_is_active() {  // FT-004
  char out[384];
  CentralReport report = sample_report();
  report.zones[1].fault = true;
  report.degraded = true;
  const Change change{ChangeKind::Fault, 2, true};
  TEST_ASSERT_GREATER_THAN(0, codec_encode_event(sample_meta("2026-12-05T18:19:10.500Z"), report,
                                                 change, "debug_scenario", out, sizeof(out)));
  JsonDocument doc = parse(out);
  TEST_ASSERT_EQUAL_STRING("fault", doc["type"]);
  TEST_ASSERT_EQUAL(2, doc["zone"].as<int>());
  TEST_ASSERT_EQUAL_STRING("zone_fault", doc["fault_code"]);
  TEST_ASSERT_TRUE(doc["fault_active"].as<bool>());
  TEST_ASSERT_FALSE(doc["zone_state"].is<const char*>());
  TEST_ASSERT_TRUE(doc["degraded"].as<bool>());

  const Change ended{ChangeKind::Fault, 2, false};
  TEST_ASSERT_GREATER_THAN(0, codec_encode_event(sample_meta(nullptr), report, ended,
                                                 "debug_scenario", out, sizeof(out)));
  TEST_ASSERT_FALSE(parse(out)["fault_active"].as<bool>());
}

static void test_central_event_has_no_zone_and_null_ts_without_clock() {
  char out[384];
  const Change change{ChangeKind::Central, 0, false};
  TEST_ASSERT_GREATER_THAN(0, codec_encode_event(sample_meta(nullptr), sample_report(), change,
                                                 nullptr, out, sizeof(out)));
  JsonDocument doc = parse(out);
  TEST_ASSERT_EQUAL_STRING("central_state_changed", doc["type"]);
  TEST_ASSERT_FALSE(doc["zone"].is<int>());
  TEST_ASSERT_NOT_NULL(strstr(out, "\"ts\":null"));  // obrigatório: presente valendo null
  TEST_ASSERT_FALSE(doc["reason"].is<const char*>());
}

static void test_state_has_four_zones_and_optional_sensors() {
  char out[768];
  TEST_ASSERT_GREATER_THAN(0, codec_encode_state(sample_meta(nullptr), sample_report(), out,
                                                 sizeof(out)));
  JsonDocument doc = parse(out);
  TEST_ASSERT_EQUAL_STRING("perimeter.state/1", doc["schema"]);
  TEST_ASSERT_EQUAL(4, doc["zones"].size());
  TEST_ASSERT_EQUAL(1, doc["zones"][0]["zone"].as<int>());
  TEST_ASSERT_TRUE(doc["zones"][0]["sensors"]["a"].as<bool>());
  TEST_ASSERT_FALSE(doc["zones"][1]["sensors"].is<JsonObject>());  // desconhecidos: omitidos
  TEST_ASSERT_EQUAL_STRING("VIGIA", doc["zones"][3]["state"]);
}

static void test_lwt_status_has_only_required_fields() {
  char out[128];
  TEST_ASSERT_GREATER_THAN(0, codec_encode_status("central-01", false, 12, nullptr, nullptr,
                                                  nullptr, out, sizeof(out)));
  JsonDocument doc = parse(out);
  TEST_ASSERT_EQUAL(4, doc.size());
  TEST_ASSERT_FALSE(doc["online"].as<bool>());
}

static void test_diag_fields() {
  char out[384];
  const DiagInfo diag{182344, 170112, -58, 2, 1, 3};
  TEST_ASSERT_GREATER_THAN(0, codec_encode_diag("central-01", 12, 900000, nullptr, diag, out,
                                                sizeof(out)));
  JsonDocument doc = parse(out);
  TEST_ASSERT_EQUAL_STRING("perimeter.diag/1", doc["schema"]);
  TEST_ASSERT_EQUAL(-58, doc["wifi_rssi"].as<int>());
  TEST_ASSERT_EQUAL(3, doc["mqtt_reconnects"].as<int>());
}

static void test_small_buffer_returns_zero_instead_of_truncating() {
  char out[40];
  const Change change{ChangeKind::Zone, 1, false};
  TEST_ASSERT_EQUAL(0, codec_encode_event(sample_meta(nullptr), sample_report(), change,
                                          "debug_button", out, sizeof(out)));
}

// --- Comandos (FT-002) --------------------------------------------------------------------------

static void test_iso8601_known_instants() {
  int64_t ms = 0;
  TEST_ASSERT_TRUE(codec_parse_iso8601_ms("1970-01-01T00:00:00Z", &ms));
  TEST_ASSERT_EQUAL_INT64(0, ms);
  TEST_ASSERT_TRUE(codec_parse_iso8601_ms("2026-12-03T14:20:15.000Z", &ms));
  TEST_ASSERT_EQUAL_INT64(1796307615000LL, ms);
  TEST_ASSERT_TRUE(codec_parse_iso8601_ms("2024-02-29T23:59:59.5Z", &ms));  // ano bissexto
  TEST_ASSERT_EQUAL_INT64(1709251199500LL, ms);
}

static void test_iso8601_rejects_other_formats() {
  int64_t ms = 0;
  TEST_ASSERT_FALSE(codec_parse_iso8601_ms("2026-12-03T14:20:15+00:00", &ms));  // só "Z"
  TEST_ASSERT_FALSE(codec_parse_iso8601_ms("2026-12-03 14:20:15Z", &ms));
  TEST_ASSERT_FALSE(codec_parse_iso8601_ms("2026-13-03T14:20:15Z", &ms));
  TEST_ASSERT_FALSE(codec_parse_iso8601_ms("2026-12-03T14:20:15.Z", &ms));
  TEST_ASSERT_FALSE(codec_parse_iso8601_ms("", &ms));
}

static const char* CMD_EXAMPLE =  // contracts/mqtt/examples/cmd.arm.json
    "{\"schema\":\"perimeter.cmd/1\",\"cmd_id\":\"6f1c2b9e-3d4a-4b8e-9a51-2c7d8e9f0a12\","
    "\"type\":\"ARM\",\"issued_at\":\"2026-12-03T14:20:00.000Z\","
    "\"expires_at\":\"2026-12-03T14:20:15.000Z\",\"requested_by\":\"user:1\"}";

static void test_decode_contract_command() {
  DecodedCommand c;
  TEST_ASSERT_EQUAL(static_cast<int>(DecodeStatus::Ok),
                    static_cast<int>(codec_decode_command(CMD_EXAMPLE, strlen(CMD_EXAMPLE), &c)));
  TEST_ASSERT_EQUAL_STRING("6f1c2b9e-3d4a-4b8e-9a51-2c7d8e9f0a12", c.cmd_id);
  TEST_ASSERT_EQUAL(static_cast<int>(CommandType::Arm), static_cast<int>(c.type));
  TEST_ASSERT_EQUAL_INT64(1796307615000LL, c.expires_at_ms);
}

static void test_bad_command_keeps_cmd_id_when_present() {
  const char* bad_type =
      "{\"schema\":\"perimeter.cmd/1\",\"cmd_id\":\"6f1c2b9e-3d4a-4b8e-9a51-2c7d8e9f0a12\","
      "\"type\":\"OPEN\",\"expires_at\":\"2026-12-03T14:20:15.000Z\"}";
  DecodedCommand c;
  TEST_ASSERT_EQUAL(static_cast<int>(DecodeStatus::BadPayload),
                    static_cast<int>(codec_decode_command(bad_type, strlen(bad_type), &c)));
  TEST_ASSERT_EQUAL_STRING("6f1c2b9e-3d4a-4b8e-9a51-2c7d8e9f0a12", c.cmd_id);  // responde INVALID

  const char* bad_id = "{\"schema\":\"perimeter.cmd/1\",\"cmd_id\":\"123\",\"type\":\"ARM\"}";
  TEST_ASSERT_EQUAL(static_cast<int>(DecodeStatus::BadPayload),
                    static_cast<int>(codec_decode_command(bad_id, strlen(bad_id), &c)));
  TEST_ASSERT_EQUAL_STRING("", c.cmd_id);  // sem id válido: não há a quem responder

  const char* not_json = "{arm";
  TEST_ASSERT_EQUAL(static_cast<int>(DecodeStatus::BadPayload),
                    static_cast<int>(codec_decode_command(not_json, strlen(not_json), &c)));
}

static void test_cmd_result_stages_and_optional_fields() {
  char out[384];
  CommandResult received{};
  strncpy(received.cmd_id, "6f1c2b9e-3d4a-4b8e-9a51-2c7d8e9f0a12", CMD_ID_LEN);
  received.outcome = CommandOutcome::Forwarded;
  TEST_ASSERT_GREATER_THAN(0, codec_encode_cmd_result(sample_meta(nullptr), received, out,
                                                      sizeof(out)));
  JsonDocument doc = parse(out);
  TEST_ASSERT_EQUAL_STRING("perimeter.cmd_result/1", doc["schema"]);
  TEST_ASSERT_EQUAL_STRING("RECEIVED", doc["stage"]);
  TEST_ASSERT_EQUAL_STRING("FORWARDED", doc["outcome"]);
  TEST_ASSERT_FALSE(doc["central_state"].is<const char*>());
  TEST_ASSERT_FALSE(doc["reason"].is<const char*>());

  CommandResult refused = received;
  refused.outcome = CommandOutcome::Refused;
  refused.has_central_state = true;
  refused.central = CentralState::Armada;
  strncpy(refused.reason, "debug_refused", REASON_MAX_LEN - 1);
  codec_encode_cmd_result(sample_meta(nullptr), refused, out, sizeof(out));
  doc = parse(out);
  TEST_ASSERT_EQUAL_STRING("COMPLETED", doc["stage"]);
  TEST_ASSERT_EQUAL_STRING("REFUSED", doc["outcome"]);
  TEST_ASSERT_EQUAL_STRING("ARMADA", doc["central_state"]);
  TEST_ASSERT_EQUAL_STRING("debug_refused", doc["reason"]);
}

// --- Revisão da FT-002: item 3 (campos obrigatórios e datas) e item 5 (UUID) ---------------------

static DecodeStatus decode(const char* json, DecodedCommand* out) {
  return codec_decode_command(json, strlen(json), out);
}

static void test_command_without_required_fields_is_bad_payload() {
  DecodedCommand c;
  const char* no_issued_at =
      "{\"schema\":\"perimeter.cmd/1\",\"cmd_id\":\"6f1c2b9e-3d4a-4b8e-9a51-2c7d8e9f0a12\","
      "\"type\":\"ARM\",\"expires_at\":\"2026-12-03T14:20:15.000Z\",\"requested_by\":\"x\"}";
  TEST_ASSERT_EQUAL(static_cast<int>(DecodeStatus::BadPayload),
                    static_cast<int>(decode(no_issued_at, &c)));
  const char* no_requested_by =
      "{\"schema\":\"perimeter.cmd/1\",\"cmd_id\":\"6f1c2b9e-3d4a-4b8e-9a51-2c7d8e9f0a12\","
      "\"type\":\"ARM\",\"issued_at\":\"2026-12-03T14:20:00.000Z\","
      "\"expires_at\":\"2026-12-03T14:20:15.000Z\"}";
  TEST_ASSERT_EQUAL(static_cast<int>(DecodeStatus::BadPayload),
                    static_cast<int>(decode(no_requested_by, &c)));
}

static void test_impossible_dates_are_rejected() {
  int64_t ms = 0;
  TEST_ASSERT_FALSE(codec_parse_iso8601_ms("2026-02-31T00:00:00Z", &ms));
  TEST_ASSERT_FALSE(codec_parse_iso8601_ms("2026-02-29T00:00:00Z", &ms));  // 2026 não é bissexto
  TEST_ASSERT_FALSE(codec_parse_iso8601_ms("2026-04-31T00:00:00Z", &ms));
  TEST_ASSERT_FALSE(codec_parse_iso8601_ms("2100-02-29T00:00:00Z", &ms));  // múltiplo de 100
  TEST_ASSERT_TRUE(codec_parse_iso8601_ms("2000-02-29T00:00:00Z", &ms));   // múltiplo de 400
  TEST_ASSERT_TRUE(codec_parse_iso8601_ms("2028-02-29T23:59:59Z", &ms));
}

static void test_cmd_id_is_normalized_to_lowercase() {
  const char* upper =
      "{\"schema\":\"perimeter.cmd/1\",\"cmd_id\":\"6F1C2B9E-3D4A-4B8E-9A51-2C7D8E9F0A12\","
      "\"type\":\"ARM\",\"issued_at\":\"2026-12-03T14:20:00.000Z\","
      "\"expires_at\":\"2026-12-03T14:20:15.000Z\",\"requested_by\":\"painel\"}";
  DecodedCommand c;
  TEST_ASSERT_EQUAL(static_cast<int>(DecodeStatus::Ok), static_cast<int>(decode(upper, &c)));
  TEST_ASSERT_EQUAL_STRING("6f1c2b9e-3d4a-4b8e-9a51-2c7d8e9f0a12", c.cmd_id);
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_command_without_required_fields_is_bad_payload);
  RUN_TEST(test_impossible_dates_are_rejected);
  RUN_TEST(test_cmd_id_is_normalized_to_lowercase);
  RUN_TEST(test_zone_event_matches_contract_example);
  RUN_TEST(test_fault_event_carries_code_and_whether_it_is_active);
  RUN_TEST(test_central_event_has_no_zone_and_null_ts_without_clock);
  RUN_TEST(test_state_has_four_zones_and_optional_sensors);
  RUN_TEST(test_lwt_status_has_only_required_fields);
  RUN_TEST(test_diag_fields);
  RUN_TEST(test_small_buffer_returns_zero_instead_of_truncating);
  RUN_TEST(test_iso8601_known_instants);
  RUN_TEST(test_iso8601_rejects_other_formats);
  RUN_TEST(test_decode_contract_command);
  RUN_TEST(test_bad_command_keeps_cmd_id_when_present);
  RUN_TEST(test_cmd_result_stages_and_optional_fields);
  return UNITY_END();
}
