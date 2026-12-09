-- Central perimetrica de 4 zonas na Basys 3 (xc7a35tcpg236-1) - nivel mais alto.
--
--   sensores -> cond_zona (x4) -> mef_zona (x4) -> mef_central -> sirene / estrobo / nevoa
--                                                       |
--                                     esp_link (UART) <-+-> ESP32 -> MQTT -> backend/painel
--                                     esp_supervisor (HEARTBEAT / EN_RESET)
--
-- Zonas (cada uma com dois sensores de tecnologias diferentes; alarme confirmado exige os dois):
--   1 Presenca (PIR) + optico     2 Porta (reed) + ultrassom (HC-SR04)
--   3 Vibracao (SW-420) + IR (FC-51/TCRT5000)     4 Som (KY-038) + toque (TTP223)
-- Ligacoes e chaves: fpga/basys3/README.md e docs/hardware/BASYS3_PINOUT.md.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.perimeter_pkg.all;

entity top_basys3 is
    generic (
        CLK_HZ : positive := 100_000_000   -- menor so na simulacao, para acelerar o tempo
    );
    port (
        clk  : in  std_logic;
        -- Botoes: C = reset, U = reconhece degradacao, L = armar, R = desarmar
        btnC, btnU, btnL, btnR : in std_logic;
        -- Chaves: 3..0 zonas ativas | 5..4 atraso | 7..6 zona em teste | 10..8 modo de teste
        --         15 = supervisionar a ESP32
        sw   : in  std_logic_vector(15 downto 0);
        led  : out std_logic_vector(15 downto 0);
        seg  : out std_logic_vector(6 downto 0);
        dp   : out std_logic;
        an   : out std_logic_vector(3 downto 0);
        -- Sensores (Pmod JA e JXADC)
        z1_pir, z1_opt, z1_falha  : in  std_logic;
        z2_reed, z2_echo, z2_falha : in std_logic;
        z2_trig                   : out std_logic;
        z3_vib, z3_ir, z3_falha   : in  std_logic;
        z4_mic, z4_cap, z4_falha  : in  std_logic;
        -- ESP32 (Pmod JB) - contrato FPGA <-> ESP32 v1
        esp_rx    : in  std_logic;   -- do TX2 da ESP32 (GPIO 17)
        esp_tx    : out std_logic;   -- ao RX2 da ESP32 (GPIO 16)
        esp_hb    : in  std_logic;   -- HEARTBEAT (GPIO 4)
        esp_deg   : out std_logic;   -- MODO_DEGRADADO (GPIO 34)
        esp_rst   : out std_logic;   -- base do transistor que puxa o EN da ESP32
        -- Atuadores (Pmod JC, via estagio de potencia)
        sirene, estrobo, nevoa : out std_logic
    );
end entity;

architecture rtl of top_basys3 is
    -- Mesma ligacao do Block Design (scripts/create_bd.tcl); este arquivo serve a simulacao.
    signal rst, tick_1s, arm_p, dis_p, ack_deg : std_logic;
    signal tm1, tm2, tm3, tm4         : std_logic_vector(2 downto 0);
    signal a_q, b_q, f_q, teste       : std_logic_vector(ZONES-1 downto 0);
    signal al, deg, pronta, conf      : std_logic_vector(ZONES-1 downto 0);
    signal estados                    : std_logic_vector(3*ZONES-1 downto 0);
    signal hcsr_det, hcsr_fault       : std_logic;
    signal central                    : std_logic_vector(1 downto 0);
    signal armada, recusa             : std_logic;
    signal seg_rest                   : std_logic_vector(6 downto 0);
    signal zona_prio                  : std_logic_vector(1 downto 0);
    signal cmd_valid, cmd_disarm      : std_logic;
    signal res_valid, res_ok          : std_logic;
    signal res_reason                 : std_logic_vector(1 downto 0);
    signal deg_any, deg_disp, teste_any, hb_lost : std_logic;
    signal sir, supervisao            : std_logic;
    signal en_zonas                   : std_logic_vector(ZONES-1 downto 0);
    signal en_z                       : std_logic_vector(ZONES-1 downto 0);
    signal atraso                     : std_logic_vector(1 downto 0);
begin

    u_painel : entity work.painel_local generic map (CLK_HZ => CLK_HZ)
        port map (clk, btnC, btnU, btnL, btnR, sw, al, deg, pronta, teste, recusa, hb_lost, sir,
                  rst, tick_1s, arm_p, dis_p, ack_deg, en_zonas, en_z(0), en_z(1), en_z(2), en_z(3),
                  atraso, supervisao, tm1, tm2, tm3, tm4, deg_any, deg_disp, teste_any, led);

    -- Condicionamento: (A, B, falha externa, falha interna) de cada zona.
    u_hcsr : entity work.hcsr04 generic map (CLK_HZ => CLK_HZ)
        port map (clk, rst, z2_echo, z2_trig, hcsr_det, hcsr_fault);
    u_c1 : entity work.cond_zona  -- PIR ativo alto; optico ativo baixo
        generic map (CLK_HZ, 5, false, 0, true, 0)
        port map (clk, rst, z1_pir, z1_opt, z1_falha, '0', tm1, a_q(0), b_q(0), f_q(0), teste(0));
    u_c2 : entity work.cond_zona  -- reed NA: ima encostado = '1' (porta fechada), ativo baixo; ultrassom no hcsr04
        generic map (CLK_HZ, 5, true, 0, false, 0)
        port map (clk, rst, z2_reed, hcsr_det, z2_falha, hcsr_fault, tm2, a_q(1), b_q(1), f_q(1), teste(1));
    u_c3 : entity work.cond_zona  -- vibracao (esticada 150 ms) e IR ativos baixo: LED do modulo aceso = ativo
        generic map (CLK_HZ, 1, true, 150, true, 0)
        port map (clk, rst, z3_vib, z3_ir, z3_falha, '0', tm3, a_q(2), b_q(2), f_q(2), teste(2));
    u_c4 : entity work.cond_zona  -- som esticado 150 ms; toque capacitivo ativo alto
        generic map (CLK_HZ, 1, false, 150, false, 0)
        port map (clk, rst, z4_mic, z4_cap, z4_falha, '0', tm4, a_q(3), b_q(3), f_q(3), teste(3));

    gen_zona : for z in 0 to ZONES-1 generate
        u_z : entity work.mef_zona generic map (CLK_HZ => CLK_HZ)
            port map (clk, rst, en_z(z), armada, a_q(z), b_q(z), f_q(z), ack_deg,
                      al(z), deg(z), pronta(z), conf(z), estados(3*z+2 downto 3*z));
    end generate;

    u_central : entity work.mef_central
        port map (clk, rst, tick_1s, al, conf, deg, pronta, en_zonas, arm_p, dis_p,
                  cmd_valid, cmd_disarm, atraso, res_valid, res_ok, res_reason,
                  central, armada, seg_rest, zona_prio, recusa, sir, estrobo, nevoa);

    u_link : entity work.esp_link generic map (CLK_HZ => CLK_HZ)
        port map (clk, rst, esp_rx, esp_tx, central, deg_any, teste_any, estados,
                  al, deg, f_q, a_q, b_q, cmd_valid, cmd_disarm, res_valid, res_ok, res_reason);

    u_sup : entity work.esp_supervisor generic map (CLK_HZ => CLK_HZ)
        port map (clk, rst, supervisao, esp_hb, esp_rst, hb_lost);

    u_disp : entity work.disp_7seg
        port map (clk, rst, central, deg_disp, teste_any, recusa, seg_rest, zona_prio, seg, dp, an);

    esp_deg <= deg_any;
    sirene  <= sir;

end architecture;
