#include "device_info.h"

#include <Preferences.h>
#include <esp_log.h>
#include <esp_system.h>
#include <esp_timer.h>
#include <sys/time.h>
#include <time.h>

#include "app_config.h"

[[maybe_unused]] static const char* TAG = "device_info";
static const char* NVS_NAMESPACE = "gateway";
static const char* NVS_KEY_BOOT_ID = "boot_id";

static uint32_t boot_id = 0;
static const char* reset_reason = "UNKNOWN";
static bool clock_started = false;

static const char* reset_reason_name(esp_reset_reason_t reason) {
  switch (reason) {
    case ESP_RST_POWERON: return "POWERON";
    case ESP_RST_EXT: return "EXTERNAL";
    case ESP_RST_SW: return "SOFTWARE";
    case ESP_RST_PANIC: return "PANIC";
    case ESP_RST_INT_WDT: return "INT_WDT";
    case ESP_RST_TASK_WDT: return "TASK_WDT";
    case ESP_RST_WDT: return "WDT";
    case ESP_RST_DEEPSLEEP: return "DEEPSLEEP";
    case ESP_RST_BROWNOUT: return "BROWNOUT";
    case ESP_RST_SDIO: return "SDIO";
    default: return "UNKNOWN";
  }
}

void device_info_init() {
  Preferences prefs;
  prefs.begin(NVS_NAMESPACE, false);
  boot_id = prefs.getULong(NVS_KEY_BOOT_ID, 0) + 1;
  prefs.putULong(NVS_KEY_BOOT_ID, boot_id);
  prefs.end();

  reset_reason = reset_reason_name(esp_reset_reason());
  ESP_LOGI(TAG, "boot boot_id=%lu reset_reason=%s fw=%s", static_cast<unsigned long>(boot_id),
           reset_reason, FW_VERSION);
}

uint32_t device_info_boot_id() { return boot_id; }

const char* device_info_reset_reason() { return reset_reason; }

uint64_t device_info_uptime_ms() { return static_cast<uint64_t>(esp_timer_get_time() / 1000); }

void clock_start() {
  if (clock_started) return;
  configTime(0, 0, NTP_SERVER_1, NTP_SERVER_2);  // UTC; o fuso é aplicado só na exibição
  clock_started = true;
  ESP_LOGI(TAG, "sntp started");
}

bool clock_now_epoch_ms(int64_t* out_ms) {
  struct timeval now;
  gettimeofday(&now, nullptr);
  if (now.tv_sec < CLOCK_VALID_AFTER_EPOCH_S) return false;
  *out_ms = static_cast<int64_t>(now.tv_sec) * 1000 + now.tv_usec / 1000;
  return true;
}

bool clock_now_iso(char out[ISO_TIMESTAMP_BYTES]) {
  struct timeval now;
  gettimeofday(&now, nullptr);
  if (now.tv_sec < CLOCK_VALID_AFTER_EPOCH_S) return false;

  struct tm utc;
  gmtime_r(&now.tv_sec, &utc);
  const size_t length = strftime(out, ISO_TIMESTAMP_BYTES, "%Y-%m-%dT%H:%M:%S", &utc);
  snprintf(out + length, ISO_TIMESTAMP_BYTES - length, ".%03ldZ",
           static_cast<long>(now.tv_usec / 1000));
  return true;
}
