# /// script
# requires-python = ">=3.12"
# ///
"""Desenhos de montagem "estilo protoboard" (SVG) a partir dos pinos do XDC da Basys 3.

Cada figura mostra o Pmod da Basys 3 (embaixo, à esquerda), os módulos encaixados na protoboard
(em cima), os barramentos de alimentação e um fio colorido por sinal. O pino de cada sinal vem do
comentário do XDC ("JA1", "XA8"...), então o desenho nunca diverge da pinagem real.

  uv run tools/hardware_diagrams.py          # regrava docs/hardware/img/*.svg
  uv run tools/hardware_diagrams.py --check  # falha se algum desenho estiver desatualizado
"""

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
XDC = ROOT / "fpga" / "basys3" / "constraints" / "basys3.xdc"
OUT = ROOT / "docs" / "hardware" / "img"

W, H = 1320, 900
RED, ORANGE, BLACK = "#d32f2f", "#ef6c00", "#263238"
SIGNAL = ["#1e88e5", "#43a047", "#8e24aa", "#00acc1", "#f9a825", "#ec407a", "#6d4c41", "#3949ab"]

# Geometria fixa (todas as figuras usam a mesma grade)
MOD_Y, MOD_H = 100, 92  # módulos; os pinos saem embaixo, em y = 202
BOARD = (500, 225, 770, 300)  # protoboard: x, y, largura, altura
BUS_Y = {"5v": 252, "gnd": 280, "3v3": 308}
BUS_X = (515, 1262)
LANE_Y0, LANE_STEP = 548, 15  # faixas horizontais dos fios de sinal
PMOD_X, PMOD_ROW = 84, (730, 766)  # pino 1 e as duas fileiras do conector
PITCH = 66


def xdc_pins() -> dict[str, tuple[str, str]]:
    """sinal -> (pino do Pmod, pino da FPGA), lido do XDC."""
    found = {}
    pattern = re.compile(r"PACKAGE_PIN (\w+).*\[get_ports (\w+)\]\s*;#\s*([A-Z]+\d+)")
    for line in XDC.read_text(encoding="utf-8").splitlines():
        if m := pattern.search(line):
            found[m.group(2)] = (m.group(3), m.group(1))
    return found


@dataclass
class Fig:
    title: str
    subtitle: str
    pmod: str
    pins: dict
    body: list[str] = field(default_factory=list)
    wires: list[str] = field(default_factory=list)
    at: dict[str, tuple[float, float]] = field(default_factory=dict)
    lanes: list[tuple[float, str, str, str]] = field(default_factory=list)
    next_x: float = BUS_X[0]

    def add(self, svg: str) -> None:
        self.body.append(svg)

    def svg(self) -> str:
        self._route_signals()
        head = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" '
            f'height="{H}" font-family="Segoe UI, Arial, sans-serif">'
            f'<rect width="{W}" height="{H}" fill="#f7f9fb"/>'
            f'<text x="24" y="42" font-size="26" font-weight="700" fill="#1b2a36">'
            f"{self.title}</text>"
            f'<text x="24" y="70" font-size="15" fill="#546e7a">{self.subtitle}</text>'
        )
        return "\n".join([head, *self.body, *self.wires, legend(), "</svg>"]) + "\n"

    # --- fios ----------------------------------------------------------------------------------

    def path(self, points: list[tuple[float, float]], color: str, dot_end: bool = True) -> None:
        """Fio em ângulo reto com cantos arredondados (como jumpers bem arrumados)."""
        d = f"M{points[0][0]},{points[0][1]}"
        for i in range(1, len(points) - 1):
            (x0, y0), (x1, y1), (x2, y2) = points[i - 1], points[i], points[i + 1]
            r = min(10.0, (abs(x1 - x0) + abs(y1 - y0)) / 2, (abs(x2 - x1) + abs(y2 - y1)) / 2)
            sx, sy = (x1 > x0) - (x1 < x0), (y1 > y0) - (y1 < y0)
            tx, ty = (x2 > x1) - (x2 < x1), (y2 > y1) - (y2 < y1)
            d += f" L{x1 - sx * r},{y1 - sy * r} Q{x1},{y1} {x1 + tx * r},{y1 + ty * r}"
        d += f" L{points[-1][0]},{points[-1][1]}"
        self.wires.append(
            f'<path d="{d}" fill="none" stroke="#0000002a" stroke-width="8" '
            f'stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="4.5" '
            f'stroke-linecap="round" stroke-linejoin="round"/>'
        )
        for x, y in [points[0], points[-1]] if dot_end else [points[0]]:
            self.wires.append(
                f'<circle cx="{x}" cy="{y}" r="4.5" fill="{color}" stroke="#fff" '
                f'stroke-width="1.2"/>'
            )

    def drop(self, anchor: str, bus: str, color: str) -> None:
        """Pino de módulo descendo reto até o barramento."""
        x, y = self.at[anchor]
        self.path([(x, y), (x, BUS_Y[bus])], color)

    def signal(self, name: str, target: str, color: str) -> None:
        """Sinal do Pmod (pino lido do XDC) até uma âncora; o traçado sai em _route_signals."""
        pin = self.pins[name][0]
        self.lanes.append((self.pin_exit_x(pin), pin, target, color))

    def pin_exit_x(self, pin: str) -> float:
        n = int(pin[len(self.pmod) :])
        return PMOD_X + ((n - 1) % 6) * PITCH + (PITCH / 2 if n >= 7 else 0)

    def _route_signals(self) -> None:
        """Cada sinal ganha uma faixa; o mais à esquerda no conector usa a faixa mais alta."""
        for i, (exit_x, pin, target, color) in enumerate(sorted(self.lanes)):
            lane = LANE_Y0 + i * LANE_STEP
            px, py = self.at[pin]
            tx, ty = self.at[target]
            pts = [(px, py)]
            if px != exit_x:  # fileira de baixo: passa entre os pinos de cima
                pts += [(px, py - 18), (exit_x, py - 18)]
            pts += [(exit_x, lane), (tx, lane), (tx, ty)]
            self.path(pts, color)

    def pmod_power(self, rails: list[str]) -> None:
        """GND/3V3 da fileira de baixo do Pmod contornam por baixo e sobem pela direita."""
        routes = {
            "3v3": (f"{self.pmod}_3V3", 832, 1280, RED),
            "gnd": (f"{self.pmod}_GND", 848, 1298, BLACK),
        }
        for rail in rails:
            anchor, y, x, color = routes[rail]
            px, py = self.at[anchor]
            self.path([(px, py), (px, y), (x, y), (x, BUS_Y[rail]), (BUS_X[1], BUS_Y[rail])], color)


def legend() -> str:
    out, x = [], 24
    for color, label in (
        (RED, "3,3 V"),
        (ORANGE, "fonte externa"),
        (BLACK, "GND"),
        (SIGNAL[0], "sinal (uma cor por fio)"),
    ):
        out.append(
            f'<line x1="{x}" y1="{H - 16}" x2="{x + 28}" y2="{H - 16}" stroke="{color}" '
            f'stroke-width="6" stroke-linecap="round"/><text x="{x + 36}" y="{H - 11}" '
            f'font-size="13" fill="#37474f">{label}</text>'
        )
        x += 56 + len(label) * 7.5
    return "".join(out)


# --- peças --------------------------------------------------------------------------------------


def pmod(fig: Fig, used: dict[str, str]) -> None:
    """Conector Pmod 2x6 e a tabela dos pinos usados. used: sinal -> onde liga."""
    name = fig.pmod
    fig.add(
        f'<rect x="20" y="680" width="450" height="135" rx="14" fill="#2e5a3a"/>'
        f'<text x="38" y="806" font-size="15" font-weight="700" fill="#e8f5e9">'
        f"Basys 3 · Pmod {name}</text>"
        f'<rect x="{PMOD_X - 46}" y="{PMOD_ROW[0] - 22}" width="{PITCH * 5 + 72}" '
        f'height="{PMOD_ROW[1] - PMOD_ROW[0] + 44}" rx="6" fill="#1c1c1c"/>'
    )
    for row, numbers in (
        (PMOD_ROW[0], [1, 2, 3, 4, "GND", "3V3"]),
        (PMOD_ROW[1], [7, 8, 9, 10, "GND", "3V3"]),
    ):
        for col, n in enumerate(numbers):
            x = PMOD_X + col * PITCH
            if isinstance(n, int) or row == PMOD_ROW[1]:
                fig.at[f"{name}{n}" if isinstance(n, int) else f"{name}_{n}"] = (x, row)
            fill = {"GND": "#90a4ae", "3V3": "#ef9a9a"}.get(str(n), "#c9a227")
            fig.add(
                f'<rect x="{x - 12}" y="{row - 12}" width="24" height="24" rx="4" fill="{fill}"/>'
                f'<circle cx="{x}" cy="{row}" r="5" fill="#3e2723"/>'
                f'<text x="{x - 17}" y="{row + 4}" font-size="{12 if isinstance(n, int) else 9.5}" '
                f'font-weight="700" fill="#fff" text-anchor="end">{n}</text>'
            )
    rows = sorted(
        ((p, f, s) for s, (p, f) in fig.pins.items() if p.startswith(name) and s in used),
        key=lambda r: int(r[0][len(name) :]),
    )
    fig.add(
        f'<rect x="20" y="100" width="450" height="{44 + 24 * len(rows)}" rx="10" fill="#fff" '
        f'stroke="#cfd8dc"/><text x="36" y="128" font-size="13" font-weight="700" fill="#37474f">'
        f'Pino<tspan x="96">FPGA</tspan><tspan x="150">Sinal no VHDL</tspan>'
        f'<tspan x="282">Liga em</tspan></text>'
    )
    for i, (p, f, s) in enumerate(rows):
        fig.add(
            f'<text x="36" y="{154 + 24 * i}" font-size="13.5" fill="#263238">'
            f'<tspan font-weight="700">{p}</tspan><tspan x="96">{f}</tspan>'
            f'<tspan x="150" font-family="Consolas, monospace">{s}</tspan>'
            f'<tspan x="282">{used[s]}</tspan></text>'
        )


def breadboard(fig: Fig, buses: dict[str, str]) -> None:
    """Protoboard com os barramentos pedidos. buses: nome -> rótulo."""
    x, y, w, h = BOARD
    fig.add(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#fdfdfb" '
        f'stroke="#cfd8dc" stroke-width="2"/>'
    )
    colors = {"5v": ORANGE, "gnd": "#1565c0", "3v3": RED}
    for bus, label in buses.items():
        by = BUS_Y[bus]
        fig.add(
            f'<rect x="{BUS_X[0]}" y="{by - 8}" width="{BUS_X[1] - BUS_X[0]}" height="16" '
            f'rx="4" fill="{colors[bus]}14"/><line x1="{BUS_X[0]}" y1="{by}" x2="{BUS_X[1]}" '
            f'y2="{by}" stroke="{colors[bus]}" stroke-width="2.5"/>'
            f'<text x="{BUS_X[1] - 6}" y="{by - 11}" font-size="11.5" font-weight="700" '
            f'fill="{colors[bus]}" text-anchor="end">{label}</text>'
        )
    for gy in range(338, y + h - 10, 20):  # furos da área dos componentes
        for gx in range(x + 22, x + w - 10, 20):
            fig.add(f'<circle cx="{gx}" cy="{gy}" r="2" fill="#dfe4e7"/>')


def module(
    fig: Fig,
    key: str,
    w: float,
    title: str,
    detail: str,
    pins: list[str],
    color: str = "#1565c0",
    gap: float = 18,
) -> None:
    """Placa de módulo encaixada no topo; pinos embaixo (âncoras key.PINO)."""
    x = fig.next_x
    fig.next_x = x + w + gap
    fig.add(
        f'<rect x="{x}" y="{MOD_Y}" width="{w}" height="{MOD_H}" rx="9" fill="{color}" '
        f'stroke="#0d2b45" stroke-width="1.5"/><text x="{x + w / 2}" y="{MOD_Y + 28}" '
        f'font-size="15" font-weight="700" fill="#fff" text-anchor="middle">{title}</text>'
        f'<text x="{x + w / 2}" y="{MOD_Y + 47}" font-size="11.5" fill="#e3f2fd" '
        f'text-anchor="middle">{detail}</text>'
    )
    step = w / (len(pins) + 1)
    for i, pin in enumerate(pins, start=1):
        px = x + i * step
        fig.at[f"{key}.{pin}"] = (px, MOD_Y + MOD_H + 10)
        fig.add(
            f'<rect x="{px - 5}" y="{MOD_Y + MOD_H - 16}" width="10" height="26" rx="2" '
            f'fill="#b0bec5"/><text x="{px}" y="{MOD_Y + MOD_H - 21}" font-size="10.5" '
            f'font-weight="700" fill="#fff" text-anchor="middle">{pin}</text>'
        )


def resistor(fig: Fig, key: str, x: float, y: float, label: str, vertical: bool = True) -> None:
    """Resistor de 68 px; âncoras key.a (cima/esquerda) e key.b (baixo/direita)."""
    if vertical:
        fig.at[f"{key}.a"], fig.at[f"{key}.b"] = (x, y - 34), (x, y + 34)
        fig.add(
            f'<line x1="{x}" y1="{y - 34}" x2="{x}" y2="{y + 34}" '
            'stroke="#90a4ae" stroke-width="3"/>'
            f'<rect x="{x - 8}" y="{y - 19}" width="16" height="38" rx="6" '
            'fill="#d7b98e" stroke="#8d6e63"/>'
            f'<text x="{x + 14}" y="{y + 5}" font-size="12.5" fill="#37474f">{label}</text>'
        )
    else:
        fig.at[f"{key}.a"], fig.at[f"{key}.b"] = (x - 34, y), (x + 34, y)
        fig.add(
            f'<line x1="{x - 34}" y1="{y}" x2="{x + 34}" y2="{y}" '
            'stroke="#90a4ae" stroke-width="3"/>'
            f'<rect x="{x - 19}" y="{y - 8}" width="38" height="16" rx="6" '
            'fill="#d7b98e" stroke="#8d6e63"/>'
            f'<text x="{x}" y="{y - 13}" font-size="12.5" fill="#37474f" '
            f'text-anchor="middle">{label}</text>'
        )


def npn(fig: Fig, key: str, x: float, y: float, label: str) -> None:
    """Transistor NPN (TO-92, face plana à frente); pernas C, B, E terminam em y + 52."""
    fig.add(
        f'<path d="M{x - 22},{y + 24} L{x - 22},{y} '
        f'A22,22 0 0 1 {x + 22},{y} L{x + 22},{y + 24} Z" '
        f'fill="#37474f"/><text x="{x - 28}" y="{y + 8}" font-size="12" fill="#37474f" '
        f'text-anchor="end">{label}</text>'
    )
    for dx, leg in ((-12, "C"), (0, "B"), (12, "E")):
        fig.at[f"{key}.{leg}"] = (x + dx, y + 52)
        fig.add(
            f'<line x1="{x + dx}" y1="{y + 24}" x2="{x + dx}" y2="{y + 52}" stroke="#90a4ae" '
            f'stroke-width="2.5"/><text x="{x + dx}" y="{y + 17}" font-size="9.5" fill="#fff" '
            f'text-anchor="middle">{leg}</text>'
        )


def note(fig: Fig, y: float, lines: list[str]) -> None:
    fig.add(
        f'<rect x="20" y="{y}" width="450" height="{16 + 20 * len(lines)}" rx="10" '
        f'fill="#fff8e1" stroke="#ffb300"/>'
    )
    for i, text in enumerate(lines):
        fig.add(f'<text x="34" y="{y + 25 + 20 * i}" font-size="13" fill="#4e342e">{text}</text>')


# --- figuras ------------------------------------------------------------------------------------


def zones_1_2(pins: dict) -> Fig:
    fig = Fig(
        "Zonas 1 e 2 → Pmod JA",
        "Zona 1: presença (PIR) + barreira óptica · Zona 2: porta (reed) + ultrassom (HC-SR04)",
        "JA",
        pins,
    )
    pmod(
        fig,
        {
            "z1_pir": "PIR · OUT",
            "z1_opt": "óptico · OUT",
            "z1_falha": "falha (opcional)",
            "z2_reed": "reed · B",
            "z2_echo": "divisor do ECHO",
            "z2_falha": "falha (opcional)",
            "z2_trig": "HC-SR04 · TRIG",
        },
    )
    breadboard(fig, {"5v": "+5 V ext.", "gnd": "GND", "3v3": "+3,3 V"})
    module(fig, "ps", 84, "Fonte 5 V", "externa", ["+", "−"], "#5d4037")
    module(fig, "pir", 134, "PIR HC-SR501", "presença", ["VCC", "OUT", "GND"])
    module(fig, "opt", 134, "Óptico FC-51", "ativo em 0", ["VCC", "GND", "OUT"], "#2e7d32")
    module(fig, "reed", 84, "Reed", "porta", ["A", "B"], "#6a1b9a")
    module(fig, "us", 176, "HC-SR04", "ultrassom (5 V)", ["VCC", "TRIG", "ECHO", "GND"], "#0277bd")
    fig.drop("ps.+", "5v", ORANGE)
    fig.drop("ps.−", "gnd", BLACK)
    fig.drop("pir.VCC", "5v", ORANGE)
    fig.drop("pir.GND", "gnd", BLACK)
    fig.drop("opt.VCC", "3v3", RED)
    fig.drop("opt.GND", "gnd", BLACK)
    fig.drop("reed.A", "3v3", RED)
    fig.drop("us.VCC", "5v", ORANGE)
    fig.drop("us.GND", "gnd", BLACK)
    # divisor do ECHO: ECHO -> 1 kΩ -> nó -> 2 kΩ -> GND; o nó vai ao JA7
    ex = fig.at["us.ECHO"][0]
    resistor(fig, "r1", ex, 380, "1 kΩ")
    resistor(fig, "r2", ex, 470, "2 kΩ")
    fig.at["node"] = (ex - 26, 425)
    fig.path([fig.at["us.ECHO"], fig.at["r1.a"]], SIGNAL[3])
    fig.path([fig.at["r1.b"], fig.at["r2.a"]], SIGNAL[3])
    fig.path([(ex, 425), fig.at["node"]], SIGNAL[3], dot_end=False)
    gx = fig.at["us.GND"][0] + 22
    fig.path([fig.at["r2.b"], (ex, 516), (gx, 516), (gx, BUS_Y["gnd"])], BLACK)
    fig.signal("z1_pir", "pir.OUT", SIGNAL[0])
    fig.signal("z1_opt", "opt.OUT", SIGNAL[1])
    fig.signal("z2_reed", "reed.B", SIGNAL[2])
    fig.signal("z2_echo", "node", SIGNAL[3])
    fig.signal("z2_trig", "us.TRIG", SIGNAL[4])
    fig.pmod_power(["3v3", "gnd"])
    note(
        fig,
        330,
        [
            "O ECHO sai em 5 V: o divisor 1 kΩ / 2 kΩ entrega",
            "~3,3 V ao JA7. Nunca ligue o ECHO direto na Basys 3.",
            "Fonte 5 V externa: o GND dela vai no GND comum.",
            "Falhas externas (JA3, JA8) são opcionais: soltas = 0.",
            "Reed: com a porta fechada o JA4 deve ler 0.",
        ],
    )
    return fig


def zones_3_4(pins: dict) -> Fig:
    fig = Fig(
        "Zonas 3 e 4 → Pmod JXADC",
        "Zona 3: vibração (SW-420) + IR reflexivo · Zona 4: som (KY-038) + toque (TTP223)",
        "XA",
        pins,
    )
    pmod(
        fig,
        {
            "z3_ir": "IR · OUT",
            "z3_falha": "falha (opcional)",
            "z4_mic": "KY-038 · D0",
            "z4_cap": "TTP223 · I/O",
            "z4_falha": "falha (opcional)",
            "z3_vib": "SW-420 · DO",
        },
    )
    breadboard(fig, {"gnd": "GND", "3v3": "+3,3 V"})
    fig.next_x = 540
    module(fig, "vib", 130, "SW-420", "vibração", ["VCC", "GND", "DO"], gap=24)
    module(
        fig,
        "ir",
        140,
        "IR FC-51",
        "reflexivo · ativo em 0",
        ["VCC", "GND", "OUT"],
        "#2e7d32",
        gap=24,
    )
    module(
        fig, "mic", 150, "KY-038", "som · use a saída D0", ["A0", "G", "+", "D0"], "#ad1457", gap=24
    )
    module(fig, "cap", 130, "TTP223", "toque", ["VCC", "I/O", "GND"], "#00838f")
    for mod, vcc, gnd in (
        ("vib", "VCC", "GND"),
        ("ir", "VCC", "GND"),
        ("mic", "+", "G"),
        ("cap", "VCC", "GND"),
    ):
        fig.drop(f"{mod}.{vcc}", "3v3", RED)
        fig.drop(f"{mod}.{gnd}", "gnd", BLACK)
    fig.signal("z3_ir", "ir.OUT", SIGNAL[1])
    fig.signal("z4_mic", "mic.D0", SIGNAL[2])
    fig.signal("z4_cap", "cap.I/O", SIGNAL[3])
    fig.signal("z3_vib", "vib.DO", SIGNAL[0])
    fig.pmod_power(["3v3", "gnd"])
    note(
        fig,
        330,
        [
            "Todos os módulos usam o 3,3 V do próprio Pmod.",
            "KY-038: ajuste o trimpot até o LED do módulo",
            "apagar em silêncio. A0 fica sem ligar.",
            "Falhas externas (XA2, XA7) são opcionais: soltas = 0.",
        ],
    )
    return fig


def esp32_link(pins: dict) -> Fig:
    fig = Fig(
        "ESP32 ↔ Basys 3 → Pmod JB",
        "UART 115200 8N1 + HEARTBEAT + MODO_DEGRADADO + reset da ESP32 pelo EN (via transistor)",
        "JB",
        pins,
    )
    pmod(
        fig,
        {
            "esp_rx": "ESP32 · GPIO17 (TX2)",
            "esp_tx": "ESP32 · GPIO16 (RX2)",
            "esp_hb": "ESP32 · GPIO4",
            "esp_deg": "ESP32 · GPIO34",
            "esp_rst": "1 kΩ → base do NPN",
        },
    )
    breadboard(fig, {"gnd": "GND"})
    fig.next_x = 560
    module(
        fig,
        "esp",
        600,
        "ESP32 DevKit",
        "alimentada pela própria USB",
        ["GPIO17", "GPIO16", "GPIO4", "GPIO34", "EN", "GND"],
        "#37474f",
    )
    fig.drop("esp.GND", "gnd", BLACK)
    en_x = fig.at["esp.EN"][0]
    npn(fig, "q", en_x + 12, 370, "BC547")
    resistor(fig, "rb", en_x - 40, 460, "1 kΩ", vertical=False)
    fig.path([fig.at["esp.EN"], fig.at["q.C"]], SIGNAL[6])
    fig.path([fig.at["rb.b"], (fig.at["q.B"][0], 460), fig.at["q.B"]], SIGNAL[5])
    ex = fig.at["q.E"][0]
    fig.path([fig.at["q.E"], (ex, 500), (ex + 50, 500), (ex + 50, BUS_Y["gnd"])], BLACK)
    fig.signal("esp_rx", "esp.GPIO17", SIGNAL[0])
    fig.signal("esp_tx", "esp.GPIO16", SIGNAL[1])
    fig.signal("esp_hb", "esp.GPIO4", SIGNAL[2])
    fig.signal("esp_deg", "esp.GPIO34", SIGNAL[3])
    fig.signal("esp_rst", "rb.a", SIGNAL[5])
    fig.pmod_power(["gnd"])
    note(
        fig,
        300,
        [
            "Os dois lados são 3,3 V: ligação direta, sem conversor.",
            "Não ligue o 3V3 do Pmod na ESP32: só o GND é comum.",
            "JB7 em 1 satura o NPN e puxa o EN para 0 (reset).",
            "SW15 ligada = a Basys 3 vigia o HEARTBEAT e",
            "reinicia a ESP32 travada (até 3 vezes).",
        ],
    )
    return fig


def actuators(pins: dict) -> Fig:
    fig = Fig(
        "Atuadores → Pmod JC",
        "Sirene, estrobo e bomba de névoa: sempre por transistor ou módulo de relé, "
        "nunca direto no pino",
        "JC",
        pins,
    )
    pmod(
        fig,
        {
            "sirene": "sirene (via TIP120)",
            "estrobo": "estrobo (via TIP120)",
            "nevoa": "relé da bomba (via TIP120)",
        },
    )
    breadboard(fig, {"5v": "+V carga", "gnd": "GND"})
    module(fig, "ps", 90, "Fonte", "5–12 V", ["+", "−"], "#5d4037", gap=30)
    fig.drop("ps.+", "5v", ORANGE)
    fig.drop("ps.−", "gnd", BLACK)
    for i, (sig, title) in enumerate(
        (("sirene", "Sirene"), ("estrobo", "Estrobo"), ("nevoa", "Relé da bomba"))
    ):
        module(fig, f"l{i}", 140, title, "carga", ["+", "−"], "#795548", gap=40)
        lx = fig.at[f"l{i}.−"][0]
        fig.drop(f"l{i}.+", "5v", ORANGE)
        npn(fig, f"q{i}", lx + 12, 372, "TIP120")
        resistor(fig, f"r{i}", lx - 40, 470, "1 kΩ", vertical=False)
        fig.path([fig.at[f"l{i}.−"], fig.at[f"q{i}.C"]], SIGNAL[6])
        fig.path([fig.at[f"r{i}.b"], (fig.at[f"q{i}.B"][0], 470), fig.at[f"q{i}.B"]], SIGNAL[i])
        ex = fig.at[f"q{i}.E"][0]
        fig.path([fig.at[f"q{i}.E"], (ex, 505), (ex + 30, 505), (ex + 30, BUS_Y["gnd"])], BLACK)
        fig.signal(sig, f"r{i}.a", SIGNAL[i])
    fig.pmod_power(["gnd"])
    note(
        fig,
        260,
        [
            "Relé ou bobina: diodo 1N4007 em paralelo com a",
            "carga (faixa do catodo no +V) contra o pico de tensão.",
            "Um módulo de relé 3,3 V com optoacoplador substitui",
            "o transistor + resistor (IN no pino do JC).",
            "GND da fonte externa ligado no GND da Basys 3.",
        ],
    )
    return fig


FIGURES = {
    "zonas_1_2.svg": zones_1_2,
    "zonas_3_4.svg": zones_3_4,
    "esp32_basys3.svg": esp32_link,
    "atuadores.svg": actuators,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="só confere se os SVGs estão em dia")
    args = parser.parse_args()
    pins = xdc_pins()
    outputs = {OUT / name: build(pins).svg() for name, build in FIGURES.items()}
    if args.check:
        stale = [
            p
            for p, text in outputs.items()
            if not p.exists() or p.read_text(encoding="utf-8") != text
        ]
        for path in stale:
            print(f"desatualizado: {path.relative_to(ROOT).as_posix()}")
        print("desenhos em dia" if not stale else "rode: uv run tools/hardware_diagrams.py")
        return 1 if stale else 0
    OUT.mkdir(parents=True, exist_ok=True)
    for path, text in outputs.items():
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"gravado {path.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
