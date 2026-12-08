-- Enlace UART com a ESP32 - lado FPGA do contrato v1 (contracts/fpga/README.md).
--
-- Quadro: A5 | TIPO | TAMANHO | DADOS... | CRC-8/SMBUS(TIPO..DADOS)
--   envia  STATE (0x01)      retrato completo: a cada mudanca, a cada 1 s e quando pedido
--          CMD_ACK (0x02)    "recebi o comando <etiqueta>"
--          CMD_RESULT (0x03) resultado: etiqueta, 1=CONFIRMED/2=REFUSED, motivo, central
--   recebe CMD (0x81)        etiqueta + 0=ARM/1=DISARM -> vira pulso cmd_valid para a central
--          STATE_REQUEST (0x82)
-- As 4 ultimas etiquetas ficam guardadas com o resultado: comando repetido (retransmissao da
-- ESP32) recebe de novo ACK e o mesmo resultado, sem executar outra vez (invariante 4).
-- Enquanto um comando esta em andamento, outro CMD e ignorado; a ESP32 retransmite em 200 ms.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.perimeter_pkg.all;

entity esp_link is
    generic (
        CLK_HZ          : positive := 100_000_000;
        BAUD            : positive := 115_200;
        STATE_PERIOD_MS : positive := 1_000
    );
    port (
        clk, rst   : in  std_logic;
        rx         : in  std_logic;                      -- vem do TX da ESP32 (GPIO 17)
        tx         : out std_logic;                      -- vai ao RX da ESP32 (GPIO 16)
        -- Retrato da central (contrato sec. 3.1)
        central    : in  std_logic_vector(1 downto 0);
        degraded   : in  std_logic;
        test       : in  std_logic;
        zone_state : in  std_logic_vector(3*ZONES-1 downto 0);  -- zona 1 nos bits 2..0
        al, deg, fault         : in std_logic_vector(ZONES-1 downto 0);
        sens_a, sens_b         : in std_logic_vector(ZONES-1 downto 0);
        -- Ordens para a central e resposta dela
        cmd_valid  : out std_logic;
        cmd_disarm : out std_logic;
        res_valid  : in  std_logic;
        res_ok     : in  std_logic;
        res_reason : in  std_logic_vector(1 downto 0)
    );
end entity;

architecture rtl of esp_link is
    subtype byte is std_logic_vector(7 downto 0);
    type bytes is array (natural range <>) of byte;

    constant SYNC          : byte := x"A5";
    constant T_STATE       : byte := x"01";
    constant T_ACK         : byte := x"02";
    constant T_RESULT      : byte := x"03";
    constant T_CMD         : byte := x"81";
    constant T_STATE_REQ   : byte := x"82";
    constant MAX_PAYLOAD   : natural := 16;
    constant PERIOD_CYC    : natural := ms_to_cycles(CLK_HZ, STATE_PERIOD_MS);

    -- Recepcao
    signal rx_byte  : byte;
    signal rx_valid : std_logic;
    type rx_state_t is (RX_SYNC, RX_TYPE, RX_LEN, RX_DATA, RX_CRC);
    signal rs       : rx_state_t := RX_SYNC;
    signal r_type, r_len, r_crc : byte := (others => '0');
    signal r_cnt    : natural range 0 to MAX_PAYLOAD := 0;
    signal r_data   : bytes(0 to 1) := (others => (others => '0'));

    -- Comandos e resultados
    type memo_t is record
        valid   : std_logic;
        tag     : byte;
        result  : bytes(0 to 2);   -- desfecho, motivo, central
    end record;
    type memo_array is array (0 to 3) of memo_t;
    signal memo     : memo_array := (others => ('0', (others => '0'), (others => (others => '0'))));
    signal memo_wr  : natural range 0 to 3 := 0;
    signal waiting  : std_logic := '0';          -- comando entregue, esperando a central
    signal cur_tag  : byte := (others => '0');
    signal ack_pend, res_pend : std_logic := '0';
    signal ack_tag  : byte := (others => '0');
    signal res_tag  : byte := (others => '0');
    signal res_data : bytes(0 to 2) := (others => (others => '0'));
    signal state_req : std_logic := '1';          -- manda um STATE logo apos o reset
    signal cmd_v, cmd_d : std_logic := '0';

    -- Retrato atual (bytes 1..7 do STATE) e o ultimo enviado
    signal snap, last_snap : bytes(1 to 7) := (others => (others => '0'));
    signal seq        : unsigned(7 downto 0) := (others => '0');
    signal period_cnt : natural range 0 to PERIOD_CYC := 0;

    -- Transmissao: quadro montado em buf (sem o CRC, que e calculado byte a byte)
    signal buf      : bytes(0 to 11) := (others => (others => '0'));
    signal buf_len  : natural range 0 to 12 := 0;
    signal t_idx    : natural range 0 to 12 := 0;
    signal t_crc    : byte := (others => '0');
    type tx_state_t is (T_IDLE, T_LOAD, T_WAIT_START, T_WAIT_DONE);
    signal ts       : tx_state_t := T_IDLE;
    signal tx_start : std_logic := '0';
    signal tx_byte  : byte := (others => '0');
    signal tx_busy  : std_logic;

    function nib(hi, lo : std_logic_vector(3 downto 0)) return byte is
    begin
        return hi & lo;
    end function;
begin

    u_rx : entity work.uart_rx generic map (CLK_HZ / BAUD) port map (clk, rst, rx, rx_byte, rx_valid);
    u_tx : entity work.uart_tx generic map (CLK_HZ / BAUD) port map (clk, rst, tx_start, tx_byte, tx, tx_busy);

    -- Retrato no formato do contrato (sensores sempre com leitura valida: nibble baixo = 1111).
    snap(1) <= "0000" & test & degraded & central;
    snap(2) <= '0' & zone_state(5 downto 3) & '0' & zone_state(2 downto 0);
    snap(3) <= '0' & zone_state(11 downto 9) & '0' & zone_state(8 downto 6);
    snap(4) <= nib(deg, al);
    snap(5) <= nib("0000", fault);
    snap(6) <= nib(sens_a, "1111");
    snap(7) <= nib(sens_b, "1111");

    cmd_valid  <= cmd_v;
    cmd_disarm <= cmd_d;

    process(clk)
        variable hit     : boolean;
        variable outcome, reason_b, central_b : byte;
    begin
        if rising_edge(clk) then
            cmd_v <= '0';
            tx_start <= '0';
            if rst = '1' then
                rs <= RX_SYNC; ts <= T_IDLE; waiting <= '0'; ack_pend <= '0'; res_pend <= '0';
                state_req <= '1'; period_cnt <= 0; seq <= (others => '0'); memo_wr <= 0;
                for i in memo'range loop memo(i).valid <= '0'; end loop;
            else
                ------------------------------------------------------------------ recepcao
                if rx_valid = '1' then
                    case rs is
                        when RX_SYNC =>
                            if rx_byte = SYNC then rs <= RX_TYPE; end if;
                        when RX_TYPE =>
                            r_type <= rx_byte; r_crc <= crc8_update(x"00", rx_byte); rs <= RX_LEN;
                        when RX_LEN =>
                            r_len <= rx_byte; r_crc <= crc8_update(r_crc, rx_byte); r_cnt <= 0;
                            if unsigned(rx_byte) > MAX_PAYLOAD then rs <= RX_SYNC;
                            elsif rx_byte = x"00" then rs <= RX_CRC;
                            else rs <= RX_DATA; end if;
                        when RX_DATA =>
                            if r_cnt < 2 then r_data(r_cnt) <= rx_byte; end if;
                            r_crc <= crc8_update(r_crc, rx_byte);
                            if r_cnt + 1 = to_integer(unsigned(r_len)) then rs <= RX_CRC; end if;
                            r_cnt <= r_cnt + 1;
                        when RX_CRC =>
                            rs <= RX_SYNC;
                            if rx_byte = r_crc then                       -- quadro integro
                                if r_type = T_STATE_REQ and r_len = x"00" then
                                    state_req <= '1';
                                elsif r_type = T_CMD and r_len = x"02" and r_data(0) /= x"00"
                                      and unsigned(r_data(1)) <= 1
                                      and waiting = '0' and ack_pend = '0' and res_pend = '0' then
                                    ack_pend <= '1'; ack_tag <= r_data(0);
                                    hit := false;
                                    for i in memo'range loop
                                        if memo(i).valid = '1' and memo(i).tag = r_data(0) then
                                            hit := true;
                                            res_pend <= '1'; res_tag <= r_data(0);
                                            res_data <= memo(i).result;
                                        end if;
                                    end loop;
                                    if not hit then                       -- comando novo
                                        cmd_v <= '1'; cmd_d <= r_data(1)(0);
                                        waiting <= '1'; cur_tag <= r_data(0);
                                    end if;
                                end if;
                            end if;
                    end case;
                end if;

                ------------------------------------------------- resposta da central
                if res_valid = '1' and waiting = '1' then
                    if res_ok = '1' then outcome := x"01"; else outcome := x"02"; end if;
                    reason_b  := "000000" & res_reason;
                    central_b := "000000" & central;
                    waiting  <= '0';
                    res_pend <= '1'; res_tag <= cur_tag;
                    res_data <= (outcome, reason_b, central_b);
                    memo(memo_wr).valid  <= '1';
                    memo(memo_wr).tag    <= cur_tag;
                    memo(memo_wr).result <= (outcome, reason_b, central_b);
                    memo_wr <= (memo_wr + 1) mod 4;
                end if;

                ------------------------------------------------------------ transmissao
                if period_cnt < PERIOD_CYC then period_cnt <= period_cnt + 1; end if;

                case ts is
                    when T_IDLE =>
                        if ack_pend = '1' then                         -- 1o: confirmacao
                            buf(0 to 3) <= (SYNC, T_ACK, x"01", ack_tag);
                            buf_len <= 4; ack_pend <= '0'; ts <= T_LOAD;
                        elsif res_pend = '1' then                      -- 2o: resultado
                            buf(0 to 6) <= (SYNC, T_RESULT, x"04", res_tag,
                                            res_data(0), res_data(1), res_data(2));
                            buf_len <= 7; res_pend <= '0'; ts <= T_LOAD;
                        elsif state_req = '1' or snap /= last_snap or period_cnt >= PERIOD_CYC then
                            buf(0 to 2) <= (SYNC, T_STATE, x"09");
                            buf(3) <= x"01";                           -- versao do protocolo
                            buf(4 to 10) <= snap;
                            buf(11) <= std_logic_vector(seq + 1);
                            seq <= seq + 1; last_snap <= snap;
                            buf_len <= 12; state_req <= '0'; period_cnt <= 0; ts <= T_LOAD;
                        end if;
                        t_idx <= 0; t_crc <= x"00";

                    when T_LOAD =>                                     -- proximo byte (ou CRC)
                        if t_idx < buf_len then
                            tx_byte <= buf(t_idx);
                            if t_idx > 0 then t_crc <= crc8_update(t_crc, buf(t_idx)); end if;
                        else
                            tx_byte <= t_crc;
                        end if;
                        tx_start <= '1'; ts <= T_WAIT_START;

                    when T_WAIT_START =>                               -- espera o UART aceitar
                        if tx_busy = '1' then ts <= T_WAIT_DONE; end if;

                    when T_WAIT_DONE =>
                        if tx_busy = '0' then
                            if t_idx = buf_len then ts <= T_IDLE;      -- CRC enviado: fim
                            else t_idx <= t_idx + 1; ts <= T_LOAD; end if;
                        end if;
                end case;
            end if;
        end if;
    end process;

end architecture;
