-- Driver do sensor ultrassonico HC-SR04 (zona 2).
--
-- A cada MEAS_PERIOD_US: pulso TRIG de 10 us, mede o ECHO e compara com o limiar de distancia.
-- Sem ECHO (desligado) ou ECHO preso em '1' por FAULT_LIMIT medicoes seguidas -> fault = '1'.
-- ATENCAO: o ECHO do HC-SR04 sai em 5 V; use divisor resistivo para 3,3 V (docs/hardware).
library ieee;
use ieee.std_logic_1164.all;

entity hcsr04 is
    generic (
        CLK_HZ          : positive := 100_000_000;
        TRIG_US         : positive := 10;
        WAIT_ECHO_US    : positive := 5_000;   -- ECHO nao subiu: sensor ausente
        DIST_LIMIT_US   : positive := 290;     -- ~5 cm (58 us por cm); parede da bancada a ~7 cm
        ECHO_STUCK_US   : positive := 50_000;  -- ECHO alto demais: travado
        MEAS_PERIOD_US  : positive := 60_000;
        FAULT_LIMIT     : positive := 2
    );
    port (
        clk      : in  std_logic;
        rst      : in  std_logic;
        echo     : in  std_logic;   -- pino ECHO (ja em 3,3 V)
        trig     : out std_logic;   -- pino TRIG
        detected : out std_logic;   -- objeto mais perto que o limiar
        fault    : out std_logic    -- sensor sem resposta ou travado
    );
end entity;

architecture rtl of hcsr04 is
    constant CYC_US       : positive := CLK_HZ / 1_000_000;
    constant TRIG_CYC     : positive := TRIG_US * CYC_US;
    constant WAIT_CYC     : positive := WAIT_ECHO_US * CYC_US;
    constant LIMIT_CYC    : positive := DIST_LIMIT_US * CYC_US;
    constant STUCK_CYC    : positive := ECHO_STUCK_US * CYC_US;
    constant PERIOD_CYC   : positive := MEAS_PERIOD_US * CYC_US;

    type state_t is (S_TRIG, S_WAIT_ECHO, S_MEASURE, S_IDLE);
    signal state      : state_t := S_TRIG;
    signal echo_ff1, echo_s : std_logic := '0';
    signal cnt        : natural range 0 to PERIOD_CYC := 0;  -- tempo dentro do estado
    signal period_cnt : natural range 0 to PERIOD_CYC := 0;  -- tempo desde o ultimo TRIG
    signal bad        : natural range 0 to FAULT_LIMIT := 0; -- medicoes invalidas seguidas
    signal det_r, fault_r : std_logic := '0';
begin

    process(clk)
        -- Medicao invalida: conta e, no limite, acusa falha.
        procedure invalid is
        begin
            if bad < FAULT_LIMIT then
                bad <= bad + 1;
            end if;
            if bad >= FAULT_LIMIT - 1 then
                fault_r <= '1';
                det_r   <= '0';
            end if;
        end procedure;
    begin
        if rising_edge(clk) then
            if rst = '1' then
                state <= S_TRIG; cnt <= 0; period_cnt <= 0; bad <= 0;
                echo_ff1 <= '0'; echo_s <= '0'; det_r <= '0'; fault_r <= '0';
            else
                echo_ff1 <= echo;
                echo_s   <= echo_ff1;
                if period_cnt < PERIOD_CYC then
                    period_cnt <= period_cnt + 1;
                end if;

                case state is
                    when S_TRIG =>
                        if cnt >= TRIG_CYC - 1 then
                            cnt <= 0; state <= S_WAIT_ECHO;
                        else
                            cnt <= cnt + 1;
                        end if;

                    when S_WAIT_ECHO =>
                        if echo_s = '1' then
                            cnt <= 0; state <= S_MEASURE;
                        elsif cnt >= WAIT_CYC - 1 then
                            invalid; state <= S_IDLE;
                        else
                            cnt <= cnt + 1;
                        end if;

                    when S_MEASURE =>
                        if echo_s = '0' then
                            bad <= 0; fault_r <= '0';
                            if cnt <= LIMIT_CYC then det_r <= '1'; else det_r <= '0'; end if;
                            state <= S_IDLE;
                        elsif cnt >= STUCK_CYC - 1 then
                            invalid; state <= S_IDLE;
                        else
                            cnt <= cnt + 1;
                        end if;

                    when S_IDLE =>
                        if period_cnt >= PERIOD_CYC - 1 then
                            period_cnt <= 0; cnt <= 0; state <= S_TRIG;
                        end if;
                end case;
            end if;
        end if;
    end process;

    trig     <= '1' when state = S_TRIG else '0';
    detected <= det_r;
    fault    <= fault_r;

end architecture;
