#include <stdio.h>
#include <string.h>
#include <unity.h>

#include "event_outbox.h"

// Publicador falso: registra a ordem dos envios e devolve packetIds sequenciais.
struct FakeBroker {
  bool online = true;
  uint16_t next_id = 1;
  char sent[64][OUTBOX_PAYLOAD_MAX_BYTES + 1];
  size_t count = 0;
};

static uint16_t fake_publish(const char*, const char* payload, size_t length, void* context) {
  auto* broker = static_cast<FakeBroker*>(context);
  if (!broker->online) return 0;
  memcpy(broker->sent[broker->count], payload, length);
  broker->sent[broker->count][length] = '\0';
  ++broker->count;
  return broker->next_id++;
}

static void push(const char* text) { TEST_ASSERT_TRUE(event_outbox_push("t", text, strlen(text))); }

void setUp() { event_outbox_init(); }
void tearDown() {}

static void test_message_leaves_only_after_ack() {
  FakeBroker broker;
  push("e1");
  TEST_ASSERT_EQUAL(1, event_outbox_flush(fake_publish, &broker, 10));
  TEST_ASSERT_EQUAL(1, event_outbox_depth());  // em voo ainda conta
  event_outbox_on_ack(1);
  TEST_ASSERT_EQUAL(0, event_outbox_depth());
}

static void test_fifo_order() {
  FakeBroker broker;
  push("e1");
  push("e2");
  push("e3");
  event_outbox_flush(fake_publish, &broker, 10);
  TEST_ASSERT_EQUAL_STRING("e1", broker.sent[0]);
  TEST_ASSERT_EQUAL_STRING("e3", broker.sent[2]);
}

static void test_offline_keeps_messages_pending() {  // CA-8: fila sem rede
  FakeBroker broker;
  broker.online = false;
  push("e1");
  TEST_ASSERT_EQUAL(0, event_outbox_flush(fake_publish, &broker, 10));
  TEST_ASSERT_EQUAL(1, event_outbox_depth());
  broker.online = true;
  TEST_ASSERT_EQUAL(1, event_outbox_flush(fake_publish, &broker, 10));
}

static void test_disconnect_requeues_in_flight_for_resend() {
  FakeBroker broker;
  push("e1");
  event_outbox_flush(fake_publish, &broker, 10);  // em voo, sem PUBACK
  event_outbox_on_disconnect();
  TEST_ASSERT_EQUAL(1, event_outbox_flush(fake_publish, &broker, 10));
  TEST_ASSERT_EQUAL(2, broker.count);  // reenviada
  event_outbox_on_ack(1);                    // ack atrasado da conexão antiga: ignorado
  TEST_ASSERT_EQUAL(1, event_outbox_depth());
  event_outbox_on_ack(2);
  TEST_ASSERT_EQUAL(0, event_outbox_depth());
}

static void test_full_queue_drops_oldest_and_counts() {
  FakeBroker broker;
  char text[8];
  for (int i = 0; i < OUTBOX_CAPACITY + 2; ++i) {
    snprintf(text, sizeof(text), "e%d", i);
    push(text);
  }
  TEST_ASSERT_EQUAL(OUTBOX_CAPACITY, event_outbox_depth());
  TEST_ASSERT_EQUAL(2, event_outbox_dropped());
  event_outbox_flush(fake_publish, &broker, 1);
  TEST_ASSERT_EQUAL_STRING("e2", broker.sent[0]);  // e0 e e1 foram descartadas
}

static void test_flush_respects_limit() {
  FakeBroker broker;
  push("e1");
  push("e2");
  TEST_ASSERT_EQUAL(1, event_outbox_flush(fake_publish, &broker, 1));
  TEST_ASSERT_EQUAL(1, broker.count);
}

static void test_oversized_message_is_rejected() {
  static char big[OUTBOX_PAYLOAD_MAX_BYTES + 1];
  memset(big, 'x', sizeof(big));
  TEST_ASSERT_FALSE(event_outbox_push("t", big, sizeof(big)));
  TEST_ASSERT_EQUAL(0, event_outbox_depth());
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_message_leaves_only_after_ack);
  RUN_TEST(test_fifo_order);
  RUN_TEST(test_offline_keeps_messages_pending);
  RUN_TEST(test_disconnect_requeues_in_flight_for_resend);
  RUN_TEST(test_full_queue_drops_oldest_and_counts);
  RUN_TEST(test_flush_respects_limit);
  RUN_TEST(test_oversized_message_is_rejected);
  return UNITY_END();
}
