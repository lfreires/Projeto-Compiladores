# Gera o bitstream da Basys 3 com o Vivado 2018.2 (Block Design por padrao).
#   .\tools\fpga_build.ps1             Block Design + bitstream
#   .\tools\fpga_build.ps1 vhdl        top em VHDL puro + bitstream
#   .\tools\fpga_build.ps1 projeto     so cria o projeto e o Block Design (para abrir no Vivado)
#   .\tools\fpga_build.ps1 gravar      grava o ultimo bitstream na placa ligada pela USB
param([string]$Modo = "bd")
$candidatos = @("C:\Xilinx\Vivado\2018.2\bin\vivado.bat", "D:\Xilinx\Vivado\2018.2\bin\vivado.bat")
$vivado = $candidatos | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $vivado) { $vivado = (Get-Command vivado.bat -ErrorAction SilentlyContinue).Source }
if (-not $vivado) { Write-Error "Vivado 2018.2 nao encontrado (procurei em $($candidatos -join ', '))"; exit 1 }
$raiz = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
# O vivado.bat nao aceita espaco no caminho ("Projeto Newton"): usa uma juncao sem espaco.
if ($raiz -match " ") {
    $juncao = Join-Path $env:LOCALAPPDATA "newton-repo"
    if (-not (Test-Path $juncao)) { New-Item -ItemType Junction -Path $juncao -Target $raiz | Out-Null }
    $raiz = $juncao
}
$saida = Join-Path $raiz "fpga\basys3\build"
New-Item -ItemType Directory -Force $saida | Out-Null
Push-Location $saida
try {
    if ($Modo -eq "gravar") {
        & $vivado -mode batch -nojournal -source "$raiz\fpga\basys3\scripts\program.tcl"
    } else {
        & $vivado -mode batch -nojournal -source "$raiz\fpga\basys3\scripts\build.tcl" -tclargs $Modo
    }
    exit $LASTEXITCODE
} finally { Pop-Location }
