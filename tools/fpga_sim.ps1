# Simula os testbenches da FPGA e confere a sintese com GHDL, num conteiner (nao precisa do Vivado).
#   .\tools\fpga_sim.ps1
$fpga = Resolve-Path (Join-Path $PSScriptRoot "..\fpga\basys3")
docker run --rm -v "${fpga}:/w" -w /w ghdl/ghdl:5.0.1-mcode-ubuntu-24.04 sh sim/run.sh
exit $LASTEXITCODE
