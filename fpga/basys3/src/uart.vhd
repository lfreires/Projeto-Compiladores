-- UART 8N1 simples (sem paridade, 1 stop bit), usada no enlace com a ESP32 (115200 baud).
library ieee;
use ieee.std_logic_1164.all;

-- Receptor: amostra cada bit no meio; byte_valid pulsa 1 ciclo com o byte pronto.
entity uart_rx is
    generic (CLKS_PER_BIT : positive := 868);  -- 100 MHz / 115200
    port (
        clk, rst   : in  std_logic;
        rx         : in  std_logic;
        byte_out   : out std_logic_vector(7 downto 0);
        byte_valid : out std_logic
    );
end entity;

architecture rtl of uart_rx is
    type state_t is (IDLE, START, DATA, STOP);
    signal st       : state_t := IDLE;
    signal rx_ff1, rx_s : std_logic := '1';
    signal cnt      : natural range 0 to CLKS_PER_BIT - 1 := 0;
    signal bit_idx  : natural range 0 to 7 := 0;
    signal shift    : std_logic_vector(7 downto 0) := (others => '0');
begin
    process(clk)
    begin
        if rising_edge(clk) then
            rx_ff1 <= rx; rx_s <= rx_ff1;    -- sincronizador
            byte_valid <= '0';
            if rst = '1' then
                st <= IDLE; cnt <= 0; bit_idx <= 0;
            else
                case st is
                    when IDLE =>
                        cnt <= 0;
                        if rx_s = '0' then st <= START; end if;
                    when START =>                      -- confirma o start no meio do bit
                        if cnt = (CLKS_PER_BIT - 1) / 2 then
                            cnt <= 0;
                            if rx_s = '0' then st <= DATA; bit_idx <= 0; else st <= IDLE; end if;
                        else
                            cnt <= cnt + 1;
                        end if;
                    when DATA =>
                        if cnt = CLKS_PER_BIT - 1 then
                            cnt <= 0;
                            shift <= rx_s & shift(7 downto 1);   -- LSB primeiro
                            if bit_idx = 7 then st <= STOP; else bit_idx <= bit_idx + 1; end if;
                        else
                            cnt <= cnt + 1;
                        end if;
                    when STOP =>
                        if cnt = CLKS_PER_BIT - 1 then
                            cnt <= 0; st <= IDLE;
                            if rx_s = '1' then byte_valid <= '1'; end if;  -- stop invalido: descarta
                        else
                            cnt <= cnt + 1;
                        end if;
                end case;
            end if;
        end if;
    end process;
    byte_out <= shift;
end architecture;

library ieee;
use ieee.std_logic_1164.all;

-- Transmissor: com busy = '0', um pulso em start envia byte_in.
entity uart_tx is
    generic (CLKS_PER_BIT : positive := 868);
    port (
        clk, rst : in  std_logic;
        start    : in  std_logic;
        byte_in  : in  std_logic_vector(7 downto 0);
        tx       : out std_logic;
        busy     : out std_logic
    );
end entity;

architecture rtl of uart_tx is
    signal frame   : std_logic_vector(9 downto 0) := (others => '1');  -- stop & dados & start
    signal cnt     : natural range 0 to CLKS_PER_BIT - 1 := 0;
    signal bits    : natural range 0 to 10 := 0;                       -- bits que faltam
begin
    process(clk)
    begin
        if rising_edge(clk) then
            if rst = '1' then
                frame <= (others => '1'); cnt <= 0; bits <= 0;
            elsif bits = 0 then
                if start = '1' then
                    frame <= '1' & byte_in & '0'; cnt <= 0; bits <= 10;
                end if;
            elsif cnt = CLKS_PER_BIT - 1 then
                cnt <= 0; bits <= bits - 1;
                frame <= '1' & frame(9 downto 1);
            else
                cnt <= cnt + 1;
            end if;
        end if;
    end process;
    tx   <= frame(0) when bits > 0 else '1';
    busy <= '1' when bits > 0 else '0';
end architecture;
