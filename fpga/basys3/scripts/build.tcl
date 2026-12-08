# Cria o projeto Vivado da central perimetral e gera o bitstream. Vivado 2018.2.
#
# Na raiz do repositorio (ou com tools/fpga_build.ps1):
#   vivado -mode batch -source fpga/basys3/scripts/build.tcl                    Block Design (padrao)
#   vivado -mode batch -source fpga/basys3/scripts/build.tcl -tclargs vhdl      top em VHDL puro
#   vivado -mode batch -source fpga/basys3/scripts/build.tcl -tclargs projeto   so cria projeto + BD
#
# Saidas em fpga/basys3/build/ (fora do Git): projeto Vivado, central_perimetral.bit e relatorios.

set mode [expr {[llength $argv] ? [lindex $argv 0] : "bd"}]
# Sem `file normalize`: ele desfaz a juncao sem espaco criada pelo fpga_build.ps1, e o Vivado
# separa caminhos com espaco. Caminhos unicos vao sempre dentro de [list ...].
set here [file dirname [file join [pwd] [info script]]]
set root [file dirname $here]
set out  "$root/build"
file mkdir $out

create_project central_perimetral "$out/vivado" -part xc7a35tcpg236-1 -force
set_property target_language VHDL [current_project]

# Fontes sintetizaveis (VHDL-93), restricoes e testbenches (VHDL-2008, so simulacao).
# No modo Block Design o top_basys3.vhd (mesmas ligacoes, em texto) fica so na simulacao: no
# projeto ele confundiria o Vivado ao resolver os blocos (cond_zona com parametros diferentes).
set top_vhd "$root/src/top_basys3.vhd"
set rtl {}
foreach f [glob "$root/src/*.vhd"] {
    if {$mode eq "vhdl" || [file tail $f] ne "top_basys3.vhd"} { lappend rtl $f }
}
add_files $rtl
add_files -fileset constrs_1 [list "$root/constraints/basys3.xdc"]
add_files -fileset sim_1 [glob "$root/sim/*.vhd"]
if {$mode ne "vhdl"} { add_files -fileset sim_1 [list $top_vhd] }
set_property file_type {VHDL 2008} [get_files -of_objects [get_filesets sim_1] -filter {FILE_TYPE == VHDL}]
set_property top tb_top_basys3 [get_filesets sim_1]

if {$mode eq "vhdl"} {
    set_property top top_basys3 [current_fileset]
} else {
    source "$here/create_bd.tcl"
    set wrapper [make_wrapper -files [get_files central_perimetral.bd] -top]
    add_files -norecurse [list $wrapper]
    set_property top central_perimetral_wrapper [current_fileset]
}
update_compile_order -fileset sources_1

if {$mode eq "projeto"} {
    puts "Projeto criado em $out/vivado (abra central_perimetral.xpr no Vivado)."
    return
}

launch_runs synth_1 -jobs 4
wait_on_run synth_1
if {[get_property PROGRESS [get_runs synth_1]] ne "100%"} { error "sintese falhou (veja $out/vivado)" }

launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1
if {[get_property PROGRESS [get_runs impl_1]] ne "100%"} { error "implementacao falhou (veja $out/vivado)" }

open_run impl_1
report_utilization    -file "$out/utilizacao.txt"
report_timing_summary -file "$out/timing.txt"
file copy -force [lindex [glob "$out/vivado/central_perimetral.runs/impl_1/*.bit"] 0] \
    "$out/central_perimetral.bit"
puts "Bitstream: $out/central_perimetral.bit"
