#include <unity.h>

#include "domain.h"

void setUp() {}
void tearDown() {}

static void test_zone_state_names_round_trip() {
  const ZoneState all[] = {ZoneState::Isolada, ZoneState::Monitora, ZoneState::Vigia,
                           ZoneState::Confirma, ZoneState::AlNormal, ZoneState::AlDeg};
  for (ZoneState state : all) {
    ZoneState parsed;
    TEST_ASSERT_TRUE(zone_state_parse(zone_state_name(state), &parsed));
    TEST_ASSERT_EQUAL(static_cast<int>(state), static_cast<int>(parsed));
  }
  TEST_ASSERT_EQUAL_STRING("AL_DEG", zone_state_name(ZoneState::AlDeg));
}

static void test_central_state_names_round_trip() {
  const CentralState all[] = {CentralState::Desarmada, CentralState::Armada, CentralState::Atraso,
                              CentralState::Disparo};
  for (CentralState state : all) {
    CentralState parsed;
    TEST_ASSERT_TRUE(central_state_parse(central_state_name(state), &parsed));
    TEST_ASSERT_EQUAL(static_cast<int>(state), static_cast<int>(parsed));
  }
}

static void test_unknown_names_are_rejected() {
  ZoneState zone;
  CentralState central;
  TEST_ASSERT_FALSE(zone_state_parse("ALARME", &zone));
  TEST_ASSERT_FALSE(zone_state_parse("vigia", &zone));  // nomes do contrato são maiúsculos
  TEST_ASSERT_FALSE(central_state_parse("", &central));
}

static void test_report_equality_considers_every_field() {
  CentralReport a{};
  CentralReport b{};
  TEST_ASSERT_TRUE(central_report_equal(a, b));
  b.zones[3].sensor_b = SensorReading::Active;
  TEST_ASSERT_FALSE(central_report_equal(a, b));
  b = a;
  b.degraded = true;
  TEST_ASSERT_FALSE(central_report_equal(a, b));
}

static void test_command_names_match_contract() {
  CommandType type;
  TEST_ASSERT_TRUE(command_type_parse("DISARM", &type));
  TEST_ASSERT_EQUAL_STRING("DISARM", command_type_name(type));
  TEST_ASSERT_FALSE(command_type_parse("arm", &type));
  TEST_ASSERT_EQUAL_STRING("NO_RESPONSE", command_outcome_name(CommandOutcome::NoResponse));
  // Recebimento (gateway) e execução (central) são estágios distintos do contrato.
  const CommandOutcome received[] = {CommandOutcome::Forwarded, CommandOutcome::Expired,
                                     CommandOutcome::Duplicate, CommandOutcome::Invalid};
  for (CommandOutcome o : received) {
    TEST_ASSERT_EQUAL_STRING("RECEIVED", command_stage_name(command_outcome_stage(o)));
  }
  const CommandOutcome completed[] = {CommandOutcome::Confirmed, CommandOutcome::Refused,
                                      CommandOutcome::NoResponse};
  for (CommandOutcome o : completed) {
    TEST_ASSERT_EQUAL_STRING("COMPLETED", command_stage_name(command_outcome_stage(o)));
  }
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_command_names_match_contract);
  RUN_TEST(test_zone_state_names_round_trip);
  RUN_TEST(test_central_state_names_round_trip);
  RUN_TEST(test_unknown_names_are_rejected);
  RUN_TEST(test_report_equality_considers_every_field);
  return UNITY_END();
}
