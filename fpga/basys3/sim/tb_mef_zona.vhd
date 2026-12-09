-- Testbench da maquina de estados de zona (clock de 1 kHz: 1 ciclo = 1 ms).
library ieee;
use ieee.std_logic_1164.all;
use work.perimeter_pkg.all;

entity tb_mef_zona is
end entity;

architecture sim of tb_mef_zona is
    constant T : time := 1 ms;
    signal clk, rst : std_logic := '1';
    signal en, arm, a, b, f, ack : std_logic := '0';
    signal al, deg, pronta, conf : std_logic;
    signal estado : std_logic_vector(2 downto 0);
    signal done : boolean := false;
begin
    clk <= not clk after T / 2 when not done;

    dut : entity work.mef_zona
        generic map (CLK_HZ => 1_000, TCORR_MS => 3_000, DIAG_MS => 50)
        port map (clk, rst, en, arm, a, b, f, ack, al, deg, pronta, conf, estado);

    process
        procedure check(e : std_logic_vector(2 downto 0); al_e, deg_e : std_logic; what : string) is
        begin
            assert estado = e and al = al_e and deg = deg_e
                report what & ": estado/al/deg inesperados" severity failure;
            report "ok: " & what;
        end procedure;
    begin
        en <= '1';
        wait for 3 * T; rst <= '0';
        wait for 10 * T;
        assert pronta = '0' report "pronta antes do autodiagnostico" severity failure;
        wait for 60 * T;
        check(Z_MONITORA, '0', '0', "MONITORA apos o reset");
        assert pronta = '1' report "nao ficou pronta apos o diagnostico" severity failure;

        arm <= '1'; wait for 3 * T;
        check(Z_VIGIA, '0', '0', "armada -> VIGIA");

        a <= '1'; wait for 3 * T;
        check(Z_CONFIRMA, '1', '0', "um sensor -> CONFIRMA");
        assert conf = '0' report "CONFIRMA nao e alarme confirmado" severity failure;
        b <= '1'; wait for 3 * T;
        check(Z_AL_NORMAL, '1', '0', "segundo sensor na janela -> AL_NORMAL");
        assert conf = '1' report "AL_NORMAL deveria sinalizar conf" severity failure;

        a <= '0'; b <= '0'; arm <= '0'; wait for 60 * T;
        arm <= '1'; wait for 3 * T;
        a <= '1'; wait for 3_100 * T;
        check(Z_AL_DEG, '1', '1', "sem confirmacao em 3 s -> AL_DEG");
        assert conf = '0' report "AL_DEG nao e alarme confirmado" severity failure;

        a <= '0'; arm <= '0'; wait for 60 * T;
        check(Z_MONITORA, '0', '1', "degradacao retida ao desarmar");
        ack <= '1'; wait for 2 * T; ack <= '0'; wait for 2 * T;
        check(Z_MONITORA, '0', '0', "reconhecimento limpa a degradacao");

        arm <= '1'; wait for 3 * T;
        f <= '1'; a <= '1'; wait for 3 * T;
        check(Z_AL_DEG, '1', '1', "evidencia com falha -> AL_DEG");
        f <= '0'; a <= '0'; arm <= '0'; wait for 60 * T;
        ack <= '1'; wait for 2 * T; ack <= '0';

        en <= '0'; wait for 3 * T;
        check(Z_ISOLADA, '0', '1', "chave da zona desligada -> ISOLADA");
        assert pronta = '1' report "isolada deve permitir o arme" severity failure;
        en <= '1'; wait for 3 * T;
        check(Z_MONITORA, '0', '0', "religada -> MONITORA");

        report "tb_mef_zona: todos os casos passaram";
        done <= true;
        wait;
    end process;
end architecture;
