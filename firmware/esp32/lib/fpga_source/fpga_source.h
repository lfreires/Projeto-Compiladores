// Origem real de eventos: a central na Basys 3, pela UART + GPIOs dedicados (D-027, FT-009).
//
// Recebe o retrato completo (STATE) e o entrega ao gateway sem interpretar (regra R1); repassa
// comandos com etiqueta, confirmação e retransmissão; alterna o HEARTBEAT para o FPGA supervisionar
// a ESP32. Depois de um boot, nada é publicado antes do primeiro retrato do FPGA.
// Compilado somente sem a Debug Source (ambiente `release`).
#pragma once

void fpga_source_start();
