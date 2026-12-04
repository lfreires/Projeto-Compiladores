#include "event_source.h"

#include <esp_log.h>
#include <freertos/queue.h>

#include "app_config.h"

[[maybe_unused]] static const char* TAG = "event_source";
static QueueHandle_t report_queue = nullptr;

bool event_source_init() {
  report_queue = xQueueCreate(REPORT_QUEUE_LENGTH, sizeof(SourceReport));
  if (report_queue == nullptr) ESP_LOGE(TAG, "queue create failed");
  return report_queue != nullptr;
}

bool event_source_publish(const SourceReport& report, TickType_t wait) {
  const bool queued = xQueueSend(report_queue, &report, wait) == pdTRUE;
  if (!queued) ESP_LOGW(TAG, "queue full reason=%s", report.reason);
  return queued;
}

bool event_source_receive(SourceReport* report, TickType_t wait) {
  return xQueueReceive(report_queue, report, wait) == pdTRUE;
}
