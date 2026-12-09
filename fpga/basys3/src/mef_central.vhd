-- Maquina de estados da central: DESARMADA -> ATRASO -> ARMADA -> DISPARO.
--
-- Recebe ordens de arme/desarme dos botoes da placa e da ESP32 (pelo enlace UART). A decisao e
-- sempre daqui (a FPGA e a autoridade): a ESP32 so pede e recebe o resultado (res_*).
-- Prioridade: desarme > alarme > arme. Armar exige todas as zonas prontas e ao menos uma ativa.
--
-- Atuadores no DISPARO (decisao D-030):
--   qualquer zona em alarme (inclusive degradado) -> estrobo
--   alguma zona confirmada pelos dois sensores    -> tambem sirene e nevoa
--   sirene e estrobo ficam ligados ate o desarme; a nevoa liga por NEVOA_MAX_S (uma vez por
--   disparo, contada a partir da confirmacao).
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.perimeter_pkg.all;

entity mef_central is
    generic (
        NEVOA_MAX_S : positive := 15   -- tempo da bomba de nevoa por disparo confirmado
    );
    port (
        clk, rst     : in  std_logic;
        tick_1s      : in  std_logic;                     -- pulso de 1 ciclo a cada segundo
        -- Situacao das zonas
        al_zonas     : in  std_logic_vector(ZONES-1 downto 0);
        conf_zonas   : in  std_logic_vector(ZONES-1 downto 0);  -- alarme confirmado (AL_NORMAL)
        deg_zonas    : in  std_logic_vector(ZONES-1 downto 0);
        pronta_zonas : in  std_logic_vector(ZONES-1 downto 0);
        en_zonas     : in  std_logic_vector(ZONES-1 downto 0);
        -- Ordens (pulsos de 1 ciclo, ja sincronizados)
        arm_local    : in  std_logic;                     -- botao ARMAR
        disarm_local : in  std_logic;                     -- botao DESARMAR
        cmd_valid    : in  std_logic;                     -- ordem vinda da ESP32
        cmd_disarm   : in  std_logic;                     -- '0' = ARM, '1' = DISARM
        atraso_sel   : in  std_logic_vector(1 downto 0);  -- 00:0 s 01:10 s 10:30 s 11:120 s
        -- Resultado da ordem da ESP32 (1 ciclo depois de cmd_valid)
        res_valid    : out std_logic;
        res_ok       : out std_logic;
        res_reason   : out std_logic_vector(1 downto 0);  -- R_* do pacote
        -- Estado
        central      : out std_logic_vector(1 downto 0);  -- C_* (codigo do contrato)
        armada       : out std_logic;                     -- para as zonas: ARMADA ou DISPARO
        seg_rest     : out std_logic_vector(6 downto 0);  -- contagem do ATRASO (0..120 s)
        zona_prio    : out std_logic_vector(1 downto 0);  -- zona mostrada no display (0..3)
        recusa       : out std_logic;                     -- ultimo arme recusado
        -- Atuadores (so em DISPARO; ver regra no cabecalho)
        sirene, estrobo, nevoa : out std_logic
    );
end entity;

architecture rtl of mef_central is
    type state_t is (DESARMADA, ATRASO, ARMADA_ST, DISPARO);
    signal st         : state_t := DESARMADA;
    signal seg_cnt    : natural range 0 to 120 := 0;
    signal nevoa_cnt  : natural range 0 to NEVOA_MAX_S := 0;
    signal recusa_r   : std_logic := '0';
    signal confirmado : std_logic := '0';   -- este disparo ja teve confirmacao (liga a sirene)
    signal res_v, res_o : std_logic := '0';
    signal res_r      : std_logic_vector(1 downto 0) := R_OK;
    signal pode_armar : std_logic;
    signal arm_req, disarm_req : std_logic;

    function delay_s(sel : std_logic_vector(1 downto 0)) return natural is
    begin
        case sel is
            when "00"   => return 0;
            when "01"   => return 10;
            when "10"   => return 30;
            when others => return 120;
        end case;
    end function;
begin

    pode_armar <= '1' when en_zonas /= "0000" and pronta_zonas = "1111" else '0';
    arm_req    <= arm_local or (cmd_valid and not cmd_disarm);
    disarm_req <= disarm_local or (cmd_valid and cmd_disarm);

    process(clk)
    begin
        if rising_edge(clk) then
            if rst = '1' then
                st <= DESARMADA; seg_cnt <= 0; nevoa_cnt <= 0; recusa_r <= '0'; confirmado <= '0';
                res_v <= '0'; res_o <= '0'; res_r <= R_OK;
            else
                -- Resposta a ordem remota: decidida no mesmo ciclo da transicao.
                res_v <= cmd_valid;
                if cmd_valid = '1' then
                    res_o <= '0';
                    if cmd_disarm = '1' then
                        if st = DESARMADA then res_r <= R_ALREADY_IN_STATE;
                        else res_o <= '1'; res_r <= R_OK; end if;
                    else
                        if st = ATRASO or st = ARMADA_ST then res_r <= R_ALREADY_IN_STATE;
                        elsif st = DISPARO or pode_armar = '0' then res_r <= R_NOT_ALLOWED;
                        else res_o <= '1'; res_r <= R_OK; end if;
                    end if;
                end if;

                case st is
                    when DESARMADA =>
                        nevoa_cnt <= 0; confirmado <= '0';
                        if disarm_req = '1' then
                            recusa_r <= '0';
                        elsif arm_req = '1' then
                            if pode_armar = '1' then
                                recusa_r <= '0';
                                seg_cnt  <= delay_s(atraso_sel);
                                if atraso_sel = "00" then st <= ARMADA_ST; else st <= ATRASO; end if;
                            else
                                recusa_r <= '1';
                            end if;
                        end if;

                    when ATRASO =>
                        if disarm_req = '1' then
                            seg_cnt <= 0; st <= DESARMADA;
                        elsif tick_1s = '1' then
                            if seg_cnt <= 1 then
                                seg_cnt <= 0;
                                if pode_armar = '1' then st <= ARMADA_ST;
                                else recusa_r <= '1'; st <= DESARMADA; end if;
                            else
                                seg_cnt <= seg_cnt - 1;
                            end if;
                        end if;

                    when ARMADA_ST =>
                        if disarm_req = '1' then
                            st <= DESARMADA;
                        elsif al_zonas /= "0000" then
                            st <= DISPARO;
                            if conf_zonas /= "0000" then
                                confirmado <= '1'; nevoa_cnt <= NEVOA_MAX_S;
                            end if;
                        end if;

                    when DISPARO =>
                        if disarm_req = '1' then
                            nevoa_cnt <= 0; confirmado <= '0'; st <= DESARMADA;
                        elsif confirmado = '0' and conf_zonas /= "0000" then
                            confirmado <= '1'; nevoa_cnt <= NEVOA_MAX_S;  -- confirmou depois
                        elsif tick_1s = '1' and nevoa_cnt > 0 then
                            nevoa_cnt <= nevoa_cnt - 1;
                        end if;
                end case;
            end if;
        end if;
    end process;

    -- Zona mostrada: primeira em alarme; senao, primeira degradada; senao, zona 1.
    process(al_zonas, deg_zonas)
    begin
        zona_prio <= "00";
        for z in ZONES-1 downto 0 loop
            if deg_zonas(z) = '1' then zona_prio <= std_logic_vector(to_unsigned(z, 2)); end if;
        end loop;
        for z in ZONES-1 downto 0 loop
            if al_zonas(z) = '1' then zona_prio <= std_logic_vector(to_unsigned(z, 2)); end if;
        end loop;
    end process;

    with st select central <=
        C_DESARMADA when DESARMADA,
        C_ATRASO    when ATRASO,
        C_ARMADA    when ARMADA_ST,
        C_DISPARO   when DISPARO;

    armada     <= '1' when st = ARMADA_ST or st = DISPARO else '0';
    seg_rest   <= std_logic_vector(to_unsigned(seg_cnt, 7));
    recusa     <= recusa_r;
    res_valid  <= res_v;
    res_ok     <= res_o;
    res_reason <= res_r;
    sirene     <= '1' when st = DISPARO and confirmado = '1' else '0';
    estrobo    <= '1' when st = DISPARO else '0';
    nevoa      <= '1' when st = DISPARO and nevoa_cnt > 0 else '0';

end architecture;
