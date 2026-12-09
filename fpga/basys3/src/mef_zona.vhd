-- Maquina de estados de uma zona (mesma logica para as 4; muda so o par de sensores).
--
--   ISOLADA   zona desabilitada (chave EN = 0): cobertura reduzida, conta como degradada
--   MONITORA  central desarmada; faz o autodiagnostico (DIAG_MS) antes de liberar o arme
--   VIGIA     armada, sem evidencia
--   CONFIRMA  um sensor ativo: espera o outro por ate TCORR_MS
--   AL_NORMAL alarme confirmado pelos dois sensores
--   AL_DEG    alarme sem confirmacao no prazo ou com falha (degradado)
--
-- A degradacao vista em CONFIRMA/AL_DEG fica retida ate o operador reconhecer (botao ack_deg)
-- com a zona em repouso e sem falha.
library ieee;
use ieee.std_logic_1164.all;
use work.perimeter_pkg.all;

entity mef_zona is
    generic (
        CLK_HZ   : positive := 100_000_000;
        TCORR_MS : positive := 3_000;   -- janela para o segundo sensor confirmar
        DIAG_MS  : positive := 50       -- autodiagnostico ao entrar em MONITORA
    );
    port (
        clk         : in  std_logic;
        rst         : in  std_logic;
        en          : in  std_logic;    -- chave da zona (0 = isolada)
        central_arm : in  std_logic;    -- central armada (ARMADA ou DISPARO)
        a_q, b_q    : in  std_logic;    -- sensores qualificados
        f_q         : in  std_logic;    -- falha qualificada
        ack_deg     : in  std_logic;    -- reconhece a degradacao retida
        al          : out std_logic;    -- AL_Z: zona em alarme (CONFIRMA, AL_NORMAL, AL_DEG)
        deg         : out std_logic;    -- DEG_Z: zona degradada
        pronta      : out std_logic;    -- pode armar
        conf        : out std_logic;    -- alarme confirmado pelos dois sensores (AL_NORMAL)
        estado      : out std_logic_vector(2 downto 0)
    );
end entity;

architecture rtl of mef_zona is
    type state_t is (ISOLADA, MONITORA, VIGIA, CONFIRMA, AL_NORMAL, AL_DEG);
    constant TCORR_CYC : natural := ms_to_cycles(CLK_HZ, TCORR_MS);
    constant DIAG_CYC  : natural := ms_to_cycles(CLK_HZ, DIAG_MS);

    signal st, nx     : state_t := MONITORA;
    signal ab         : std_logic_vector(1 downto 0);
    signal tcorr_cnt  : natural range 0 to TCORR_CYC := 0;
    signal diag_cnt   : natural range 0 to DIAG_CYC := 0;
    signal diag_ok    : std_logic := '0';
    signal deg_retido : std_logic := '0';
begin

    ab <= a_q & b_q;

    -- Proximo estado.
    process(st, en, central_arm, diag_ok, ab, f_q, tcorr_cnt)
    begin
        nx <= st;
        if en = '0' then
            nx <= ISOLADA;
        else
            case st is
                when ISOLADA =>
                    if central_arm = '0' then nx <= MONITORA; end if;
                when MONITORA =>
                    if central_arm = '1' and diag_ok = '1' and ab = "00" then nx <= VIGIA; end if;
                when VIGIA =>
                    if central_arm = '0' then          nx <= MONITORA;
                    elsif f_q = '1' and ab /= "00" then nx <= AL_DEG;
                    elsif ab = "11" then                nx <= AL_NORMAL;
                    elsif ab /= "00" and f_q = '0' then nx <= CONFIRMA;
                    end if;
                when CONFIRMA =>
                    if central_arm = '0' then          nx <= MONITORA;
                    elsif f_q = '1' then                nx <= AL_DEG;
                    elsif ab = "11" then                nx <= AL_NORMAL;
                    elsif tcorr_cnt >= TCORR_CYC then   nx <= AL_DEG;
                    end if;
                when AL_NORMAL =>
                    if central_arm = '0' then          nx <= MONITORA;
                    elsif f_q = '1' then                nx <= AL_DEG;
                    end if;
                when AL_DEG =>
                    if central_arm = '0' then nx <= MONITORA; end if;
            end case;
        end if;
    end process;

    -- Registradores: estado, janela de correlacao, autodiagnostico e degradacao retida.
    process(clk)
    begin
        if rising_edge(clk) then
            if rst = '1' then
                st <= MONITORA; tcorr_cnt <= 0; diag_cnt <= 0; diag_ok <= '0'; deg_retido <= '0';
            else
                st <= nx;

                if nx = ISOLADA or (st = ISOLADA and nx = MONITORA) then
                    diag_cnt <= 0; diag_ok <= '0';
                elsif st = MONITORA then
                    if diag_cnt < DIAG_CYC then diag_cnt <= diag_cnt + 1; else diag_ok <= '1'; end if;
                end if;

                if st = CONFIRMA and nx = CONFIRMA then
                    if tcorr_cnt < TCORR_CYC then tcorr_cnt <= tcorr_cnt + 1; end if;
                else
                    tcorr_cnt <= 0;
                end if;

                if nx = AL_DEG then
                    deg_retido <= '1';
                elsif st = MONITORA and ack_deg = '1' and diag_ok = '1' and ab = "00" and f_q = '0' then
                    deg_retido <= '0';
                end if;
            end if;
        end if;
    end process;

    -- Saidas (dependem so do estado e das flags registradas).
    al     <= '1' when st = CONFIRMA or st = AL_NORMAL or st = AL_DEG else '0';
    deg    <= '1' when st = ISOLADA or st = AL_DEG or deg_retido = '1'
                       or (f_q = '1' and (st = MONITORA or st = VIGIA)) else '0';
    conf   <= '1' when st = AL_NORMAL else '0';
    pronta <= '1' when st = ISOLADA or st = VIGIA
                       or (st = MONITORA and diag_ok = '1' and ab = "00") else '0';

    with st select estado <=
        Z_ISOLADA   when ISOLADA,
        Z_MONITORA  when MONITORA,
        Z_VIGIA     when VIGIA,
        Z_CONFIRMA  when CONFIRMA,
        Z_AL_NORMAL when AL_NORMAL,
        Z_AL_DEG    when AL_DEG;

end architecture;
