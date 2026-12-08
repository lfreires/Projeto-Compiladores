#include "report_diff.h"

size_t report_diff_compute(const CentralReport& before, const CentralReport& after,
                           Change out[REPORT_DIFF_MAX_CHANGES]) {
  size_t count = 0;
  if (before.central != after.central) {
    out[count++] = {ChangeKind::Central, 0, false};
  }
  for (uint8_t i = 0; i < ZONE_COUNT; ++i) {
    const uint8_t zone = static_cast<uint8_t>(i + 1);
    if (before.zones[i].state != after.zones[i].state) {
      out[count++] = {ChangeKind::Zone, zone, false};
    }
    if (before.zones[i].fault != after.zones[i].fault) {
      out[count++] = {ChangeKind::Fault, zone, after.zones[i].fault};
    }
  }
  return count;
}
