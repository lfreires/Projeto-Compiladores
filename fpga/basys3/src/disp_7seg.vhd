-- Display de 7 segmentos da Basys 3 (4 digitos multiplexados, ativos em '0').
--
--   d---  desarmada          d-Er  arme recusado      dU-z  desarmada com zona z degradada
--   A030  atraso (segundos)  A---  armada              AU-z  armada com zona z degradada
--   AL-z  disparo pela zona z                          UA-z  disparo degradado
-- O ponto do digito da direita acende com o modo de teste ativo.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.perimeter_pkg.all;

entity disp_7seg is
    port (
        clk, rst  : in  std_logic;
        central   : in  std_logic_vector(1 downto 0);   -- C_* do pacote
        degradado : in  std_logic;
        teste     : in  std_logic;
        recusa    : in  std_logic;
        seg_rest  : in  std_logic_vector(6 downto 0);
        zona      : in  std_logic_vector(1 downto 0);   -- 0..3 = zona 1..4
        seg       : out std_logic_vector(6 downto 0);   -- CA..CG
        dp        : out std_logic;
        an        : out std_logic_vector(3 downto 0)
    );
end entity;

architecture rtl of disp_7seg is
    subtype glyph is std_logic_vector(6 downto 0);     -- (CG CF CE CD CC CB CA), ativo baixo
    constant G_A : glyph := "0001000";  constant G_D : glyph := "0100001";
    constant G_U : glyph := "1000001";  constant G_L : glyph := "1000111";
    constant G_E : glyph := "0000110";  constant G_R : glyph := "0101111";
    constant G_DASH : glyph := "0111111";

    type glyphs is array (0 to 9) of glyph;
    constant DIGITS : glyphs := ("1000000", "1111001", "0100100", "0110000", "0011001",
                                 "0010010", "0000010", "1111000", "0000000", "0010000");

    signal refresh : unsigned(17 downto 0) := (others => '0');   -- ~381 Hz por digito a 100 MHz
    signal d3, d2, d1, d0 : glyph;
begin

    process(clk)
    begin
        if rising_edge(clk) then
            if rst = '1' then refresh <= (others => '0'); else refresh <= refresh + 1; end if;
        end if;
    end process;

    process(central, degradado, recusa, seg_rest, zona)
        variable s : natural range 0 to 127;
        variable z : glyph;
    begin
        s := to_integer(unsigned(seg_rest));
        if s > 120 then s := 120; end if;
        z := DIGITS(to_integer(unsigned(zona)) + 1);
        d1 <= G_DASH;
        case central is
            when C_DESARMADA =>
                d3 <= G_D;
                if recusa = '1' then       d2 <= G_DASH; d1 <= G_E; d0 <= G_R;
                elsif degradado = '1' then d2 <= G_U;    d0 <= z;
                else                       d2 <= G_DASH; d0 <= G_DASH;
                end if;
            when C_ATRASO =>
                d3 <= G_A;
                d2 <= DIGITS(s / 100); d1 <= DIGITS((s / 10) mod 10); d0 <= DIGITS(s mod 10);
            when C_ARMADA =>
                d3 <= G_A;
                if degradado = '1' then d2 <= G_U; d0 <= z; else d2 <= G_DASH; d0 <= G_DASH; end if;
            when others =>                   -- C_DISPARO
                if degradado = '1' then d3 <= G_U; d2 <= G_A; else d3 <= G_A; d2 <= G_L; end if;
                d0 <= z;
        end case;
    end process;

    process(refresh, d3, d2, d1, d0, teste)
    begin
        dp <= '1';
        case refresh(17 downto 16) is
            when "00"   => an <= "1110"; seg <= d0; dp <= not teste;
            when "01"   => an <= "1101"; seg <= d1;
            when "10"   => an <= "1011"; seg <= d2;
            when others => an <= "0111"; seg <= d3;
        end case;
    end process;

end architecture;
