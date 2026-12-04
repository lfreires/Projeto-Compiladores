#include "domain.h"

#include <string.h>

namespace {

struct ZoneStateName {
  ZoneState state;
  const char* name;
};

struct CentralStateName {
  CentralState state;
  const char* name;
};

// Tabelas únicas de nomes: um valor novo só precisa ser acrescentado aqui.
constexpr ZoneStateName ZONE_STATE_NAMES[] = {
    {ZoneState::Isolada, "ISOLADA"},   {ZoneState::Monitora, "MONITORA"},
    {ZoneState::Vigia, "VIGIA"},       {ZoneState::Confirma, "CONFIRMA"},
    {ZoneState::AlNormal, "AL_NORMAL"}, {ZoneState::AlDeg, "AL_DEG"},
};

constexpr CentralStateName CENTRAL_STATE_NAMES[] = {
    {CentralState::Desarmada, "DESARMADA"},
    {CentralState::Armada, "ARMADA"},
    {CentralState::Atraso, "ATRASO"},
    {CentralState::Disparo, "DISPARO"},
};

}  // namespace

const char* zone_state_name(ZoneState state) {
  for (const auto& entry : ZONE_STATE_NAMES) {
    if (entry.state == state) return entry.name;
  }
  return "?";
}

const char* central_state_name(CentralState state) {
  for (const auto& entry : CENTRAL_STATE_NAMES) {
    if (entry.state == state) return entry.name;
  }
  return "?";
}

const char* command_type_name(CommandType type) {
  return type == CommandType::Arm ? "ARM" : "DISARM";
}

bool command_type_parse(const char* name, CommandType* out) {
  if (strcmp(name, "ARM") == 0) {
    *out = CommandType::Arm;
    return true;
  }
  if (strcmp(name, "DISARM") == 0) {
    *out = CommandType::Disarm;
    return true;
  }
  return false;
}

const char* command_outcome_name(CommandOutcome outcome) {
  switch (outcome) {
    case CommandOutcome::Forwarded: return "FORWARDED";
    case CommandOutcome::Expired: return "EXPIRED";
    case CommandOutcome::Duplicate: return "DUPLICATE";
    case CommandOutcome::Invalid: return "INVALID";
    case CommandOutcome::Confirmed: return "CONFIRMED";
    case CommandOutcome::Refused: return "REFUSED";
    case CommandOutcome::NoResponse: return "NO_RESPONSE";
  }
  return "?";
}

CommandStage command_outcome_stage(CommandOutcome outcome) {
  switch (outcome) {
    case CommandOutcome::Confirmed:
    case CommandOutcome::Refused:
    case CommandOutcome::NoResponse: return CommandStage::Completed;
    default: return CommandStage::Received;
  }
}

const char* command_stage_name(CommandStage stage) {
  return stage == CommandStage::Completed ? "COMPLETED" : "RECEIVED";
}

const char* origin_name(Origin origin) { return origin == Origin::Fpga ? "fpga" : "debug"; }

bool zone_state_parse(const char* name, ZoneState* out) {
  for (const auto& entry : ZONE_STATE_NAMES) {
    if (strcmp(entry.name, name) == 0) {
      *out = entry.state;
      return true;
    }
  }
  return false;
}

bool central_state_parse(const char* name, CentralState* out) {
  for (const auto& entry : CENTRAL_STATE_NAMES) {
    if (strcmp(entry.name, name) == 0) {
      *out = entry.state;
      return true;
    }
  }
  return false;
}

bool zone_report_equal(const ZoneReport& a, const ZoneReport& b) {
  return a.state == b.state && a.al == b.al && a.deg == b.deg && a.fault == b.fault &&
         a.sensor_a == b.sensor_a && a.sensor_b == b.sensor_b;
}

bool central_report_equal(const CentralReport& a, const CentralReport& b) {
  if (a.central != b.central || a.degraded != b.degraded) return false;
  for (uint8_t i = 0; i < ZONE_COUNT; ++i) {
    if (!zone_report_equal(a.zones[i], b.zones[i])) return false;
  }
  return true;
}
