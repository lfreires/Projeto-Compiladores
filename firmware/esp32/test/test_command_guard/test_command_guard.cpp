#include <stdio.h>
#include <string.h>
#include <unity.h>

#include "command_guard.h"

static constexpr int64_t NOW_MS = 1796356800000LL;  // 2026-12-04T00:00:00Z

static DecodedCommand command(const char* cmd_id, int64_t expires_at_ms) {
  DecodedCommand c{};
  strncpy(c.cmd_id, cmd_id, CMD_ID_LEN);
  c.type = CommandType::Arm;
  c.expires_at_ms = expires_at_ms;
  return c;
}

static const char* ID_A = "6f1c2b9e-3d4a-4b8e-9a51-2c7d8e9f0a12";
static const char* ID_B = "3b9f1c2e-7a4d-4e51-9c0a-5f6e7d8c9b10";

void setUp() { command_guard_init(); }
void tearDown() {}

static void test_valid_command_is_forwarded() {
  const GuardVerdict v = command_guard_check(command(ID_A, NOW_MS + 15000), true, NOW_MS);
  TEST_ASSERT_EQUAL(static_cast<int>(CommandOutcome::Forwarded), static_cast<int>(v.outcome));
  TEST_ASSERT_NULL(v.reason);
}

static void test_expired_command_is_not_forwarded() {  // CA-7
  const GuardVerdict v = command_guard_check(command(ID_A, NOW_MS - 1), true, NOW_MS);
  TEST_ASSERT_EQUAL(static_cast<int>(CommandOutcome::Expired), static_cast<int>(v.outcome));
  TEST_ASSERT_EQUAL_STRING("expired", v.reason);
}

static void test_expiry_boundary_is_expired() {
  const GuardVerdict v = command_guard_check(command(ID_A, NOW_MS), true, NOW_MS);
  TEST_ASSERT_EQUAL(static_cast<int>(CommandOutcome::Expired), static_cast<int>(v.outcome));
}

static void test_without_clock_is_invalid_and_not_remembered() {  // CA-8, D-016
  GuardVerdict v = command_guard_check(command(ID_A, NOW_MS + 15000), false, 0);
  TEST_ASSERT_EQUAL(static_cast<int>(CommandOutcome::Invalid), static_cast<int>(v.outcome));
  TEST_ASSERT_EQUAL_STRING("clock_not_synced", v.reason);
  // Não foi memorizado: depois de sincronizar, o mesmo comando ainda pode ser avaliado.
  v = command_guard_check(command(ID_A, NOW_MS + 15000), true, NOW_MS);
  TEST_ASSERT_EQUAL(static_cast<int>(CommandOutcome::Forwarded), static_cast<int>(v.outcome));
}

static void test_repeated_cmd_id_is_duplicate() {  // CA-6
  command_guard_check(command(ID_A, NOW_MS + 15000), true, NOW_MS);
  const GuardVerdict v = command_guard_check(command(ID_A, NOW_MS + 15000), true, NOW_MS);
  TEST_ASSERT_EQUAL(static_cast<int>(CommandOutcome::Duplicate), static_cast<int>(v.outcome));
  TEST_ASSERT_EQUAL_STRING("duplicate", v.reason);
}

static void test_expired_command_is_also_remembered() {
  command_guard_check(command(ID_A, NOW_MS - 1), true, NOW_MS);
  const GuardVerdict v = command_guard_check(command(ID_A, NOW_MS + 15000), true, NOW_MS);
  TEST_ASSERT_EQUAL(static_cast<int>(CommandOutcome::Duplicate), static_cast<int>(v.outcome));
}

static void test_history_is_bounded_and_forgets_oldest() {
  char id[CMD_ID_LEN + 1];
  command_guard_check(command(ID_B, NOW_MS + 15000), true, NOW_MS);
  for (int i = 0; i < COMMAND_GUARD_HISTORY; ++i) {
    snprintf(id, sizeof(id), "00000000-0000-4000-8000-%012d", i);
    command_guard_check(command(id, NOW_MS + 15000), true, NOW_MS);
  }
  const GuardVerdict v = command_guard_check(command(ID_B, NOW_MS + 15000), true, NOW_MS);
  TEST_ASSERT_EQUAL(static_cast<int>(CommandOutcome::Forwarded), static_cast<int>(v.outcome));
}

static void test_same_uuid_in_other_case_is_duplicate() {  // revisão da FT-002: item 5
  command_guard_check(command(ID_A, NOW_MS + 15000), true, NOW_MS);
  const GuardVerdict v =
      command_guard_check(command("6F1C2B9E-3D4A-4B8E-9A51-2C7D8E9F0A12", NOW_MS + 15000), true,
                          NOW_MS);
  TEST_ASSERT_EQUAL(static_cast<int>(CommandOutcome::Duplicate), static_cast<int>(v.outcome));
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_same_uuid_in_other_case_is_duplicate);
  RUN_TEST(test_valid_command_is_forwarded);
  RUN_TEST(test_expired_command_is_not_forwarded);
  RUN_TEST(test_expiry_boundary_is_expired);
  RUN_TEST(test_without_clock_is_invalid_and_not_remembered);
  RUN_TEST(test_repeated_cmd_id_is_duplicate);
  RUN_TEST(test_expired_command_is_also_remembered);
  RUN_TEST(test_history_is_bounded_and_forgets_oldest);
  return UNITY_END();
}
