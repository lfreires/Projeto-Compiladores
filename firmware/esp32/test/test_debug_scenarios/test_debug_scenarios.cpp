// Cenários de manutenção da Debug Source (FT-004): transformações do retrato, sem console nem fila.
#include <string.h>
#include <unity.h>

#include "debug_scenarios.h"

void setUp() {}
void tearDown() {}

static CentralReport armed() {
  CentralReport report{};
  report.central = CentralState::Armada;
  debug_set_all_zones(&report, ZoneState::Vigia);
  return report;
}

static bool same(const CentralReport& a, const CentralReport& b) {
  return memcmp(&a, &b, sizeof(a)) == 0;  // retratos montados a partir de `{}`: sem lixo de padding
}

static void test_fault_starts_and_ends_and_drives_degraded() {
  CentralReport report = armed();
  TEST_ASSERT_TRUE(debug_apply_scenario(&report, "fault", "2", "on"));
  TEST_ASSERT_TRUE(report.zones[1].fault);
  TEST_ASSERT_EQUAL(static_cast<int>(ZoneState::Vigia), static_cast<int>(report.zones[1].state));
  TEST_ASSERT_TRUE(report.degraded);
  TEST_ASSERT_TRUE(debug_apply_scenario(&report, "fault", "2", "off"));
  TEST_ASSERT_FALSE(report.zones[1].fault);
  TEST_ASSERT_FALSE(report.degraded);
}

static void test_isolating_a_faulty_zone_keeps_the_fault() {
  CentralReport report = armed();
  debug_apply_scenario(&report, "fault", "3", "on");
  TEST_ASSERT_TRUE(debug_apply_scenario(&report, "isolate", "3", nullptr));
  TEST_ASSERT_EQUAL(static_cast<int>(ZoneState::Isolada), static_cast<int>(report.zones[2].state));
  TEST_ASSERT_TRUE(report.zones[2].deg);
  TEST_ASSERT_TRUE(report.zones[2].fault);
  TEST_ASSERT_TRUE(report.degraded);
  TEST_ASSERT_TRUE(debug_apply_scenario(&report, "isolate", "3", "off"));
  TEST_ASSERT_EQUAL(static_cast<int>(ZoneState::Vigia), static_cast<int>(report.zones[2].state));
  TEST_ASSERT_TRUE(report.zones[2].fault);  // a falha só sai com `fault 3 off` ou `recover`
  TEST_ASSERT_TRUE(report.degraded);
}

static void test_simultaneous_alarms_on_zones_one_and_two() {
  CentralReport report = armed();
  TEST_ASSERT_TRUE(debug_apply_scenario(&report, "scenario", "simultaneous", nullptr));
  for (uint8_t i = 0; i < 2; ++i) {
    TEST_ASSERT_EQUAL(static_cast<int>(ZoneState::AlNormal),
                      static_cast<int>(report.zones[i].state));
    TEST_ASSERT_TRUE(report.zones[i].al);
  }
  TEST_ASSERT_EQUAL(static_cast<int>(ZoneState::Vigia), static_cast<int>(report.zones[2].state));
  TEST_ASSERT_FALSE(report.degraded);
}

static void test_degraded_alarm_marks_the_zone_and_the_central() {
  CentralReport report = armed();
  TEST_ASSERT_TRUE(debug_apply_scenario(&report, "scenario", "degraded", "4"));
  TEST_ASSERT_EQUAL(static_cast<int>(ZoneState::AlDeg), static_cast<int>(report.zones[3].state));
  TEST_ASSERT_TRUE(report.zones[3].al);
  TEST_ASSERT_TRUE(report.zones[3].deg);
  TEST_ASSERT_TRUE(report.degraded);
}

static void test_recover_follows_the_central_state() {
  CentralReport report = armed();
  debug_apply_scenario(&report, "fault", "1", "on");
  debug_apply_scenario(&report, "isolate", "2", nullptr);
  debug_apply_scenario(&report, "scenario", "degraded", "3");
  TEST_ASSERT_TRUE(debug_apply_scenario(&report, "recover", nullptr, nullptr));
  TEST_ASSERT_TRUE(same(report, armed()));

  CentralReport disarmed{};
  disarmed.central = CentralState::Desarmada;
  debug_set_all_zones(&disarmed, ZoneState::Monitora);
  CentralReport changed = disarmed;
  debug_apply_scenario(&changed, "isolate", "1", nullptr);
  debug_apply_scenario(&changed, "isolate", "1", "off");
  TEST_ASSERT_EQUAL(static_cast<int>(ZoneState::Monitora),
                    static_cast<int>(changed.zones[0].state));
  TEST_ASSERT_TRUE(debug_apply_scenario(&changed, "recover", nullptr, nullptr));
  TEST_ASSERT_TRUE(same(changed, disarmed));
}

static void test_invalid_lines_leave_the_report_untouched() {
  const char* const lines[][3] = {
      {"fault", "0", "on"},       {"fault", "5", "on"},         {"fault", "2", nullptr},
      {"fault", "2", "sim"},      {"fault", nullptr, nullptr},  {"fault", "2x", "on"},
      {"isolate", "9", nullptr},  {"isolate", "1", "talvez"},   {"scenario", nullptr, nullptr},
      {"scenario", "degraded", nullptr}, {"scenario", "degraded", "7"},
      {"scenario", "outro", nullptr}, {"recover", "agora", nullptr},
      // comandos antigos não são cenários: o console os trata em outro ramo
      {"press", "1", nullptr},    {"arm", nullptr, nullptr},    {"degraded", "on", nullptr},
  };
  for (const auto& line : lines) {
    CentralReport report = armed();
    TEST_ASSERT_FALSE_MESSAGE(debug_apply_scenario(&report, line[0], line[1], line[2]), line[0]);
    TEST_ASSERT_TRUE_MESSAGE(same(report, armed()), line[0]);
  }
}

static void test_zone_parser() {
  uint8_t zone = 0;
  TEST_ASSERT_TRUE(debug_parse_zone("4", &zone));
  TEST_ASSERT_EQUAL(4, zone);
  TEST_ASSERT_FALSE(debug_parse_zone(nullptr, &zone));
  TEST_ASSERT_FALSE(debug_parse_zone("", &zone));
  TEST_ASSERT_FALSE(debug_parse_zone("0", &zone));
  TEST_ASSERT_FALSE(debug_parse_zone("-1", &zone));
  TEST_ASSERT_FALSE(debug_parse_zone("3a", &zone));
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_fault_starts_and_ends_and_drives_degraded);
  RUN_TEST(test_isolating_a_faulty_zone_keeps_the_fault);
  RUN_TEST(test_simultaneous_alarms_on_zones_one_and_two);
  RUN_TEST(test_degraded_alarm_marks_the_zone_and_the_central);
  RUN_TEST(test_recover_follows_the_central_state);
  RUN_TEST(test_invalid_lines_leave_the_report_untouched);
  RUN_TEST(test_zone_parser);
  return UNITY_END();
}
