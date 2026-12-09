#!/bin/sh
# Simula todos os testbenches com GHDL e confere que o RTL sintetiza (sem Vivado).
# Uso (dentro de fpga/basys3, em Linux/CI ou no contêiner ghdl/ghdl):  sh sim/run.sh
set -eu
W=$(mktemp -d)
SRC="src/perimeter_pkg.vhd src/sync_debounce.vhd src/hcsr04.vhd src/cond_zona.vhd src/mef_zona.vhd
     src/mef_central.vhd src/uart.vhd src/esp_link.vhd src/esp_supervisor.vhd src/disp_7seg.vhd
     src/painel_local.vhd src/top_basys3.vhd"

echo "== sintese de verificacao (VHDL-93, como no Vivado)"
ghdl -a --std=93c --workdir="$W" $SRC
ghdl --synth --std=93c --workdir="$W" top_basys3 > /dev/null
rm -rf "$W"/*

echo "== testbenches (VHDL-2008)"
ghdl -a --std=08 --workdir="$W" $SRC sim/protocol_vectors_pkg.vhd sim/tb_*.vhd
for tb in tb_hcsr04 tb_mef_zona tb_mef_central tb_esp_supervisor tb_esp_link tb_top_basys3; do
    echo "-- $tb"
    ghdl -e --std=08 --workdir="$W" "$tb"
    ghdl -r --std=08 --workdir="$W" "$tb" --assert-level=error | grep -E "ok:|passaram"
done
rm -rf "$W"
echo "== tudo certo"
