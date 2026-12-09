-- Testbench do driver do HC-SR04 com o limiar padrao (~5 cm).
-- O "sensor" responde a cada TRIG com um ECHO de largura proporcional a distancia (58 us por cm).
library ieee;
use ieee.std_logic_1164.all;

entity tb_hcsr04 is
end entity;

architecture sim of tb_hcsr04 is
    constant T : time := 1 us;                    -- relogio de 1 MHz: 1 ciclo = 1 us
    signal clk, rst : std_logic := '1';
    signal echo, trig, detected, fault : std_logic := '0';
    signal dist_cm : natural := 7;                -- 0 = sensor sem resposta
    signal done : boolean := false;
begin
    clk <= not clk after T / 2 when not done;

    dut : entity work.hcsr04 generic map (CLK_HZ => 1_000_000)
        port map (clk, rst, echo, trig, detected, fault);

    -- Sensor simulado.
    sensor : process
    begin
        wait until falling_edge(trig);
        if dist_cm > 0 then
            wait for 100 us;
            echo <= '1'; wait for dist_cm * 58 us; echo <= '0';
        end if;
    end process;

    process
        -- Deixa passar algumas medicoes (60 ms cada) e confere a saida.
        procedure check(cm : natural; det_e, fault_e : std_logic; what : string) is
        begin
            dist_cm <= cm;
            wait for 200 ms;
            assert detected = det_e and fault = fault_e
                report what & ": detected/fault inesperados" severity failure;
            report "ok: " & what;
        end procedure;
    begin
        wait for 5 * T; rst <= '0';
        check(7, '0', '0', "parede a 7 cm nao conta como deteccao");
        check(20, '0', '0', "objeto a 20 cm nao conta como deteccao");
        check(4, '1', '0', "mao a 4 cm detectada");
        check(7, '0', '0', "volta a parede: deteccao some");
        check(0, '0', '1', "sem ECHO: falha");
        check(7, '0', '0', "ECHO volta: falha some");
        report "tb_hcsr04: todos os casos passaram";
        done <= true;
        wait;
    end process;
end architecture;
