#include "watchdog.h"

#include <esp_idf_version.h>
#include <esp_log.h>
#include <esp_task_wdt.h>

#include "app_config.h"

[[maybe_unused]] static const char* TAG = "watchdog";

void watchdog_init() {
#if ESP_IDF_VERSION_MAJOR >= 5
  const esp_task_wdt_config_t config = {
      .timeout_ms = WDT_TIMEOUT_S * 1000,
      .idle_core_mask = 0,
      .trigger_panic = true,
  };
  esp_err_t err = esp_task_wdt_reconfigure(&config);
  if (err == ESP_ERR_INVALID_STATE) err = esp_task_wdt_init(&config);
#else
  // No IDF 4.x, chamar init com o TWDT já ativo apenas reconfigura timeout e ação.
  const esp_err_t err = esp_task_wdt_init(WDT_TIMEOUT_S, true);
#endif
  ESP_LOGI(TAG, "init timeout_s=%u panic=1 err=%d", static_cast<unsigned>(WDT_TIMEOUT_S), err);
}

void watchdog_subscribe_current_task() {
  const esp_err_t err = esp_task_wdt_add(nullptr);
  if (err != ESP_OK) ESP_LOGE(TAG, "subscribe failed err=%d", err);
}

void watchdog_feed() { esp_task_wdt_reset(); }
