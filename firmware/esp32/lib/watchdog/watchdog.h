// Task Watchdog (RF-13, FIRMWARE.md §8).
//
// Cada tarefa crítica se inscreve e alimenta o watchdog SOMENTE ao concluir uma iteração
// completa do seu laço (progresso verificado). Se uma tarefa travar por mais de
// WDT_TIMEOUT_S, o ESP32 reinicia e o motivo (TASK_WDT) é publicado no próximo `status`.
#pragma once

void watchdog_init();
void watchdog_subscribe_current_task();
void watchdog_feed();
