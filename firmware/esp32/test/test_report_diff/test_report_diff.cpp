#include <unity.h>

#include "report_diff.h"

void setUp() {}
void tearDown() {}

static CentralReport armed_and_watching() {
  CentralReport report{};
  report.central = CentralState::Armada;
  for (ZoneReport& zone : report.zones) zone.state = ZoneState::Vigia;
  return report;
}

static void test_identical_reports_have_no_changes() {
  Change changes[REPORT_DIFF_MAX_CHANGES];
  const CentralReport report = armed_and_watching();
  TEST_ASSERT_EQUAL(0, report_diff_compute(report, report, changes));
}

static void test_single_zone_change() {
  Change changes[REPORT_DIFF_MAX_CHANGES];
  const CentralReport before = armed_and_watching();
  CentralReport after = before;
  after.zones[2].state = ZoneState::Confirma;
  TEST_ASSERT_EQUAL(1, report_diff_compute(before, after, changes));
  TEST_ASSERT_EQUAL(static_cast<int>(ChangeKind::Zone), static_cast<int>(changes[0].kind));
  TEST_ASSERT_EQUAL(3, changes[0].zone);
}

static void test_central_comes_first_then_zones_in_order() {
  Change changes[REPORT_DIFF_MAX_CHANGES];
  const CentralReport before = armed_and_watching();
  CentralReport after = before;
  after.central = CentralState::Desarmada;
  for (ZoneReport& zone : after.zones) zone.state = ZoneState::Monitora;
  TEST_ASSERT_EQUAL(REPORT_DIFF_MAX_CHANGES, report_diff_compute(before, after, changes));
  TEST_ASSERT_EQUAL(static_cast<int>(ChangeKind::Central), static_cast<int>(changes[0].kind));
  for (uint8_t i = 1; i < REPORT_DIFF_MAX_CHANGES; ++i) TEST_ASSERT_EQUAL(i, changes[i].zone);
}

static void test_flag_only_changes_produce_no_event() {
  Change changes[REPORT_DIFF_MAX_CHANGES];
  const CentralReport before = armed_and_watching();
  CentralReport after = before;
  after.degraded = true;
  after.zones[0].fault = true;
  after.zones[1].sensor_a = SensorReading::Active;
  TEST_ASSERT_EQUAL(0, report_diff_compute(before, after, changes));
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_identical_reports_have_no_changes);
  RUN_TEST(test_single_zone_change);
  RUN_TEST(test_central_comes_first_then_zones_in_order);
  RUN_TEST(test_flag_only_changes_produce_no_event);
  return UNITY_END();
}
