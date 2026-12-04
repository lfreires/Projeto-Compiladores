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
  const Change change{ChangeKind::Zone, 1};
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

static void test_central_event_has_no_zone_and_null_ts_without_clock() {
  char out[384];
  const Change change{ChangeKind::Central, 0};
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
  const Change change{ChangeKind::Zone, 1};
  TEST_ASSERT_EQUAL(0, codec_encode_event(sample_meta(nullptr), sample_report(), change,
                                          "debug_button", out, sizeof(out)));
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_zone_event_matches_contract_example);
  RUN_TEST(test_central_event_has_no_zone_and_null_ts_without_clock);
  RUN_TEST(test_state_has_four_zones_and_optional_sensors);
  RUN_TEST(test_lwt_status_has_only_required_fields);
  RUN_TEST(test_diag_fields);
  RUN_TEST(test_small_buffer_returns_zero_instead_of_truncating);
  return UNITY_END();
}
