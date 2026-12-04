#include <string.h>
#include <unity.h>

#include "message_assembler.h"

static const char* MSG = "{\"schema\":\"perimeter.cmd/1\",\"type\":\"ARM\"}";

static AssembleResult feed(const char* text, size_t index, size_t length, size_t total) {
  return message_assembler_feed(reinterpret_cast<const uint8_t*>(text + index), length, index,
                                total);
}

void setUp() { message_assembler_reset(); }
void tearDown() {}

static void test_whole_message_in_one_piece() {
  const size_t n = strlen(MSG);
  TEST_ASSERT_EQUAL(static_cast<int>(AssembleResult::Complete),
                    static_cast<int>(feed(MSG, 0, n, n)));
  TEST_ASSERT_EQUAL(n, message_assembler_length());
  TEST_ASSERT_EQUAL_MEMORY(MSG, message_assembler_data(), n);
}

static void test_two_fragments_are_joined() {  // revisão da FT-002: item 2
  const size_t n = strlen(MSG);
  TEST_ASSERT_EQUAL(static_cast<int>(AssembleResult::Incomplete),
                    static_cast<int>(feed(MSG, 0, 10, n)));
  TEST_ASSERT_EQUAL(static_cast<int>(AssembleResult::Complete),
                    static_cast<int>(feed(MSG, 10, n - 10, n)));
  TEST_ASSERT_EQUAL_MEMORY(MSG, message_assembler_data(), n);
}

static void test_out_of_order_fragment_is_rejected() {
  const size_t n = strlen(MSG);
  feed(MSG, 0, 10, n);
  TEST_ASSERT_EQUAL(static_cast<int>(AssembleResult::Rejected),
                    static_cast<int>(feed(MSG, 20, 5, n)));  // pulou os bytes 10..19
}

static void test_fragment_without_start_is_rejected() {
  const size_t n = strlen(MSG);
  TEST_ASSERT_EQUAL(static_cast<int>(AssembleResult::Rejected),
                    static_cast<int>(feed(MSG, 10, n - 10, n)));
}

static void test_oversized_message_is_rejected() {
  static char big[MESSAGE_ASSEMBLER_CAPACITY + 1];
  memset(big, 'x', sizeof(big));
  TEST_ASSERT_EQUAL(static_cast<int>(AssembleResult::Rejected),
                    static_cast<int>(feed(big, 0, 10, sizeof(big))));
}

static void test_new_message_restarts_after_incomplete_one() {
  const size_t n = strlen(MSG);
  feed(MSG, 0, 10, n);  // mensagem anterior nunca terminou
  TEST_ASSERT_EQUAL(static_cast<int>(AssembleResult::Complete),
                    static_cast<int>(feed(MSG, 0, n, n)));
}

static void test_fragment_beyond_total_is_rejected() {
  const size_t n = strlen(MSG);
  feed(MSG, 0, 10, n);
  TEST_ASSERT_EQUAL(static_cast<int>(AssembleResult::Rejected),
                    static_cast<int>(feed(MSG, 10, n, n)));
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_whole_message_in_one_piece);
  RUN_TEST(test_two_fragments_are_joined);
  RUN_TEST(test_out_of_order_fragment_is_rejected);
  RUN_TEST(test_fragment_without_start_is_rejected);
  RUN_TEST(test_oversized_message_is_rejected);
  RUN_TEST(test_new_message_restarts_after_incomplete_one);
  RUN_TEST(test_fragment_beyond_total_is_rejected);
  return UNITY_END();
}
