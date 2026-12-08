-- Gerado por tools/fpga_protocol.py (referencia independente do contrato). Nao editar.
library ieee;
use ieee.std_logic_1164.all;

package protocol_vectors_pkg is
    type byte_array is array (natural range <>) of std_logic_vector(7 downto 0);

    constant CRC_CHECK_IN  : byte_array := (x"31", x"32", x"33", x"34", x"35", x"36", x"37", x"38", x"39");
    constant CRC_CHECK_OUT : std_logic_vector(7 downto 0) := x"F4";

    -- Retrato P1: entradas do esp_link e o STATE esperado (seq = 1)
    constant P1_CENTRAL : std_logic_vector(1 downto 0) := "01";
    constant P1_DEGRADED : std_logic := '0';
    constant P1_TEST : std_logic := '0';
    constant P1_ZONES : std_logic_vector(11 downto 0) := "010010010010";
    constant P1_AL : std_logic_vector(3 downto 0) := "0000";
    constant P1_DEG : std_logic_vector(3 downto 0) := "0000";
    constant P1_FAULT : std_logic_vector(3 downto 0) := "0000";
    constant P1_SA : std_logic_vector(3 downto 0) := "0000";
    constant P1_SB : std_logic_vector(3 downto 0) := "0000";
    constant P1_FRAME : byte_array := (x"A5", x"01", x"09", x"01", x"01", x"22", x"22", x"00", x"00", x"0F", x"0F", x"01", x"A6");

    -- Retrato P2: entradas do esp_link e o STATE esperado (seq = 2)
    constant P2_CENTRAL : std_logic_vector(1 downto 0) := "11";
    constant P2_DEGRADED : std_logic := '1';
    constant P2_TEST : std_logic := '1';
    constant P2_ZONES : std_logic_vector(11 downto 0) := "101000011100";
    constant P2_AL : std_logic_vector(3 downto 0) := "1011";
    constant P2_DEG : std_logic_vector(3 downto 0) := "1100";
    constant P2_FAULT : std_logic_vector(3 downto 0) := "0100";
    constant P2_SA : std_logic_vector(3 downto 0) := "0011";
    constant P2_SB : std_logic_vector(3 downto 0) := "1001";
    constant P2_FRAME : byte_array := (x"A5", x"01", x"09", x"01", x"0F", x"34", x"50", x"CB", x"04", x"3F", x"9F", x"02", x"7B");

    -- Comandos que a ESP32 manda e as respostas esperadas
    constant CMD_ARM_T1     : byte_array := (x"A5", x"81", x"02", x"01", x"00", x"E4");
    constant CMD_ARM_T1_BAD : byte_array := (x"A5", x"81", x"02", x"01", x"00", x"1B");
    constant CMD_DISARM_T2  : byte_array := (x"A5", x"81", x"02", x"02", x"01", x"DC");
    constant STATE_REQ      : byte_array := (x"A5", x"82", x"00", x"9C");
    constant ACK_T1         : byte_array := (x"A5", x"02", x"01", x"01", x"C4");
    constant ACK_T2         : byte_array := (x"A5", x"02", x"01", x"02", x"CD");
    -- T1: ARM confirmado, central ARMADA | T2: DISARM recusado (not_allowed), DISPARO
    constant RESULT_T1      : byte_array := (x"A5", x"03", x"04", x"01", x"01", x"00", x"01", x"8E");
    constant RESULT_T2      : byte_array := (x"A5", x"03", x"04", x"02", x"02", x"02", x"03", x"2D");

end package;
