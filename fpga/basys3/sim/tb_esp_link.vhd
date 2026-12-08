-- Testbench do enlace UART com a ESP32, contra os quadros da referencia independente
-- (protocol_vectors_pkg, gerado por tools/fpga_protocol.py a partir do contrato v1).
--
-- Cobre: CRC, STATE logo apos o reset e a cada mudanca, CMD -> ACK -> RESULT, comando repetido
-- (sem executar de novo), quadro com CRC errado (ignorado), comando recusado, STATE_REQUEST e
-- STATE periodico.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.perimeter_pkg.all;
use work.protocol_vectors_pkg.all;

entity tb_esp_link is
end entity;

architecture sim of tb_esp_link is
    constant CLK_HZ       : positive := 1_152_000;   -- 10 ciclos por bit a 115200 baud
    constant BIT_CYC      : positive := 10;
    constant CLK_PERIOD   : time := 1 sec / CLK_HZ;
    constant PERIOD_MS    : positive := 100;          -- STATE periodico (curto no teste)

    signal clk, rst : std_logic := '1';
    signal rx, tx   : std_logic := '1';
    signal pic      : natural := 1;                    -- retrato nas entradas (P1 ou P2)
    signal central  : std_logic_vector(1 downto 0) := P1_CENTRAL;
    signal degraded, test : std_logic;
    signal zones    : std_logic_vector(11 downto 0);
    signal al, deg, fault, sa, sb : std_logic_vector(3 downto 0);
    signal cmd_valid, cmd_disarm, res_valid, res_ok : std_logic := '0';
    signal res_reason : std_logic_vector(1 downto 0) := "00";

    -- Modelo da central: o que responder ao proximo comando
    signal cfg_ok      : std_logic := '1';
    signal cfg_reason  : std_logic_vector(1 downto 0) := R_OK;
    signal cfg_central : std_logic_vector(1 downto 0) := C_ARMADA;
    signal cmd_count   : natural := 0;
    signal last_disarm : std_logic := '0';

    -- Quadros recebidos da FPGA
    type frame_t is record len : natural; data : byte_array(0 to 15); end record;
    type frames_t is array (0 to 255) of frame_t;
    signal frames  : frames_t;
    signal nframes : natural := 0;
    signal done    : boolean := false;
begin
    clk <= not clk after CLK_PERIOD / 2 when not done;

    dut : entity work.esp_link
        generic map (CLK_HZ => CLK_HZ, BAUD => 115_200, STATE_PERIOD_MS => PERIOD_MS)
        port map (clk, rst, rx, tx, central, degraded, test, zones, al, deg, fault, sa, sb,
                  cmd_valid, cmd_disarm, res_valid, res_ok, res_reason);

    degraded <= P1_DEGRADED when pic = 1 else P2_DEGRADED;
    test     <= P1_TEST     when pic = 1 else P2_TEST;
    zones    <= P1_ZONES    when pic = 1 else P2_ZONES;
    al       <= P1_AL       when pic = 1 else P2_AL;
    deg      <= P1_DEG      when pic = 1 else P2_DEG;
    fault    <= P1_FAULT    when pic = 1 else P2_FAULT;
    sa       <= P1_SA       when pic = 1 else P2_SA;
    sb       <= P1_SB       when pic = 1 else P2_SB;

    -- Central de mentira: responde 1 ciclo depois do comando, como a mef_central.
    central_model : process(clk)
    begin
        if rising_edge(clk) then
            res_valid <= cmd_valid;
            if cmd_valid = '1' then
                res_ok <= cfg_ok; res_reason <= cfg_reason; central <= cfg_central;
                cmd_count <= cmd_count + 1; last_disarm <= cmd_disarm;
            elsif pic = 1 then central <= P1_CENTRAL;
            else central <= P2_CENTRAL;
            end if;
        end if;
    end process;

    -- Monitor: decodifica a linha TX da FPGA e guarda os quadros completos.
    monitor : process
        variable b, len : natural;
        variable f : frame_t;
        variable byte_v : std_logic_vector(7 downto 0);
        procedure get_byte(variable v : out std_logic_vector(7 downto 0)) is
        begin
            wait until tx = '0';
            wait for CLK_PERIOD * BIT_CYC * 3 / 2;      -- meio do bit 0
            for i in 0 to 7 loop
                v(i) := tx;
                wait for CLK_PERIOD * BIT_CYC;
            end loop;
        end procedure;
    begin
        loop
            get_byte(byte_v);
            if byte_v = x"A5" then
                f.data(0) := byte_v;
                get_byte(byte_v); f.data(1) := byte_v;
                get_byte(byte_v); f.data(2) := byte_v;
                len := to_integer(unsigned(byte_v));
                for i in 0 to len loop                    -- dados + CRC
                    get_byte(byte_v); f.data(3 + i) := byte_v;
                end loop;
                f.len := len + 4;
                frames(nframes) <= f;
                nframes <= nframes + 1;
            end if;
        end loop;
    end process;

    stimulus : process
        variable seen : natural := 0;    -- quadros ja conferidos

        procedure send(constant bytes_in : byte_array) is
        begin
            for i in bytes_in'range loop
                rx <= '0'; wait for CLK_PERIOD * BIT_CYC;             -- start
                for b in 0 to 7 loop
                    rx <= bytes_in(i)(b); wait for CLK_PERIOD * BIT_CYC;
                end loop;
                rx <= '1'; wait for CLK_PERIOD * BIT_CYC;             -- stop
            end loop;
        end procedure;

        -- Proximo quadro do tipo pedido (STATE e ignorado quando se espera outro tipo).
        procedure expect(constant want : byte_array; constant what : string) is
        begin
            loop
                if seen >= nframes then
                    wait until nframes > seen for 20 ms;
                    assert nframes > seen report "nenhum quadro: " & what severity failure;
                end if;
                exit when frames(seen).data(1) = want(want'low + 1);
                seen := seen + 1;
            end loop;
            assert frames(seen).len = want'length report "tamanho errado: " & what severity failure;
            for i in 0 to want'length - 1 loop
                assert frames(seen).data(i) = want(want'low + i)
                    report what & ": byte " & integer'image(i) & " diferente" severity failure;
            end loop;
            seen := seen + 1;
            report "ok: " & what;
        end procedure;

        procedure expect_no_reply(constant what : string) is
            variable from : natural;
        begin
            from := nframes;
            wait for 5 ms;
            for i in from to nframes - 1 loop
                assert frames(i).data(1) = x"01" report "resposta inesperada: " & what severity failure;
            end loop;
            seen := nframes;
            report "ok: " & what;
        end procedure;

        variable crc : std_logic_vector(7 downto 0) := x"00";
        variable states_before : natural;
    begin
        for i in CRC_CHECK_IN'range loop crc := crc8_update(crc, CRC_CHECK_IN(i)); end loop;
        assert crc = CRC_CHECK_OUT report "CRC-8 nao confere com o contrato" severity failure;
        report "ok: CRC-8/SMBUS (123456789 -> F4)";

        wait for CLK_PERIOD * 5;
        rst <= '0';
        expect(P1_FRAME, "STATE logo apos o reset (P1, seq 1)");

        pic <= 2;
        expect(P2_FRAME, "STATE na mudanca (P2, seq 2)");

        cfg_ok <= '1'; cfg_reason <= R_OK; cfg_central <= C_ARMADA;
        send(CMD_ARM_T1);
        expect(ACK_T1, "CMD_ACK da etiqueta 1");
        expect(RESULT_T1, "CMD_RESULT 1: CONFIRMED, ARMADA");
        assert cmd_count = 1 and last_disarm = '0' report "ARM nao chegou a central" severity failure;

        send(CMD_ARM_T1);                                    -- retransmissao da ESP32
        expect(ACK_T1, "ACK de novo para etiqueta repetida");
        expect(RESULT_T1, "mesmo RESULT para etiqueta repetida");
        assert cmd_count = 1 report "comando repetido foi executado de novo" severity failure;

        send(CMD_ARM_T1_BAD);
        expect_no_reply("quadro com CRC errado ignorado");
        assert cmd_count = 1 report "quadro corrompido executado" severity failure;

        cfg_ok <= '0'; cfg_reason <= R_NOT_ALLOWED; cfg_central <= C_DISPARO;
        send(CMD_DISARM_T2);
        expect(ACK_T2, "CMD_ACK da etiqueta 2");
        expect(RESULT_T2, "CMD_RESULT 2: REFUSED not_allowed, DISPARO");
        assert cmd_count = 2 and last_disarm = '1' report "DISARM nao chegou a central" severity failure;

        wait for 2 ms;
        seen := nframes;
        send(STATE_REQ);
        wait until nframes > seen for 5 ms;
        assert nframes > seen and frames(seen).data(1) = x"01"
            report "STATE_REQUEST sem resposta" severity failure;
        report "ok: STATE_REQUEST respondido";

        states_before := nframes;
        wait for (PERIOD_MS + 20) * 1 ms;
        assert nframes > states_before report "sem STATE periodico" severity failure;
        report "ok: STATE periodico";

        report "tb_esp_link: todos os casos passaram";
        done <= true;
        wait;
    end process;
end architecture;
