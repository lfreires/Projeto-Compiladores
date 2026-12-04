// Conectividade: Wi-Fi e sessão MQTT sobre TLS (FIRMWARE.md §7).
//
// Não bloqueia: `net_service()` é chamado a cada iteração da tarefa gateway e avança as
// máquinas de reconexão com espera progressiva (1 s, 2 s, 4 s... até 30 s). Os callbacks
// rodam dentro de `net_service()`, portanto na própria tarefa gateway (sem concorrência).
#pragma once

#include <stddef.h>
#include <stdint.h>

struct NetCallbacks {
  void (*on_connected)();     // sessão MQTT estabelecida
  void (*on_disconnected)();  // sessão MQTT perdida
  void (*on_ack)(uint16_t packet_id);  // PUBACK recebido
  void (*on_command)(const char* payload, size_t length);  // mensagem no tópico cmd
};

// `will_payload` é o LWT (status offline) que o broker publica se a conexão cair.
void net_init(const NetCallbacks& callbacks, const char* will_payload);

void net_service();

bool net_is_connected();

// Publica com QoS 1 (ou 0). Devolve o packetId, ou 0 se não foi possível agora.
uint16_t net_publish(const char* topic, const char* payload, size_t length, uint8_t qos,
                     bool retain);

uint32_t net_reconnect_count();  // sessões MQTT estabelecidas desde o boot, menos a primeira
int8_t net_rssi();
