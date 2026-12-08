-- Testbench da supervisao da ESP32 (clock de 1 kHz: 1 ciclo = 1 ms).
library ieee;
use ieee.std_logic_1164.all;

entity tb_esp_supervisor is
end entity;

architecture sim of tb_esp_supervisor is
    constant T : time := 1 ms;
    signal clk, rst : std_logic := '1';
    signal enable, hb : std_logic := '0';
    signal esp_reset, hb_lost : std_logic;
    signal resets : natural := 0;
    signal done : boolean := false;
begin
    clk <= not clk after T / 2 when not done;

    dut : entity work.esp_supervisor
        generic map (CLK_HZ => 1_000, TIMEOUT_MS => 2_000, PULSE_MS => 20, GRACE_MS => 10_000,
                     MAX_RESETS => 3)
        port map (clk, rst, enable, hb, esp_reset, hb_lost);

    count : process(esp_reset)
    begin
        if rising_edge(esp_reset) then resets <= resets + 1; end if;
    end process;

    process
        procedure beat(n : natural) is      -- n bordas a cada 250 ms
        begin
            for i in 1 to n loop hb <= not hb; wait for 250 * T; end loop;
        end procedure;
    begin
        wait for 3 * T; rst <= '0';
        wait for 30_000 * T;
        assert resets = 0 report "resetou com a supervisao desligada" severity failure;
        report "ok: chave desligada, nenhuma acao";

        enable <= '1';
        beat(20);                                          -- 5 s com batimento
        assert resets = 0 and hb_lost = '0' report "resetou com batimento presente" severity failure;
        report "ok: batimento presente";

        wait for 9_000 * T;                                -- parou: 2 s sem bordas
        assert resets = 1 and hb_lost = '1' report "nao pulsou EN_RESET apos 2 s" severity failure;
        report "ok: primeiro reset apos 2 s sem batimento";

        wait for 40_000 * T;                               -- carencia de 10 s + 2 s, 3 vezes
        assert resets = 3 report "deveria parar em 3 resets" severity failure;
        report "ok: desiste depois de 3 resets";

        beat(4);
        assert hb_lost = '0' report "nao voltou ao normal com batimento" severity failure;
        report "ok: batimento volta e zera a supervisao";

        report "tb_esp_supervisor: todos os casos passaram";
        done <= true;
        wait;
    end process;
end architecture;
