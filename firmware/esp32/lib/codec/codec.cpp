#include "codec.h"

#include <ArduinoJson.h>
#include <ctype.h>
#include <stdio.h>
#include <string.h>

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
  } else if (change.kind == ChangeKind::Fault) {
    doc["type"] = "fault";
    doc["zone"] = change.zone;
    doc["fault_code"] = FAULT_CODE_ZONE;
    doc["fault_active"] = change.active;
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

namespace {

// Dias desde 1970-01-01 para uma data civil (algoritmo de H. Hinnant, válido para o calendário
// gregoriano proléptico). Evita depender de timegm, que não existe no newlib da ESP32.
int64_t days_from_civil(int64_t year, unsigned month, unsigned day) {
  year -= month <= 2;
  const int64_t era = (year >= 0 ? year : year - 399) / 400;
  const unsigned yoe = static_cast<unsigned>(year - era * 400);
  const unsigned doy = (153 * (month + (month > 2 ? -3 : 9)) + 2) / 5 + day - 1;
  const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
  return era * 146097 + static_cast<int64_t>(doe) - 719468;
}

bool is_leap_year(int year) { return (year % 4 == 0 && year % 100 != 0) || year % 400 == 0; }

int days_in_month(int year, int month) {
  static constexpr int DAYS[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
  return month == 2 && is_leap_year(year) ? 29 : DAYS[month - 1];
}

constexpr size_t REQUESTED_BY_MAX_LEN = 64;  // contrato: requested_by tem no máximo 64 caracteres

bool is_uuid(const char* text) {
  if (strlen(text) != CMD_ID_LEN) return false;
  for (uint8_t i = 0; i < CMD_ID_LEN; ++i) {
    const bool dash_position = i == 8 || i == 13 || i == 18 || i == 23;
    if (dash_position ? text[i] != '-' : !isxdigit(static_cast<unsigned char>(text[i]))) {
      return false;
    }
  }
  return true;
}

}  // namespace

bool codec_parse_iso8601_ms(const char* text, int64_t* out_ms) {
  if (text == nullptr) return false;
  int year, month, day, hour, minute, second, consumed = 0;
  if (sscanf(text, "%4d-%2d-%2dT%2d:%2d:%2d%n", &year, &month, &day, &hour, &minute, &second,
             &consumed) != 6 || consumed != 19) {
    return false;
  }
  if (month < 1 || month > 12 || day < 1 || day > days_in_month(year, month) || hour > 23 ||
      minute > 59 || second > 59) {
    return false;  // ex.: 31/02 ou 29/02 em ano não bissexto
  }
  const char* rest = text + consumed;
  int millis = 0;
  if (*rest == '.') {
    int digits = 0;
    for (++rest; isdigit(static_cast<unsigned char>(*rest)); ++rest, ++digits) {
      if (digits < 3) millis = millis * 10 + (*rest - '0');
    }
    if (digits == 0) return false;
    for (; digits < 3; ++digits) millis *= 10;
  }
  if (strcmp(rest, "Z") != 0) return false;  // o contrato usa sempre UTC
  const int64_t days = days_from_civil(year, static_cast<unsigned>(month),
                                       static_cast<unsigned>(day));
  *out_ms = ((days * 24 + hour) * 60 + minute) * 60000LL + second * 1000LL + millis;
  return true;
}

DecodeStatus codec_decode_command(const char* json, size_t length, DecodedCommand* out) {
  out->cmd_id[0] = '\0';
  JsonDocument doc;
  if (deserializeJson(doc, json, length) != DeserializationError::Ok) {
    return DecodeStatus::BadPayload;
  }
  const char* cmd_id = doc["cmd_id"] | "";
  if (!is_uuid(cmd_id)) return DecodeStatus::BadPayload;
  // Forma canônica (minúsculas): o mesmo UUID escrito de outro jeito é o mesmo comando.
  for (uint8_t i = 0; i < CMD_ID_LEN; ++i) {
    out->cmd_id[i] = static_cast<char>(tolower(static_cast<unsigned char>(cmd_id[i])));
  }
  out->cmd_id[CMD_ID_LEN] = '\0';

  // Todos os campos obrigatórios do contrato (perimeter.cmd/1), não só os que o gateway usa.
  const char* schema = doc["schema"] | "";
  const char* type = doc["type"] | "";
  const char* requested_by = doc["requested_by"] | "";
  const size_t requested_by_len = strlen(requested_by);
  int64_t issued_at_ms = 0;
  if (strcmp(schema, "perimeter.cmd/1") != 0 || !command_type_parse(type, &out->type) ||
      !codec_parse_iso8601_ms(doc["issued_at"] | "", &issued_at_ms) ||
      !codec_parse_iso8601_ms(doc["expires_at"] | "", &out->expires_at_ms) ||
      !doc["requested_by"].is<const char*>() || requested_by_len > REQUESTED_BY_MAX_LEN) {
    return DecodeStatus::BadPayload;
  }
  return DecodeStatus::Ok;
}

size_t codec_encode_cmd_result(const MessageMeta& meta, const CommandResult& result, char* out,
                               size_t capacity) {
  JsonDocument doc;
  put_envelope(doc, "perimeter.cmd_result/1", meta);
  doc["cmd_id"] = result.cmd_id;
  doc["stage"] = command_stage_name(command_outcome_stage(result.outcome));
  doc["outcome"] = command_outcome_name(result.outcome);
  if (result.has_central_state) doc["central_state"] = central_state_name(result.central);
  if (result.reason[0] != '\0') doc["reason"] = result.reason;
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
