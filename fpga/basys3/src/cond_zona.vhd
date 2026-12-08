-- Condicionamento dos dois sensores (A e B) e da falha de uma zona, mais o modo de teste.
--
-- Cada zona tem dois sensores de tecnologias diferentes; o alarme confirmado exige os dois
-- (mef_zona). Os parametros dizem a polaridade e se o pulso do sensor precisa ser esticado.
-- Com test_mode /= T_NORMAL as leituras reais sao substituidas e `teste` vai a '1'.
library ieee;
use ieee.std_logic_1164.all;
use work.perimeter_pkg.all;

entity cond_zona is
    generic (
        CLK_HZ       : positive := 100_000_000;
        DEBOUNCE_MS  : natural  := 5;
        A_ACTIVE_LOW : boolean  := false;
        A_HOLD_MS    : natural  := 0;
        B_ACTIVE_LOW : boolean  := false;
        B_HOLD_MS    : natural  := 0
    );
    port (
        clk        : in  std_logic;
        rst        : in  std_logic;
        a_raw      : in  std_logic;                     -- sensor A (pino)
        b_raw      : in  std_logic;                     -- sensor B (pino ou deteccao interna)
        falha_raw  : in  std_logic;                     -- falha externa (pino, '1' = falha)
        falha_int  : in  std_logic;                     -- falha detectada por um driver interno
        test_mode  : in  std_logic_vector(2 downto 0);
        a_q        : out std_logic;
        b_q        : out std_logic;
        f_q        : out std_logic;
        teste      : out std_logic
    );
end entity;

architecture rtl of cond_zona is
    signal a_s, b_s, f_s : std_logic;
begin

    u_a : entity work.sync_debounce
        generic map (CLK_HZ, DEBOUNCE_MS, A_HOLD_MS, A_ACTIVE_LOW)
        port map (clk, rst, a_raw, a_s);
    u_b : entity work.sync_debounce
        generic map (CLK_HZ, DEBOUNCE_MS, B_HOLD_MS, B_ACTIVE_LOW)
        port map (clk, rst, b_raw, b_s);
    u_f : entity work.sync_debounce
        generic map (CLK_HZ, DEBOUNCE_MS, 0, false)
        port map (clk, rst, falha_raw, f_s);

    -- Injecao de leituras para demonstracao/ensaio (tabela no README da FPGA).
    process(a_s, b_s, f_s, falha_int, test_mode)
    begin
        a_q <= a_s; b_q <= b_s; f_q <= f_s or falha_int; teste <= '1';
        case test_mode is
            when T_SO_A    => a_q <= '1'; b_q <= '0'; f_q <= '0';
            when T_SO_B    => a_q <= '0'; b_q <= '1'; f_q <= '0';
            when T_AMBOS   => a_q <= '1'; b_q <= '1'; f_q <= '0';
            when T_A_FALHA => a_q <= '1'; b_q <= '0'; f_q <= '1';
            when T_FALHA   => a_q <= '0'; b_q <= '0'; f_q <= '1';
            when T_REPOUSO => a_q <= '0'; b_q <= '0'; f_q <= '0';
            when others    => teste <= '0';  -- T_NORMAL (e "111", reservado)
        end case;
    end process;

end architecture;
