# Grava fpga/basys3/build/central_perimetral.bit na Basys 3 ligada pela USB (Vivado 2018.2).
#   vivado -mode batch -source fpga/basys3/scripts/program.tcl
# A gravacao fica na memoria da FPGA (some ao desligar a placa).

set bit "[file dirname [file dirname [file join [pwd] [info script]]]]/build/central_perimetral.bit"
if {![file exists $bit]} { error "Bitstream nao encontrado: rode build.tcl antes ($bit)" }

open_hw
connect_hw_server
open_hw_target
set device [lindex [get_hw_devices xc7a35t*] 0]
current_hw_device $device
set_property PROGRAM.FILE $bit $device
program_hw_devices $device
puts "Basys 3 gravada com $bit"
close_hw
