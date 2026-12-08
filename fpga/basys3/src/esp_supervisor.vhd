-- Supervisao da ESP32 pelo HEARTBEAT (contrato sec. 2).
--
-- A ESP32 alterna o HEARTBEAT a cada 250 ms. Sem nenhuma borda por TIMEOUT_MS, a FPGA pulsa
-- esp_reset (que aciona o transistor ligado ao EN da ESP32) por PULSE_MS, espera GRACE_MS para a
-- ESP32 dar boot e volta a vigiar. Depois de MAX_RESETS resets seguidos sem batimento, desiste
-- (fica so sinalizando hb_lost) ate o batimento voltar. Com enable = '0' nada e vigiado.
-- O alarme local nunca depende disso (invariante 2).
library ieee;
use ieee.std_logic_1164.all;
use work.perimeter_pkg.all;

entity esp_supervisor is
    generic (
        CLK_HZ     : positive := 100_000_000;
        TIMEOUT_MS : positive := 2_000;
        PULSE_MS   : positive := 20;
        GRACE_MS   : positive := 10_000;
        MAX_RESETS : positive := 3
    );
    port (
        clk, rst  : in  std_logic;
        enable    : in  std_logic;   -- chave SW15
        heartbeat : in  std_logic;   -- pino vindo do GPIO 4 da ESP32
        esp_reset : out std_logic;   -- '1' = segura a ESP32 em reset (via transistor no EN)
        hb_lost   : out std_logic    -- '1' = sem batimento alem do prazo
    );
end entity;

architecture rtl of esp_supervisor is
    constant TIMEOUT_CYC : natural := ms_to_cycles(CLK_HZ, TIMEOUT_MS);
    constant PULSE_CYC   : natural := ms_to_cycles(CLK_HZ, PULSE_MS);
    constant GRACE_CYC   : natural := ms_to_cycles(CLK_HZ, GRACE_MS);

    type state_t is (GRACE, WATCH, PULSE, GAVE_UP);
    signal st      : state_t := GRACE;
    signal hb_ff1, hb_s, hb_prev : std_logic := '0';
    signal cnt     : natural range 0 to GRACE_CYC + TIMEOUT_CYC := 0;
    signal resets  : natural range 0 to MAX_RESETS := 0;
    signal lost    : std_logic := '0';
begin

    process(clk)
        variable edge : boolean;
    begin
        if rising_edge(clk) then
            hb_ff1 <= heartbeat; hb_s <= hb_ff1; hb_prev <= hb_s;
            edge := hb_s /= hb_prev;
            if rst = '1' or enable = '0' then
                st <= GRACE; cnt <= 0; resets <= 0; lost <= '0';
            elsif edge and st /= PULSE then          -- batimento: tudo certo
                st <= WATCH; cnt <= 0; resets <= 0; lost <= '0';
            else
                case st is
                    when GRACE =>                    -- partida da ESP32 (boot + Wi-Fi)
                        if cnt >= GRACE_CYC - 1 then cnt <= 0; st <= WATCH; else cnt <= cnt + 1; end if;
                    when WATCH =>
                        if cnt >= TIMEOUT_CYC - 1 then
                            cnt <= 0; lost <= '1';
                            if resets < MAX_RESETS then
                                resets <= resets + 1; st <= PULSE;
                            else
                                st <= GAVE_UP;
                            end if;
                        else
                            cnt <= cnt + 1;
                        end if;
                    when PULSE =>
                        if cnt >= PULSE_CYC - 1 then cnt <= 0; st <= GRACE; else cnt <= cnt + 1; end if;
                    when GAVE_UP =>
                        null;                        -- so sai com um batimento
                end case;
            end if;
        end if;
    end process;

    esp_reset <= '1' when st = PULSE else '0';
    hb_lost   <= lost;

end architecture;
