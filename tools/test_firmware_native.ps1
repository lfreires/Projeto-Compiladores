# Roda os testes unitários do firmware (ambiente `native`) num contêiner Linux.
# Necessário no Windows, que não tem compilador C++ nativo instalado; no Linux/CI basta
# `pio test -e native` dentro de firmware/esp32.
$ErrorActionPreference = "Stop"
$firmware = Resolve-Path (Join-Path $PSScriptRoot "..\firmware\esp32")
docker run --rm `
  -v "${firmware}:/fw" `
  -v perimeter-pio-core:/root/.platformio `
  -e PLATFORMIO_BUILD_DIR=/tmp/pio-build `
  -w /fw python:3.12 `
  sh -c "pip install -q --root-user-action=ignore platformio==6.1.18 && pio test -e native"
