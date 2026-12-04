// Fila de saída com entrega confirmada (FIRMWARE.md §5, RF-14).
//
// Uma mensagem só sai da fila quando o broker confirma o recebimento (PUBACK). Se a conexão
// cai, as mensagens "em voo" voltam a "pendentes" e são reenviadas na reconexão. Reenviar é
// seguro: o backend descarta repetidas pela identidade device:boot:seq.
//
// Memória fixa, sem alocação dinâmica. Cheia: descarta a mais antiga e conta em `dropped`.
// Uso exclusivo da tarefa gateway (sem sincronização interna).
// Módulo puro: testável no PC.
#pragma once

#include <stddef.h>
#include <stdint.h>

#ifndef OUTBOX_CAPACITY
#define OUTBOX_CAPACITY 32
#endif
#ifndef OUTBOX_TOPIC_MAX_BYTES
#define OUTBOX_TOPIC_MAX_BYTES 64
#endif
#ifndef OUTBOX_PAYLOAD_MAX_BYTES
#define OUTBOX_PAYLOAD_MAX_BYTES 384
#endif

// Publica uma mensagem com QoS 1 e devolve o packetId (0 = não foi possível publicar agora).
using EventOutboxPublishFn = uint16_t (*)(const char* topic, const char* payload, size_t length,
                                     void* context);

void event_outbox_init();

// Enfileira uma cópia da mensagem. Devolve false se ela não cabe no slot (tópico/payload grandes).
bool event_outbox_push(const char* topic, const char* payload, size_t length);

// Tenta publicar, em ordem de chegada, até `max_messages` pendentes. Devolve quantas saíram.
size_t event_outbox_flush(EventOutboxPublishFn publish, void* context, size_t max_messages);

// PUBACK recebido: libera a mensagem com esse packetId (ignora ids desconhecidos).
void event_outbox_on_ack(uint16_t packet_id);

// Conexão caiu: tudo que estava em voo volta a ser pendente.
void event_outbox_on_disconnect();

size_t event_outbox_depth();       // pendentes + em voo
uint32_t event_outbox_dropped();   // descartadas por fila cheia desde o boot
