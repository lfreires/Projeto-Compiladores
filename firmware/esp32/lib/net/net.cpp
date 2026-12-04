#include "net.h"

#include <WiFi.h>
#include <esp_log.h>
#include <espMqttClient.h>

#include "app_config.h"
#include "device_info.h"
#include "message_assembler.h"

[[maybe_unused]] static const char* TAG = "net";

namespace {

// Expõe os prazos do socket TLS, que a biblioteca não permite configurar diretamente.
class GatewayMqttClient : public espMqttClientSecure {
 public:
  GatewayMqttClient() : espMqttClientSecure(espMqttClientTypes::UseInternalTask::NO) {}
  void set_connect_timeouts(uint32_t tcp_s, uint32_t handshake_s) {
    _client.client.setTimeout(tcp_s);
    _client.client.setHandshakeTimeout(handshake_s);
  }
};

// O cliente roda dentro da tarefa gateway (loop() chamado em net_service), não numa tarefa própria.
GatewayMqttClient mqtt;
NetCallbacks callbacks{};

// Espera progressiva: dobra a cada falha até o máximo; volta ao início no sucesso.
struct Backoff {
  uint32_t delay_ms = BACKOFF_INITIAL_MS;
  uint32_t next_attempt_ms = 0;

  bool due(uint32_t now) const { return static_cast<int32_t>(now - next_attempt_ms) >= 0; }
  void failed(uint32_t now) {
    next_attempt_ms = now + delay_ms;
    delay_ms = delay_ms * 2 > BACKOFF_MAX_MS ? BACKOFF_MAX_MS : delay_ms * 2;
  }
  void reset() { delay_ms = BACKOFF_INITIAL_MS; }
};

Backoff wifi_backoff;
Backoff mqtt_backoff;
bool wifi_was_connected = false;
bool mqtt_connecting = false;
bool purge_client_queue = false;
bool subscribe_pending = false;  // assinar `cmd` fora do callback, após a conexão
uint32_t sessions = 0;

void on_mqtt_connected(bool /*session_present*/) {
  mqtt_connecting = false;
  mqtt_backoff.reset();
  ++sessions;
  subscribe_pending = true;
  ESP_LOGI(TAG, "mqtt connected sessions=%lu", static_cast<unsigned long>(sessions));
  if (callbacks.on_connected) callbacks.on_connected();
}

void on_mqtt_disconnected(espMqttClientTypes::DisconnectReason reason) {
  mqtt_connecting = false;
  mqtt_backoff.failed(millis());
  // A biblioteca guarda cópias próprias das publicações QoS 1 para reenviar; quem reenvia
  // aqui é a outbox (memória fixa e observável). As cópias são descartadas fora do callback.
  purge_client_queue = true;
  ESP_LOGW(TAG, "mqtt disconnected reason=%u retry_in_ms=%lu", static_cast<unsigned>(reason),
           static_cast<unsigned long>(mqtt_backoff.delay_ms));
  if (callbacks.on_disconnected) callbacks.on_disconnected();
}

void on_mqtt_message(const espMqttClientTypes::MessageProperties& /*properties*/,
                     const char* topic, const uint8_t* payload, size_t length, size_t index,
                     size_t total) {
  // A biblioteca pode entregar o payload em fragmentos: só repassa a mensagem completa.
  switch (message_assembler_feed(payload, length, index, total)) {
    case AssembleResult::Incomplete:
      return;
    case AssembleResult::Rejected:
      ESP_LOGW(TAG, "message discarded topic=%s total=%u (too big or out of order)", topic,
               static_cast<unsigned>(total));
      return;
    case AssembleResult::Complete:
      if (callbacks.on_command) {
        callbacks.on_command(message_assembler_data(), message_assembler_length());
      }
      return;
  }
}

void on_mqtt_published(uint16_t packet_id) {
  if (callbacks.on_ack) callbacks.on_ack(packet_id);
}

void service_wifi(uint32_t now) {
  const bool connected = WiFi.status() == WL_CONNECTED;
  if (connected && !wifi_was_connected) {
    ESP_LOGI(TAG, "wifi connected ip=%s rssi=%d", WiFi.localIP().toString().c_str(), WiFi.RSSI());
    wifi_backoff.reset();
    clock_start();
  } else if (!connected && wifi_was_connected) {
    ESP_LOGW(TAG, "wifi lost");
  }
  wifi_was_connected = connected;

  if (!connected && wifi_backoff.due(now)) {
    ESP_LOGI(TAG, "wifi connecting ssid=%s", WIFI_SSID);
    WiFi.disconnect();
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    // A associação leva alguns segundos: só desiste depois do prazo + a espera progressiva.
    wifi_backoff.failed(now);
    wifi_backoff.next_attempt_ms += WIFI_ATTEMPT_TIMEOUT_MS;
  }
}

void service_mqtt(uint32_t now) {
  if (purge_client_queue) {
    mqtt.clearQueue(true);
    purge_client_queue = false;
  }
  if (wifi_was_connected && !mqtt.connected() && !mqtt_connecting && mqtt_backoff.due(now)) {
    ESP_LOGI(TAG, "mqtt connecting host=%s port=%d", MQTT_HOST, MQTT_PORT);
    mqtt_connecting = mqtt.connect();
    if (!mqtt_connecting) mqtt_backoff.failed(now);
  }
  mqtt.loop();
  if (subscribe_pending && mqtt.connected() && mqtt.subscribe(TOPIC_CMD, 1) != 0) {
    subscribe_pending = false;
    ESP_LOGI(TAG, "subscribed topic=%s", TOPIC_CMD);
  }
}

}  // namespace

void net_init(const NetCallbacks& cb, const char* will_payload) {
  callbacks = cb;
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(false);  // a reconexão é feita aqui, com espera progressiva

  mqtt.set_connect_timeouts(TCP_CONNECT_TIMEOUT_S, TLS_HANDSHAKE_TIMEOUT_S);
  mqtt.setCACert(MQTT_CA_CERT)
      .setServer(MQTT_HOST, MQTT_PORT)
      .setCredentials(DEVICE_ID, MQTT_PASSWORD)
      .setClientId(DEVICE_ID)
      .setKeepAlive(MQTT_KEEPALIVE_S)
      .setCleanSession(true)
      .setWill(TOPIC_STATUS, 1, true, will_payload)
      .onConnect(on_mqtt_connected)
      .onDisconnect(on_mqtt_disconnected)
      .onPublish(on_mqtt_published)
      .onMessage(on_mqtt_message);
}

void net_service() {
  const uint32_t now = millis();
  service_wifi(now);
  service_mqtt(now);
}

bool net_is_connected() { return mqtt.connected(); }

uint16_t net_publish(const char* topic, const char* payload, size_t length, uint8_t qos,
                     bool retain) {
  if (!mqtt.connected()) return 0;
  return mqtt.publish(topic, qos, retain, reinterpret_cast<const uint8_t*>(payload), length);
}

uint32_t net_reconnect_count() { return sessions > 0 ? sessions - 1 : 0; }

int8_t net_rssi() { return wifi_was_connected ? static_cast<int8_t>(WiFi.RSSI()) : -127; }
