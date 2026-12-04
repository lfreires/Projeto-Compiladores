#include "event_outbox.h"

#include <string.h>

namespace {

enum class SlotState : uint8_t { Free, Pending, InFlight };

struct Slot {
  SlotState state;
  uint32_t order;  // ordem de chegada: menor = mais antiga
  uint16_t packet_id;
  uint16_t length;
  char topic[OUTBOX_TOPIC_MAX_BYTES];
  char payload[OUTBOX_PAYLOAD_MAX_BYTES];
};

Slot slots[OUTBOX_CAPACITY];
uint32_t next_order = 0;
uint32_t dropped = 0;

Slot* oldest_used() {
  Slot* oldest = nullptr;
  for (Slot& slot : slots) {
    if (slot.state != SlotState::Free && (oldest == nullptr || slot.order < oldest->order)) {
      oldest = &slot;
    }
  }
  return oldest;
}

Slot* oldest_pending() {
  Slot* oldest = nullptr;
  for (Slot& slot : slots) {
    if (slot.state == SlotState::Pending && (oldest == nullptr || slot.order < oldest->order)) {
      oldest = &slot;
    }
  }
  return oldest;
}

Slot* free_slot() {
  for (Slot& slot : slots) {
    if (slot.state == SlotState::Free) return &slot;
  }
  return nullptr;
}

}  // namespace

void event_outbox_init() {
  memset(slots, 0, sizeof(slots));
  next_order = 0;
  dropped = 0;
}

bool event_outbox_push(const char* topic, const char* payload, size_t length) {
  if (strlen(topic) >= OUTBOX_TOPIC_MAX_BYTES || length > OUTBOX_PAYLOAD_MAX_BYTES) return false;

  Slot* slot = free_slot();
  if (slot == nullptr) {
    // Cheia: perder a mais antiga é preferível a perder a mais recente (estado atual).
    slot = oldest_used();
    ++dropped;
  }
  slot->state = SlotState::Pending;
  slot->order = next_order++;
  slot->packet_id = 0;
  slot->length = static_cast<uint16_t>(length);
  strncpy(slot->topic, topic, OUTBOX_TOPIC_MAX_BYTES);
  memcpy(slot->payload, payload, length);
  return true;
}

size_t event_outbox_flush(EventOutboxPublishFn publish, void* context, size_t max_messages) {
  size_t sent = 0;
  while (sent < max_messages) {
    Slot* slot = oldest_pending();
    if (slot == nullptr) break;
    const uint16_t packet_id = publish(slot->topic, slot->payload, slot->length, context);
    if (packet_id == 0) break;  // cliente ocupado ou desconectado: tenta na próxima iteração
    slot->state = SlotState::InFlight;
    slot->packet_id = packet_id;
    ++sent;
  }
  return sent;
}

void event_outbox_on_ack(uint16_t packet_id) {
  for (Slot& slot : slots) {
    if (slot.state == SlotState::InFlight && slot.packet_id == packet_id) {
      slot.state = SlotState::Free;
      return;
    }
  }
}

void event_outbox_on_disconnect() {
  for (Slot& slot : slots) {
    if (slot.state == SlotState::InFlight) {
      slot.state = SlotState::Pending;
      slot.packet_id = 0;
    }
  }
}

size_t event_outbox_depth() {
  size_t depth = 0;
  for (const Slot& slot : slots) {
    if (slot.state != SlotState::Free) ++depth;
  }
  return depth;
}

uint32_t event_outbox_dropped() { return dropped; }
