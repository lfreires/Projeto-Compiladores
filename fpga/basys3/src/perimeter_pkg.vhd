-- Tipos, codigos e funcoes compartilhados pela central perimetrica (Basys 3).
--
-- Os codigos de estado seguem o contrato FPGA <-> ESP32 v1 (contracts/fpga/README.md, sec. 3.1),
-- que por sua vez segue o contrato MQTT: o que a FPGA decide chega ao painel sem traducao.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

package perimeter_pkg is

    constant ZONES : positive := 4;

    -- Estado de cada zona (3 bits) - mesmo codigo do quadro STATE.
    constant Z_ISOLADA   : std_logic_vector(2 downto 0) := "000";
    constant Z_MONITORA  : std_logic_vector(2 downto 0) := "001";
    constant Z_VIGIA     : std_logic_vector(2 downto 0) := "010";
    constant Z_CONFIRMA  : std_logic_vector(2 downto 0) := "011";
    constant Z_AL_NORMAL : std_logic_vector(2 downto 0) := "100";
    constant Z_AL_DEG    : std_logic_vector(2 downto 0) := "101";

    -- Estado da central (2 bits) - codigo do quadro STATE.
    constant C_DESARMADA : std_logic_vector(1 downto 0) := "00";
    constant C_ARMADA    : std_logic_vector(1 downto 0) := "01";
    constant C_ATRASO    : std_logic_vector(1 downto 0) := "10";
    constant C_DISPARO   : std_logic_vector(1 downto 0) := "11";

    -- Modo de teste por zona (chaves SW8..SW10): injeta leituras sem mexer nos sensores.
    constant T_NORMAL    : std_logic_vector(2 downto 0) := "000";
    constant T_SO_A      : std_logic_vector(2 downto 0) := "001"; -- so o sensor A
    constant T_SO_B      : std_logic_vector(2 downto 0) := "010"; -- so o sensor B
    constant T_AMBOS     : std_logic_vector(2 downto 0) := "011"; -- confirmacao (A e B)
    constant T_A_FALHA   : std_logic_vector(2 downto 0) := "100"; -- A + falha (alarme degradado)
    constant T_FALHA     : std_logic_vector(2 downto 0) := "101"; -- falha sem evidencia
    constant T_REPOUSO   : std_logic_vector(2 downto 0) := "110"; -- repouso forcado

    -- Comando recebido da ESP32 e resposta da central (contrato sec. 3.2).
    constant R_OK               : std_logic_vector(1 downto 0) := "00";
    constant R_ALREADY_IN_STATE : std_logic_vector(1 downto 0) := "01";
    constant R_NOT_ALLOWED      : std_logic_vector(1 downto 0) := "10";

    -- Quantos ciclos de clock cabem em `ms` milissegundos (minimo 1).
    function ms_to_cycles(clk_hz : positive; ms : natural) return natural;

    -- CRC-8/SMBUS (polinomio 0x07, inicio 0x00): atualiza com um byte.
    function crc8_update(crc : std_logic_vector(7 downto 0); data : std_logic_vector(7 downto 0))
        return std_logic_vector;

end package perimeter_pkg;

package body perimeter_pkg is

    function ms_to_cycles(clk_hz : positive; ms : natural) return natural is
        variable cycles : natural;
    begin
        cycles := (clk_hz / 1000) * ms;
        if cycles = 0 and ms > 0 then
            return 1;
        end if;
        return cycles;
    end function;

    function crc8_update(crc : std_logic_vector(7 downto 0); data : std_logic_vector(7 downto 0))
        return std_logic_vector is
        variable c : std_logic_vector(7 downto 0);
    begin
        c := crc xor data;
        for i in 0 to 7 loop
            if c(7) = '1' then
                c := (c(6 downto 0) & '0') xor x"07";
            else
                c := c(6 downto 0) & '0';
            end if;
        end loop;
        return c;
    end function;

end package body perimeter_pkg;
