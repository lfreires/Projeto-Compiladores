#include "codec.h"

#include <ArduinoJson.h>

namespace {

void put_envelope(JsonDocument& doc, const char* schema, const MessageMeta& meta) {
  doc["schema"] = schema;
  doc["device_id"] = meta.device_id;
  doc["boot_id"] = meta.boot_id;
  doc["seq"] = meta.seq;
  if (meta.ts != nullptr) {
    doc["ts"] = meta.ts;
  } else {
    doc["ts"] = nullptr;
  }
  doc["uptime_ms"] = meta.uptime_ms;
  doc["origin"] = origin_name(meta.origin);
  doc["test"] = meta.test;
}

void put_sensor(JsonObject sensors, const char* key, SensorReading reading) {
  if (reading == SensorReading::Unknown) {
    sensors[key] = nullptr;
  } else {
    sensors[key] = reading == SensorReading::Active;
  }
}

// Serializa garantindo que o JSON inteiro coube (serializeJson trunca em silêncio).
size_t finish(const JsonDocument& doc, char* out, size_t capacity) {
  if (doc.overflowed() || capacity == 0) return 0;
  const size_t needed = measureJson(doc);
  if (needed + 1 > capacity) return 0;
  return serializeJson(doc, out, capacity);
}

}  // namespace

size_t codec_encode_event(const MessageMeta& meta, const CentralReport& report, const Change& change,
                          const char* reason, char* out, size_t capacity) {
  JsonDocument doc;
  put_envelope(doc, "perimeter.event/1", meta);
  if (change.kind == ChangeKind::Zone) {
    doc["type"] = "zone_state_changed";
    doc["zone"] = change.zone;
    doc["zone_state"] = zone_state_name(report.zones[change.zone - 1].state);
  } else {
    doc["type"] = "central_state_changed";
  }
  doc["central_state"] = central_state_name(report.central);
  doc["degraded"] = report.degraded;
  if (reason != nullptr && reason[0] != '\0') doc["reason"] = reason;
  return finish(doc, out, capacity);
}

size_t codec_encode_state(const MessageMeta& meta, const CentralReport& report, char* out,
                          size_t capacity) {
  JsonDocument doc;
  put_envelope(doc, "perimeter.state/1", meta);
  doc["central_state"] = central_state_name(report.central);
  doc["degraded"] = report.degraded;
  JsonArray zones = doc["zones"].to<JsonArray>();
  for (uint8_t i = 0; i < ZONE_COUNT; ++i) {
    const ZoneReport& zone = report.zones[i];
    JsonObject item = zones.add<JsonObject>();
    item["zone"] = i + 1;
    item["state"] = zone_state_name(zone.state);
    item["al"] = zone.al;
    item["deg"] = zone.deg;
    item["fault"] = zone.fault;
    if (zone.sensor_a != SensorReading::Unknown || zone.sensor_b != SensorReading::Unknown) {
      JsonObject sensors = item["sensors"].to<JsonObject>();
      put_sensor(sensors, "a", zone.sensor_a);
      put_sensor(sensors, "b", zone.sensor_b);
    }
  }
  return finish(doc, out, capacity);
}

size_t codec_encode_status(const char* device_id, bool online, uint32_t boot_id,
                           const char* fw_version, const char* reset_reason, const char* ts,
                           char* out, size_t capacity) {
  JsonDocument doc;
  doc["schema"] = "perimeter.status/1";
  doc["device_id"] = device_id;
  doc["online"] = online;
  doc["boot_id"] = boot_id;
  if (fw_version != nullptr) doc["fw_version"] = fw_version;
  if (reset_reason != nullptr) doc["reset_reason"] = reset_reason;
  if (ts != nullptr) doc["ts"] = ts;
  return finish(doc, out, capacity);
}

size_t codec_encode_diag(const char* device_id, uint32_t boot_id, uint64_t uptime_ms,
                         const char* ts, const DiagInfo& diag, char* out, size_t capacity) {
  JsonDocument doc;
  doc["schema"] = "perimeter.diag/1";
  doc["device_id"] = device_id;
  doc["boot_id"] = boot_id;
  doc["uptime_ms"] = uptime_ms;
  if (ts != nullptr) {
    doc["ts"] = ts;
  } else {
    doc["ts"] = nullptr;
  }
  doc["free_heap"] = diag.free_heap;
  doc["min_free_heap"] = diag.min_free_heap;
  doc["wifi_rssi"] = diag.wifi_rssi;
  doc["outbox_depth"] = diag.outbox_depth;
  doc["outbox_dropped"] = diag.outbox_dropped;
  doc["mqtt_reconnects"] = diag.mqtt_reconnects;
  return finish(doc, out, capacity);
}
