-- Interface local da Basys 3: reset, base de 1 s, botoes, chaves de teste e LEDs.
--
-- Concentra a "cola" para que o nivel mais alto (VHDL ou Block Design) seja so ligacao de blocos.
--   btnC reset | btnU reconhece degradacao | btnL armar | btnR desarmar
--   sw(3..0) zonas ativas | sw(5..4) atraso | sw(7..6) zona em teste
--   sw(10..8) modo de teste (tabela em perimeter_pkg) | sw(15) supervisionar a ESP32
--   LEDs: 3..0 alarme | 7..4 degradada | 11..8 pronta | 12 teste | 13 recusa
--         14 ESP32 sem batimento | 15 sirene
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.perimeter_pkg.all;

entity painel_local is
    generic (CLK_HZ : positive := 100_000_000);
    port (
        clk                    : in  std_logic;
        btnC, btnU, btnL, btnR : in  std_logic;
        sw                     : in  std_logic_vector(15 downto 0);
        al, deg, pronta, teste : in  std_logic_vector(ZONES-1 downto 0);
        recusa, hb_lost, sirene : in std_logic;
        rst                    : out std_logic;
        tick_1s                : out std_logic;
        arm_pulse, disarm_pulse, ack_deg : out std_logic;
        en_zonas               : out std_logic_vector(ZONES-1 downto 0);
        en_z1, en_z2, en_z3, en_z4 : out std_logic;
        atraso                 : out std_logic_vector(1 downto 0);
        supervisao             : out std_logic;
        test_mode_z1, test_mode_z2, test_mode_z3, test_mode_z4 : out std_logic_vector(2 downto 0);
        degradado              : out std_logic;   -- alguma zona degradada (MODO_DEGRADADO)
        degradado_display      : out std_logic;   -- idem ou ESP32 sem batimento
        teste_ativo            : out std_logic;
        led                    : out std_logic_vector(15 downto 0)
    );
end entity;

architecture rtl of painel_local is
    signal rst_ff, rst_i : std_logic := '1';
    signal tick_cnt      : natural range 0 to CLK_HZ - 1 := 0;
    signal arm_b, dis_b, arm_prev, dis_prev : std_logic := '0';
    signal deg_any, teste_any : std_logic;

    function route(zona : natural; sel : std_logic_vector(1 downto 0);
                   modo : std_logic_vector(2 downto 0)) return std_logic_vector is
    begin
        if to_integer(unsigned(sel)) = zona then return modo; end if;
        return T_NORMAL;
    end function;
begin

    process(clk)
    begin
        if rising_edge(clk) then
            rst_ff <= btnC; rst_i <= rst_ff;              -- reset sincronizado
            tick_1s <= '0';
            if tick_cnt = CLK_HZ - 1 then tick_cnt <= 0; tick_1s <= '1';
            else tick_cnt <= tick_cnt + 1; end if;
            arm_prev <= arm_b; dis_prev <= dis_b;
        end if;
    end process;

    -- Botoes: filtro de 5 ms; armar e desarmar viram um pulso por toque.
    u_arm : entity work.sync_debounce generic map (CLK_HZ, 5, 0, false) port map (clk, rst_i, btnL, arm_b);
    u_dis : entity work.sync_debounce generic map (CLK_HZ, 5, 0, false) port map (clk, rst_i, btnR, dis_b);
    u_ack : entity work.sync_debounce generic map (CLK_HZ, 5, 0, false) port map (clk, rst_i, btnU, ack_deg);

    rst          <= rst_i;
    arm_pulse    <= arm_b and not arm_prev;
    disarm_pulse <= dis_b and not dis_prev;

    test_mode_z1 <= route(0, sw(7 downto 6), sw(10 downto 8));
    test_mode_z2 <= route(1, sw(7 downto 6), sw(10 downto 8));
    test_mode_z3 <= route(2, sw(7 downto 6), sw(10 downto 8));
    test_mode_z4 <= route(3, sw(7 downto 6), sw(10 downto 8));
    en_zonas <= sw(3 downto 0);
    en_z1 <= sw(0); en_z2 <= sw(1); en_z3 <= sw(2); en_z4 <= sw(3);
    atraso     <= sw(5 downto 4);
    supervisao <= sw(15);

    deg_any   <= '1' when deg /= "0000" else '0';
    teste_any <= '1' when teste /= "0000" else '0';
    degradado         <= deg_any;
    degradado_display <= deg_any or hb_lost;
    teste_ativo       <= teste_any;

    led <= sirene & hb_lost & recusa & teste_any & pronta & deg & al;

end architecture;
