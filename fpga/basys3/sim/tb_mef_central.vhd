-- Testbench da maquina de estados da central (o "segundo" e um pulso gerado pelo proprio teste).
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.perimeter_pkg.all;

entity tb_mef_central is
end entity;

architecture sim of tb_mef_central is
    constant T : time := 10 ns;
    signal clk, rst, tick : std_logic := '0';
    signal al, conf, deg : std_logic_vector(3 downto 0) := "0000";
    signal pronta, en : std_logic_vector(3 downto 0) := "1111";
    signal arm_l, dis_l, cmd_v, cmd_d : std_logic := '0';
    signal atraso : std_logic_vector(1 downto 0) := "00";
    signal res_v, res_ok, armada, recusa, sir, est, nev : std_logic;
    signal res_r : std_logic_vector(1 downto 0);
    signal central, zona : std_logic_vector(1 downto 0);
    signal seg_rest : std_logic_vector(6 downto 0);
    signal done : boolean := false;
begin
    clk <= not clk after T / 2 when not done;

    dut : entity work.mef_central generic map (NEVOA_MAX_S => 15)
        port map (clk, rst, tick, al, conf, deg, pronta, en, arm_l, dis_l, cmd_v, cmd_d, atraso,
                  res_v, res_ok, res_r, central, armada, seg_rest, zona, recusa, sir, est, nev);

    process
        procedure pulse(signal s : out std_logic) is
        begin
            wait until falling_edge(clk); s <= '1'; wait until falling_edge(clk); s <= '0';
            wait until falling_edge(clk);
        end procedure;
        procedure seconds(n : natural) is
        begin
            for i in 1 to n loop pulse(tick); end loop;
        end procedure;
        -- Comando remoto e conferencia do resultado.
        procedure remote(disarm : std_logic; ok : std_logic; reason : std_logic_vector(1 downto 0);
                         after_st : std_logic_vector(1 downto 0); what : string) is
        begin
            wait until falling_edge(clk);
            cmd_d <= disarm; cmd_v <= '1';
            wait until falling_edge(clk); cmd_v <= '0';
            assert res_v = '1' and res_ok = ok and res_r = reason and central = after_st
                report what & ": resultado inesperado" severity failure;
            report "ok: " & what;
        end procedure;
    begin
        rst <= '1'; wait for 3 * T; rst <= '0';
        assert central = C_DESARMADA report "nao comecou desarmada" severity failure;

        pronta <= "1101";
        pulse(arm_l);
        assert central = C_DESARMADA and recusa = '1' report "armou com zona nao pronta" severity failure;
        report "ok: arme recusado com zona nao pronta";
        remote('0', '0', R_NOT_ALLOWED, C_DESARMADA, "ARM remoto recusado (not_allowed)");
        pronta <= "1111";

        atraso <= "01";                                    -- 10 s
        pulse(arm_l);
        assert central = C_ATRASO and to_integer(unsigned(seg_rest)) = 10
            report "atraso de 10 s nao comecou" severity failure;
        remote('0', '0', R_ALREADY_IN_STATE, C_ATRASO, "ARM remoto durante o atraso");
        seconds(9);
        assert central = C_ATRASO report "saiu do atraso cedo" severity failure;
        seconds(1);
        assert central = C_ARMADA and armada = '1' report "nao armou apos 10 s" severity failure;
        report "ok: atraso de 10 s e ARMADA";

        al <= "0100"; wait until falling_edge(clk); wait until falling_edge(clk);
        assert central = C_DISPARO and est = '1' and sir = '0' and nev = '0' and zona = "10"
            report "disparo sem confirmacao incorreto" severity failure;
        report "ok: DISPARO pela zona 3 sem confirmacao so com estrobo";
        seconds(20);
        assert est = '1' and sir = '0' and nev = '0'
            report "disparo degradado nao pode ligar sirene nem nevoa" severity failure;
        report "ok: alarme degradado continua so com estrobo";

        conf <= "0100"; wait until falling_edge(clk); wait until falling_edge(clk);
        assert sir = '1' and est = '1' and nev = '1'
            report "confirmacao deveria ligar sirene e nevoa" severity failure;
        report "ok: confirmacao liga sirene, estrobo e nevoa";
        seconds(14);
        assert nev = '1' report "nevoa parou antes de 15 s" severity failure;
        seconds(1);
        assert nev = '0' and sir = '1' and est = '1'
            report "nevoa deveria parar em 15 s com sirene e estrobo ligados" severity failure;
        report "ok: nevoa por 15 s, sirene e estrobo ate o desarme";
        conf <= "0000"; seconds(5);
        assert sir = '1' and nev = '0' report "sirene deve ficar retida ate o desarme" severity failure;

        remote('1', '1', R_OK, C_DESARMADA, "DISARM remoto confirmado");
        assert sir = '0' and est = '0' and nev = '0' report "atuadores nao desligaram" severity failure;
        al <= "0000";
        remote('1', '0', R_ALREADY_IN_STATE, C_DESARMADA, "DISARM remoto ja desarmada");

        atraso <= "00";
        remote('0', '1', R_OK, C_ARMADA, "ARM remoto sem atraso");
        al <= "0001"; conf <= "0001"; wait until falling_edge(clk); wait until falling_edge(clk);
        assert central = C_DISPARO and sir = '1' and est = '1' and nev = '1'
            report "disparo ja confirmado deveria ligar tudo" severity failure;
        report "ok: DISPARO confirmado de imediato liga tudo";
        al <= "0000"; conf <= "0000";
        pulse(dis_l);
        remote('0', '1', R_OK, C_ARMADA, "ARM remoto de novo");
        pulse(dis_l);
        assert central = C_DESARMADA report "botao desarmar falhou" severity failure;
        report "ok: botao desarmar";

        report "tb_mef_central: todos os casos passaram";
        done <= true;
        wait;
    end process;
end architecture;
