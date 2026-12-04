// Origem de eventos artificiais para desenvolvimento e demonstração (RF-15, FT-001).
//
// Botões físicos e console serial injetam RETRATOS PRONTOS (fixtures) da central. Nada aqui
// reproduz MEFs, temporizações ou correlação de sensores do FPGA (regra R1): cada comando
// apenas diz "a central reportaria isto". Tudo sai com origin=debug e test=true.
// Compilado somente no ambiente `debug` (símbolo DEBUG_SOURCE).
#pragma once

void debug_source_start();
