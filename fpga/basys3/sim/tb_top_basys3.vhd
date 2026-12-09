-- Teste do sistema inteiro: arma pelo botao, dispara pela zona 1 (PIR + optico), confere o
-- STATE que a ESP32 receberia e desarma por comando UART, como o painel web faria.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.perimeter_pkg.all;
use work.protocol_vectors_pkg.all;

entity tb_top_basys3 is
end entity;

architecture sim of tb_top_basys3 is
    constant CLK_HZ  : positive := 1_152_000;          -- 10 ciclos por bit na UART
    constant BIT_CYC : positive := 10;
    constant T       : time := 1 sec / CLK_HZ;

    signal clk : std_logic := '0';
    signal btnC, btnU, btnL, btnR : std_logic := '0';
    signal sw  : std_logic_vector(15 downto 0) := x"000F";   -- 4 zonas ativas, sem atraso
    signal led : std_logic_vector(15 downto 0);
    signal seg : std_logic_vector(6 downto 0);
    signal an  : std_logic_vector(3 downto 0);
    signal dp  : std_logic;
    signal z1_pir, z2_echo, z2_falha, z1_falha : std_logic := '0';
    signal z2_reed : std_logic := '1';                         -- reed NA com o ima: porta fechada
    signal z1_opt : std_logic := '1';                         -- optico ativo baixo: '1' = repouso
    signal z3_ir  : std_logic := '1';                         -- IR reflexivo ativo baixo
    signal z3_vib : std_logic := '1';                         -- vibracao ativa baixo
    signal z3_falha, z4_mic, z4_cap, z4_falha : std_logic := '0';
    signal z2_trig, esp_tx, esp_deg, esp_rst, sirene, estrobo, nevoa : std_logic;
    signal esp_rx : std_logic := '1';
    signal esp_hb : std_logic := '0';

    type frame_t is record len : natural; data : byte_array(0 to 15); end record;
    type frames_t is array (0 to 1023) of frame_t;
    signal frames  : frames_t;
    signal nframes : natural := 0;
    signal done    : boolean := false;
begin
    clk <= not clk after T / 2 when not done;

    dut : entity work.top_basys3 generic map (CLK_HZ => CLK_HZ)
        port map (clk, btnC, btnU, btnL, btnR, sw, led, seg, dp, an,
                  z1_pir, z1_opt, z1_falha, z2_reed, z2_echo, z2_falha, z2_trig,
                  z3_vib, z3_ir, z3_falha, z4_mic, z4_cap, z4_falha,
                  esp_rx, esp_tx, esp_hb, esp_deg, esp_rst, sirene, estrobo, nevoa);

    -- Ultrassom de mentira: responde a cada TRIG com eco "longe" (area livre).
    echo_model : process
    begin
        wait until z2_trig = '1';
        wait until z2_trig = '0';
        wait for 100 us; z2_echo <= '1'; wait for 2 ms; z2_echo <= '0';
    end process;

    monitor : process
        variable f : frame_t;
        variable len : natural;
        variable v : std_logic_vector(7 downto 0);
        procedure get_byte(variable b : out std_logic_vector(7 downto 0)) is
        begin
            wait until esp_tx = '0';
            wait for T * BIT_CYC * 3 / 2;
            for i in 0 to 7 loop b(i) := esp_tx; wait for T * BIT_CYC; end loop;
        end procedure;
    begin
        loop
            get_byte(v);
            if v = x"A5" then
                f.data(0) := v;
                get_byte(v); f.data(1) := v;
                get_byte(v); f.data(2) := v; len := to_integer(unsigned(v));
                for i in 0 to len loop get_byte(v); f.data(3 + i) := v; end loop;
                f.len := len + 4;
                frames(nframes) <= f; nframes <= nframes + 1;
            end if;
        end loop;
    end process;

    stimulus : process
        -- Ultimo STATE recebido (campo central e estado da zona 1).
        impure function last_state return frame_t is
        begin
            for i in nframes - 1 downto 0 loop
                if frames(i).data(1) = x"01" then return frames(i); end if;
            end loop;
            return frames(0);
        end function;
        procedure send(constant bytes_in : byte_array) is
        begin
            for i in bytes_in'range loop
                esp_rx <= '0'; wait for T * BIT_CYC;
                for b in 0 to 7 loop esp_rx <= bytes_in(i)(b); wait for T * BIT_CYC; end loop;
                esp_rx <= '1'; wait for T * BIT_CYC;
            end loop;
        end procedure;
        procedure press(signal b : out std_logic) is
        begin
            b <= '1'; wait for 10 ms; b <= '0'; wait for 10 ms;
        end procedure;
        variable st : frame_t;
        variable crc : std_logic_vector(7 downto 0);
        variable from : natural;
    begin
        btnC <= '1'; wait for 1 ms; btnC <= '0';
        wait for 80 ms;                                     -- diagnostico das zonas (50 ms)
        st := last_state;
        assert st.data(4)(1 downto 0) = C_DESARMADA and st.data(5)(2 downto 0) = Z_MONITORA
            report "STATE inicial deveria ser DESARMADA/MONITORA" severity failure;
        assert led(11 downto 8) = "1111" report "zonas nao ficaram prontas" severity failure;
        report "ok: desarmada, 4 zonas prontas";

        z2_reed <= '0'; z3_ir <= '0';                       -- porta aberta; LED do IR aceso
        wait for 10 ms;
        assert led(9) = '0' and led(10) = '0'
            report "reed aberto ou IR ativo deveria tirar a zona de pronta" severity failure;
        z2_reed <= '1'; z3_ir <= '1';
        wait for 10 ms;
        assert led(11 downto 8) = "1111" report "zonas nao voltaram a ficar prontas" severity failure;
        report "ok: polaridade do reed (zona 2) e do IR (zona 3)";

        press(btnL);
        wait for 5 ms;
        st := last_state;
        assert st.data(4)(1 downto 0) = C_ARMADA and st.data(5)(2 downto 0) = Z_VIGIA
            report "botao ARMAR nao chegou ao STATE" severity failure;
        report "ok: armada pelo botao (STATE com ARMADA/VIGIA)";

        z1_pir <= '1'; z1_opt <= '0';                       -- os dois sensores da zona 1
        wait for 20 ms;
        st := last_state;
        assert sirene = '1' and estrobo = '1' and nevoa = '1' and led(0) = '1' and led(15) = '1'
            report "zona 1 confirmada nao disparou" severity failure;
        assert st.data(4)(1 downto 0) = C_DISPARO and st.data(5)(2 downto 0) = Z_AL_NORMAL
            report "STATE sem DISPARO/AL_NORMAL" severity failure;
        report "ok: DISPARO pela zona 1 (sirene e STATE)";
        z1_pir <= '0'; z1_opt <= '1';

        from := nframes;
        send(CMD_DISARM_T2);                                -- desarme vindo do painel web
        wait for 5 ms;
        for i in from to nframes - 1 loop
            if frames(i).data(1) = x"03" then
                st := frames(i);
            end if;
        end loop;
        assert st.data(1) = x"03" and st.data(3) = x"02" and st.data(4) = x"01"
               and st.data(6) = x"00"
            report "CMD_RESULT do desarme incorreto" severity failure;
        crc := x"00";
        for i in 1 to 6 loop crc := crc8_update(crc, st.data(i)); end loop;
        assert crc = st.data(7) report "CRC do CMD_RESULT incorreto" severity failure;
        assert sirene = '0' report "sirene continuou apos o desarme" severity failure;
        report "ok: desarme pela UART confirmado (CONFIRMED, DESARMADA)";

        report "tb_top_basys3: todos os casos passaram";
        done <= true;
        wait;
    end process;
end architecture;
