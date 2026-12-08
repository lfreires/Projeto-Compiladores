#if defined(DEBUG_SOURCE) || defined(PIO_UNIT_TESTING)

#include "debug_scenarios.h"

#include <stdlib.h>
#include <string.h>

namespace {

bool parse_on_off(const char* text, bool* value) {
  if (text == nullptr) return false;
  if (strcmp(text, "on") == 0) {
    *value = true;
  } else if (strcmp(text, "off") == 0) {
    *value = false;
  } else {
    return false;
  }
  return true;
}

// Estado de repouso de uma zona para o estado atual da central (desarmada → MONITORA).
ZoneState resting_state(const CentralReport& report) {
  return report.central == CentralState::Desarmada ? ZoneState::Monitora : ZoneState::Vigia;
}

// MODO_DEGRADADO simulado: alguma zona isolada, degradada ou em falha.
void refresh_degraded(CentralReport* report) {
  bool degraded = false;
  for (const ZoneReport& zone : report->zones) {
    degraded = degraded || zone.deg || zone.fault || zone.state == ZoneState::Isolada;
  }
  report->degraded = degraded;
}

// Troca o estado da zona mantendo a falha, que é independente do estado (sinal F_Z).
void set_zone_keeping_fault(CentralReport* report, uint8_t zone, ZoneState state) {
  const bool fault = report->zones[zone - 1].fault;
  report->zones[zone - 1] = debug_fixture_zone(state);
  report->zones[zone - 1].fault = fault;
}

bool is(const char* text, const char* expected) {
  return text != nullptr && strcmp(text, expected) == 0;
}

}  // namespace

ZoneReport debug_fixture_zone(ZoneState state) {
  const bool alarm =
      state == ZoneState::Confirma || state == ZoneState::AlNormal || state == ZoneState::AlDeg;
  const bool degraded = state == ZoneState::AlDeg || state == ZoneState::Isolada;
  return {state, alarm, degraded, false, SensorReading::Unknown, SensorReading::Unknown};
}

void debug_set_all_zones(CentralReport* report, ZoneState state) {
  for (ZoneReport& zone : report->zones) zone = debug_fixture_zone(state);
}

bool debug_parse_zone(const char* text, uint8_t* zone) {
  if (text == nullptr) return false;
  char* end = nullptr;
  const long value = strtol(text, &end, 10);
  if (end == text || *end != '\0' || value < 1 || value > ZONE_COUNT) return false;
  *zone = static_cast<uint8_t>(value);
  return true;
}

bool debug_apply_scenario(CentralReport* report, const char* cmd, const char* arg1,
                          const char* arg2) {
  uint8_t zone = 0;
  bool on = true;
  if (is(cmd, "fault") && debug_parse_zone(arg1, &zone) && parse_on_off(arg2, &on)) {
    report->zones[zone - 1].fault = on;
  } else if (is(cmd, "isolate") && debug_parse_zone(arg1, &zone) &&
             (arg2 == nullptr || parse_on_off(arg2, &on))) {
    set_zone_keeping_fault(report, zone, on ? ZoneState::Isolada : resting_state(*report));
  } else if (is(cmd, "scenario") && is(arg1, "simultaneous") && arg2 == nullptr) {
    set_zone_keeping_fault(report, 1, ZoneState::AlNormal);
    set_zone_keeping_fault(report, 2, ZoneState::AlNormal);
  } else if (is(cmd, "scenario") && is(arg1, "degraded") && debug_parse_zone(arg2, &zone)) {
    set_zone_keeping_fault(report, zone, ZoneState::AlDeg);
  } else if (is(cmd, "recover") && arg1 == nullptr) {
    debug_set_all_zones(report, resting_state(*report));
  } else {
    return false;
  }
  refresh_degraded(report);
  return true;
}

#endif  // DEBUG_SOURCE || PIO_UNIT_TESTING
