-- Condiciona uma entrada externa: sincroniza (2 flip-flops), corrige a polaridade, filtra
-- repiques e, opcionalmente, estica pulsos curtos.
--
--   ACTIVE_LOW  : sensor que vai a '0' quando detecta (ex.: FC-51, TCRT5000) -> sai '1' ativo
--   DEBOUNCE_MS : o nivel precisa ficar estavel por esse tempo para valer (0 = sem filtro)
--   HOLD_MS     : depois de um pulso, mantem '1' por esse tempo (vibracao, som: pulsos curtos)
library ieee;
use ieee.std_logic_1164.all;
use work.perimeter_pkg.all;

entity sync_debounce is
    generic (
        CLK_HZ      : positive := 100_000_000;
        DEBOUNCE_MS : natural  := 5;
        HOLD_MS     : natural  := 0;
        ACTIVE_LOW  : boolean  := false
    );
    port (
        clk  : in  std_logic;
        rst  : in  std_logic;
        din  : in  std_logic;   -- pino do sensor (assincrono)
        dout : out std_logic    -- '1' = sensor ativo, ja filtrado
    );
end entity;

architecture rtl of sync_debounce is
    constant DEB_CYCLES  : natural := ms_to_cycles(CLK_HZ, DEBOUNCE_MS);
    constant HOLD_CYCLES : natural := ms_to_cycles(CLK_HZ, HOLD_MS);

    signal ff1, ff2  : std_logic := '0';
    signal stable    : std_logic := '0';
    signal deb_cnt   : natural range 0 to DEB_CYCLES := 0;
    signal hold_cnt  : natural range 0 to HOLD_CYCLES := 0;
    signal polarized : std_logic;
begin

    polarized <= not din when ACTIVE_LOW else din;

    process(clk)
    begin
        if rising_edge(clk) then
            if rst = '1' then
                ff1 <= '0'; ff2 <= '0'; stable <= '0';
                deb_cnt <= 0; hold_cnt <= 0;
            else
                ff1 <= polarized;
                ff2 <= ff1;

                -- Filtro: troca o nivel so depois de DEB_CYCLES ciclos iguais.
                if ff2 = stable or DEB_CYCLES = 0 then
                    deb_cnt <= 0;
                    stable  <= ff2;
                elsif deb_cnt >= DEB_CYCLES - 1 then
                    deb_cnt <= 0;
                    stable  <= ff2;
                else
                    deb_cnt <= deb_cnt + 1;
                end if;

                -- Esticador: recarrega enquanto o sensor estiver ativo.
                if stable = '1' then
                    hold_cnt <= HOLD_CYCLES;
                elsif hold_cnt > 0 then
                    hold_cnt <= hold_cnt - 1;
                end if;
            end if;
        end if;
    end process;

    dout <= '1' when stable = '1' or hold_cnt > 0 else '0';

end architecture;
