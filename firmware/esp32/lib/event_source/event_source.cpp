#include "event_source.h"

#include <esp_log.h>
#include <freertos/queue.h>

#include "app_config.h"

[[maybe_unused]] static const char* TAG = "event_source";
static QueueHandle_t report_queue = nullptr;
static QueueHandle_t command_queue = nullptr;
static QueueHandle_t result_queue = nullptr;

bool event_source_init() {
  report_queue = xQueueCreate(REPORT_QUEUE_LENGTH, sizeof(SourceReport));
  command_queue = xQueueCreate(COMMAND_QUEUE_LENGTH, sizeof(CommandRequest));
  result_queue = xQueueCreate(COMMAND_QUEUE_LENGTH, sizeof(CommandResult));
  const bool ok = report_queue != nullptr && command_queue != nullptr && result_queue != nullptr;
  if (!ok) ESP_LOGE(TAG, "queue create failed");
  return ok;
}

bool event_source_publish(const SourceReport& report, TickType_t wait) {
  const bool queued = xQueueSend(report_queue, &report, wait) == pdTRUE;
  if (!queued) ESP_LOGW(TAG, "queue full reason=%s", report.reason);
  return queued;
}

bool event_source_receive(SourceReport* report, TickType_t wait) {
  return xQueueReceive(report_queue, report, wait) == pdTRUE;
}

bool event_source_submit_command(const CommandRequest& request) {
  return xQueueSend(command_queue, &request, 0) == pdTRUE;
}

bool event_source_receive_command(CommandRequest* request, TickType_t wait) {
  return xQueueReceive(command_queue, request, wait) == pdTRUE;
}

bool event_source_publish_result(const CommandResult& result, TickType_t wait) {
  return xQueueSend(result_queue, &result, wait) == pdTRUE;
}

bool event_source_receive_result(CommandResult* result, TickType_t wait) {
  return xQueueReceive(result_queue, result, wait) == pdTRUE;
}
