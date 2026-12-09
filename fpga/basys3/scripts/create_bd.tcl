# Block Design "central_perimetral": os modulos VHDL de src/ como blocos (module reference) e os
# barramentos das 4 zonas montados com o IP Concat. Mesmas ligacoes do top_basys3.vhd (que serve
# a simulacao). Chamado por build.tcl, com o projeto ja aberto e os fontes adicionados.
# Vivado 2018.2.

set bd central_perimetral
create_bd_design $bd

# --- auxiliares ---------------------------------------------------------------------------------
# Porta externa (mesmo nome do XDC). width > 1 cria um barramento [width-1:0].
proc port {dir name {width 1}} {
    if {$width > 1} {
        create_bd_port -dir $dir -from [expr {$width - 1}] -to 0 $name
    } else {
        create_bd_port -dir $dir $name
    }
}
# Bloco de um modulo VHDL, com generics opcionais (ex.: {CONFIG.A_HOLD_MS 150}).
proc block {name entity {generics {}}} {
    set cell [create_bd_cell -type module -reference $entity $name]
    if {[llength $generics]} { set_property -dict $generics $cell }
}
# Barramento: junta sinais de mesma largura (primeiro item = bits menos significativos).
proc bus {name width count} {
    set cell [create_bd_cell -type ip -vlnv xilinx.com:ip:xlconcat:2.1 $name]
    set cfg [list CONFIG.NUM_PORTS $count]
    for {set i 0} {$i < $count} {incr i} { lappend cfg CONFIG.IN${i}_WIDTH $width }
    set_property -dict $cfg $cell
}
# Liga pinos ("bloco/pino") e portas externas ("nome") numa mesma rede.
proc wire {args} {
    set objs {}
    foreach item $args {
        if {[string first / $item] >= 0} { lappend objs [get_bd_pins $item] } else { lappend objs [get_bd_ports $item] }
    }
    connect_bd_net {*}$objs
}

# --- portas externas ----------------------------------------------------------------------------
create_bd_port -dir I -type clk clk
set_property CONFIG.FREQ_HZ 100000000 [get_bd_ports clk]
foreach p {btnC btnU btnL btnR} { port I $p }
port I sw 16
port O led 16
port O seg 7
port O dp
port O an 4
foreach p {z1_pir z1_opt z1_falha z2_reed z2_echo z2_falha z3_vib z3_ir z3_falha
           z4_mic z4_cap z4_falha esp_rx esp_hb} { port I $p }
foreach p {z2_trig esp_tx esp_deg esp_rst sirene estrobo nevoa} { port O $p }

# --- blocos -------------------------------------------------------------------------------------
block painel  painel_local
block hcsr    hcsr04
block cond_z1 cond_zona {CONFIG.B_ACTIVE_LOW true}
block cond_z2 cond_zona {CONFIG.A_ACTIVE_LOW true}
block cond_z3 cond_zona {CONFIG.DEBOUNCE_MS 1 CONFIG.A_HOLD_MS 150 CONFIG.A_ACTIVE_LOW true CONFIG.B_ACTIVE_LOW true}
block cond_z4 cond_zona {CONFIG.DEBOUNCE_MS 1 CONFIG.A_HOLD_MS 150}
foreach z {1 2 3 4} { block zona_$z mef_zona }
block central mef_central
block link    esp_link
block sup     esp_supervisor
block disp    disp_7seg
set zero [create_bd_cell -type ip -vlnv xilinx.com:ip:xlconstant:1.1 sem_falha_interna]
set_property -dict {CONFIG.CONST_VAL 0 CONFIG.CONST_WIDTH 1} $zero

foreach b {al conf deg pronta teste a_q b_q f_q} { bus bus_$b 1 4 }
bus bus_estados 3 4

# --- relogio e reset ----------------------------------------------------------------------------
set clocked {painel hcsr cond_z1 cond_z2 cond_z3 cond_z4 zona_1 zona_2 zona_3 zona_4
             central link sup disp}
set clk_pins {}
set rst_pins {}
foreach c $clocked {
    lappend clk_pins $c/clk
    if {$c ne "painel"} { lappend rst_pins $c/rst }
}
wire clk {*}$clk_pins
wire painel/rst {*}$rst_pins

# --- painel local (botoes, chaves, LEDs) --------------------------------------------------------
foreach p {btnC btnU btnL btnR sw led} { wire $p painel/$p }

# --- zonas: sensores -> condicionamento -> maquina de estados ------------------------------------
wire z2_echo hcsr/echo
wire z2_trig hcsr/trig
wire z1_pir cond_z1/a_raw ; wire z1_opt  cond_z1/b_raw ; wire z1_falha cond_z1/falha_raw
wire z2_reed cond_z2/a_raw ; wire hcsr/detected cond_z2/b_raw ; wire z2_falha cond_z2/falha_raw
wire z3_vib cond_z3/a_raw ; wire z3_ir   cond_z3/b_raw ; wire z3_falha cond_z3/falha_raw
wire z4_mic cond_z4/a_raw ; wire z4_cap  cond_z4/b_raw ; wire z4_falha cond_z4/falha_raw
wire hcsr/fault cond_z2/falha_int
wire sem_falha_interna/dout cond_z1/falha_int cond_z3/falha_int cond_z4/falha_int

foreach z {1 2 3 4} {
    set i [expr {$z - 1}]
    wire painel/test_mode_z$z cond_z$z/test_mode
    wire painel/en_z$z zona_$z/en
    wire central/armada zona_$z/central_arm
    wire painel/ack_deg zona_$z/ack_deg
    wire cond_z$z/a_q zona_$z/a_q bus_a_q/In$i
    wire cond_z$z/b_q zona_$z/b_q bus_b_q/In$i
    wire cond_z$z/f_q zona_$z/f_q bus_f_q/In$i
    wire cond_z$z/teste bus_teste/In$i
    wire zona_$z/al bus_al/In$i
    wire zona_$z/deg bus_deg/In$i
    wire zona_$z/pronta bus_pronta/In$i
    wire zona_$z/conf bus_conf/In$i
    wire zona_$z/estado bus_estados/In$i
}
wire bus_al/dout painel/al central/al_zonas link/al
wire bus_conf/dout central/conf_zonas
wire bus_deg/dout painel/deg central/deg_zonas link/deg
wire bus_pronta/dout painel/pronta central/pronta_zonas
wire bus_teste/dout painel/teste
wire bus_a_q/dout link/sens_a
wire bus_b_q/dout link/sens_b
wire bus_f_q/dout link/fault
wire bus_estados/dout link/zone_state

# --- central ------------------------------------------------------------------------------------
wire painel/tick_1s central/tick_1s
wire painel/arm_pulse central/arm_local
wire painel/disarm_pulse central/disarm_local
wire painel/en_zonas central/en_zonas
wire painel/atraso central/atraso_sel
wire central/recusa painel/recusa disp/recusa
wire central/sirene painel/sirene sirene
wire central/estrobo estrobo
wire central/nevoa nevoa
wire central/central link/central disp/central
wire central/seg_rest disp/seg_rest
wire central/zona_prio disp/zona

# --- ESP32: enlace UART e supervisao ------------------------------------------------------------
wire esp_rx link/rx
wire link/tx esp_tx
wire link/cmd_valid central/cmd_valid
wire link/cmd_disarm central/cmd_disarm
wire central/res_valid link/res_valid
wire central/res_ok link/res_ok
wire central/res_reason link/res_reason
wire painel/degradado link/degraded esp_deg
wire painel/teste_ativo link/test disp/teste
wire painel/supervisao sup/enable
wire esp_hb sup/heartbeat
wire sup/esp_reset esp_rst
wire sup/hb_lost painel/hb_lost

# --- display ------------------------------------------------------------------------------------
wire painel/degradado_display disp/degradado
wire disp/seg seg
wire disp/dp dp
wire disp/an an

regenerate_bd_layout
validate_bd_design
save_bd_design
