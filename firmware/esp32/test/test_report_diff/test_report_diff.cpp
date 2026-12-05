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
  TEST_ASSERT_EQUAL(1 + ZONE_COUNT, report_diff_compute(before, after, changes));
  TEST_ASSERT_EQUAL(static_cast<int>(ChangeKind::Central), static_cast<int>(changes[0].kind));
  for (uint8_t i = 1; i <= ZONE_COUNT; ++i) TEST_ASSERT_EQUAL(i, changes[i].zone);
}

static void test_flag_only_changes_produce_no_event() {
  Change changes[REPORT_DIFF_MAX_CHANGES];
  const CentralReport before = armed_and_watching();
  CentralReport after = before;
  after.degraded = true;
  after.zones[0].deg = true;
  after.zones[1].sensor_a = SensorReading::Active;
  TEST_ASSERT_EQUAL(0, report_diff_compute(before, after, changes));
}

static void test_zone_fault_starts_and_ends_with_its_own_change() {  // FT-004
  Change changes[REPORT_DIFF_MAX_CHANGES];
  const CentralReport healthy = armed_and_watching();
  CentralReport faulty = healthy;
  faulty.zones[1].fault = true;
  TEST_ASSERT_EQUAL(1, report_diff_compute(healthy, faulty, changes));
  TEST_ASSERT_EQUAL(static_cast<int>(ChangeKind::Fault), static_cast<int>(changes[0].kind));
  TEST_ASSERT_EQUAL(2, changes[0].zone);
  TEST_ASSERT_TRUE(changes[0].active);
  TEST_ASSERT_EQUAL(1, report_diff_compute(faulty, healthy, changes));
  TEST_ASSERT_FALSE(changes[0].active);
}

static void test_worst_case_fits_the_buffer_in_order() {
  Change changes[REPORT_DIFF_MAX_CHANGES];
  const CentralReport before = armed_and_watching();
  CentralReport after = before;
  after.central = CentralState::Disparo;
  for (ZoneReport& zone : after.zones) {
    zone.state = ZoneState::AlDeg;
    zone.fault = true;
  }
  TEST_ASSERT_EQUAL(REPORT_DIFF_MAX_CHANGES, report_diff_compute(before, after, changes));
  TEST_ASSERT_EQUAL(static_cast<int>(ChangeKind::Central), static_cast<int>(changes[0].kind));
  for (uint8_t zone = 1; zone <= ZONE_COUNT; ++zone) {
    const Change& state = changes[2 * zone - 1];
    const Change& fault = changes[2 * zone];
    TEST_ASSERT_EQUAL(static_cast<int>(ChangeKind::Zone), static_cast<int>(state.kind));
    TEST_ASSERT_EQUAL(static_cast<int>(ChangeKind::Fault), static_cast<int>(fault.kind));
    TEST_ASSERT_EQUAL(zone, state.zone);
    TEST_ASSERT_EQUAL(zone, fault.zone);
  }
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_identical_reports_have_no_changes);
  RUN_TEST(test_single_zone_change);
  RUN_TEST(test_central_comes_first_then_zones_in_order);
  RUN_TEST(test_flag_only_changes_produce_no_event);
  RUN_TEST(test_zone_fault_starts_and_ends_with_its_own_change);
  RUN_TEST(test_worst_case_fits_the_buffer_in_order);
  return UNITY_END();
}
