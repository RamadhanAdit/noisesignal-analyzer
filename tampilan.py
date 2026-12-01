"""
Komponen tampilan dashboard (tema gelap bergaya SCADA / IoT monitoring).

Hanya berisi CSS, potongan HTML, dan template grafik. Tidak ada logika numerik di sini;
semua perhitungan tetap di folder core/.
"""
from __future__ import annotations

import html as _html

import plotly.graph_objects as go
import plotly.io as pio

# ---------------------------------------------------------------------------
# Palet
# ---------------------------------------------------------------------------
BG = "#0b1220"
PANEL = "#111a2e"
GARIS = "#1f2a44"
TEKS = "#e2e8f0"
REDUP = "#8b9bb8"
AKSEN = "#22d3ee"

WARNA = {"ref": "#34d399", "ukur": "#64748b", "hasil": "#22d3ee", "celah": "#f59e0b", "spike": "#f87171"}
WARNA_STATUS = {"BAIK": "#22c55e", "WASPADA": "#f59e0b", "BAHAYA": "#ef4444"}

# ---------------------------------------------------------------------------
# Template Plotly gelap (dipakai default untuk semua grafik di dashboard)
# ---------------------------------------------------------------------------
_tpl = go.layout.Template(pio.templates["plotly_dark"])
_tpl.layout.update(
    paper_bgcolor=PANEL, plot_bgcolor=PANEL,
    font=dict(family="Inter, Segoe UI, sans-serif", color=TEKS, size=12),
    colorway=[AKSEN, "#34d399", "#f59e0b", "#a78bfa", "#f472b6", "#60a5fa", "#facc15", "#fb7185"],
    xaxis=dict(gridcolor=GARIS, zerolinecolor=GARIS, linecolor=GARIS),
    yaxis=dict(gridcolor=GARIS, zerolinecolor="#2b3a5c", linecolor=GARIS),
    legend=dict(bgcolor="rgba(0,0,0,0)"),
    hoverlabel=dict(bgcolor="#0f172a", bordercolor=AKSEN),
)
pio.templates["scada"] = _tpl
pio.templates.default = "scada"


# ---------------------------------------------------------------------------
# CSS global
# ---------------------------------------------------------------------------
CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;700&display=swap');
html, body, [class*="css"] {{ font-family: 'Inter', 'Segoe UI', sans-serif; }}
.stApp {{ background: radial-gradient(1200px 600px at 80% -10%, #10233f 0%, {BG} 55%); }}
header[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 3.4rem; padding-bottom: 3rem; max-width: 1400px; }}
h1, h2, h3 {{ letter-spacing: -0.01em; }}
h3 {{ font-size: 1.05rem !important; text-transform: uppercase; letter-spacing: .08em !important;
      color: {REDUP} !important; font-weight: 600 !important; margin-top: 1.2rem; }}

/* ---------- Sidebar & navigasi ---------- */
section[data-testid="stSidebar"] {{ background: #0a101d; border-right: 1px solid {GARIS}; }}
section[data-testid="stSidebar"] div[role="radiogroup"] {{ gap: 4px; }}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] {{
    padding: 6px 12px; border-radius: 8px; border: 1px solid transparent; width: 100%; display: flex; box-sizing: border-box;
    transition: all .15s; margin: 0; cursor: pointer; }}
section[data-testid="stSidebar"] div[role="radiogroup"] > div {{ width: 100%; margin: 0; padding: 0; }}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"]:hover {{ background: #131d33; border-color: {GARIS}; }}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] > div > div:first-child {{ display: none; }}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"]:has(input:checked) {{
    background: linear-gradient(90deg, rgba(34,211,238,.16), rgba(34,211,238,.02));
    border-color: rgba(34,211,238,.35); box-shadow: inset 3px 0 0 {AKSEN}; }}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"]:has(input:checked) p {{ color: {TEKS}; font-weight: 600; }}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] p {{ font-size: .93rem; color: #b6c2d9; }}

/* ---------- st.metric jadi kartu ---------- */
div[data-testid="stMetric"] {{ background: {PANEL}; border: 1px solid {GARIS}; border-radius: 12px;
    padding: 14px 16px; }}
div[data-testid="stMetricLabel"] p {{ color: {REDUP}; font-size: .78rem; text-transform: uppercase; letter-spacing: .06em; }}
div[data-testid="stMetricValue"] {{ font-family: 'JetBrains Mono', monospace; color: {TEKS}; }}

/* ---------- Tabel, tab, form, expander ---------- */
div[data-testid="stDataFrame"], div[data-testid="stTable"] {{ border: 1px solid {GARIS}; border-radius: 10px; overflow: hidden; }}
div[data-testid="stPlotlyChart"] {{ border: 1px solid {GARIS}; border-radius: 12px; overflow: hidden; background: {PANEL}; padding: 4px; }}
button[data-baseweb="tab"] {{ font-weight: 600; }}
div[data-testid="stForm"] {{ background: {PANEL}; border: 1px solid {GARIS}; border-radius: 12px; }}
div[data-testid="stExpander"] details {{ background: {PANEL}; border: 1px solid {GARIS}; border-radius: 10px; }}

/* ---------- Komponen kustom ---------- */
.topbar {{ display:flex; align-items:center; justify-content:space-between; gap:16px; flex-wrap:wrap;
    background: linear-gradient(90deg, #0f1a30, #0d1628); border:1px solid {GARIS}; border-radius:14px;
    padding: 12px 18px; margin-bottom: 18px; }}
.topbar .kiri {{ display:flex; align-items:center; gap:14px; }}
.topbar .judul {{ font-size: 1.35rem; font-weight: 700; color: {TEKS}; line-height:1.2; }}
.topbar .sub {{ font-size: .8rem; color: {REDUP}; }}
.topbar .kanan {{ display:flex; gap:10px; flex-wrap:wrap; align-items:center; }}
.pill {{ display:inline-flex; align-items:center; gap:7px; font-size:.76rem; font-weight:600; letter-spacing:.04em;
    padding: 5px 11px; border-radius: 999px; border:1px solid {GARIS}; background:#0b1323; color:{REDUP};
    text-transform: uppercase; white-space: nowrap; }}
.lamp {{ width:10px; height:10px; border-radius:50%; display:inline-block; }}
.lamp.kedip {{ animation: kedip 1.6s infinite; }}
@keyframes kedip {{ 0%,100% {{ opacity:1; }} 50% {{ opacity:.35; }} }}

.kpi-grid {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 12px; margin: 6px 0 14px; }}
.kpi {{ background:{PANEL}; border:1px solid {GARIS}; border-radius:12px; padding:14px 16px; position:relative; overflow:hidden; }}
.kpi::before {{ content:""; position:absolute; left:0; top:0; bottom:0; width:3px; background: var(--c, {AKSEN}); }}
.kpi .lbl {{ font-size:.72rem; color:{REDUP}; text-transform:uppercase; letter-spacing:.07em; font-weight:600; }}
.kpi .val {{ font-family:'JetBrains Mono', monospace; font-size:1.6rem; font-weight:700; color:{TEKS}; margin-top:4px; }}
.kpi .val small {{ font-size:.8rem; color:{REDUP}; font-weight:500; margin-left:4px; }}
.kpi .ket {{ font-size:.74rem; color:{REDUP}; margin-top:2px; }}

.status-panel {{ display:flex; align-items:center; gap:22px; background:{PANEL}; border:1px solid {GARIS};
    border-radius:14px; padding:18px 22px; margin-bottom: 12px; }}
.big-lamp {{ width:62px; height:62px; border-radius:50%; flex-shrink:0; }}
.status-panel .lvl {{ font-size:1.9rem; font-weight:800; letter-spacing:.06em; }}
.status-panel .cat {{ color:{REDUP}; font-size:.9rem; margin-top:4px; }}
.status-panel .cat li {{ margin: 2px 0; }}

.hero {{ display:grid; grid-template-columns: 1.15fr 1fr; gap: 26px; align-items:center;
    background: linear-gradient(135deg, #0f1c34 0%, #0b1426 100%); border:1px solid {GARIS};
    border-radius:18px; padding: 28px 30px; margin-bottom: 18px; }}
@media (max-width: 1000px) {{ .hero {{ grid-template-columns: 1fr; }} }}
.hero .eyebrow {{ color:{AKSEN}; font-size:.78rem; font-weight:700; letter-spacing:.14em; text-transform:uppercase; }}
.hero h1 {{ font-size: 2.1rem; margin: 6px 0 10px; color:{TEKS}; line-height:1.2; padding:0; }}
.hero p {{ color:#b6c2d9; font-size: .97rem; line-height:1.6; margin: 0 0 10px; }}
.hero b {{ color:{TEKS}; }}
.chips {{ display:flex; gap:8px; flex-wrap:wrap; margin-top: 12px; }}
.chip {{ font-size:.75rem; padding:4px 10px; border-radius:6px; background:#0b1323; border:1px solid {GARIS}; color:#b6c2d9; }}

.seksi {{ display:flex; align-items:center; gap:10px; margin: 26px 0 12px; }}
.seksi .no {{ font-family:'JetBrains Mono', monospace; color:{AKSEN}; font-size:.8rem; font-weight:700;
    border:1px solid rgba(34,211,238,.35); border-radius:6px; padding:2px 7px; }}
.seksi .tt {{ font-size:1.05rem; font-weight:700; color:{TEKS}; letter-spacing:.02em; }}
.seksi .ln {{ flex:1; height:1px; background:{GARIS}; }}

.alur {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap:8px; }}
.alur .st {{ background:{PANEL}; border:1px solid {GARIS}; border-radius:10px; padding:10px 12px; position:relative; }}
.alur .st .n {{ font-size:.68rem; color:{AKSEN}; font-weight:700; letter-spacing:.08em; }}
.alur .st .t {{ font-size:.86rem; font-weight:600; color:{TEKS}; margin-top:2px; }}
.alur .st .d {{ font-size:.74rem; color:{REDUP}; margin-top:2px; }}
.alur .st.warn {{ border-color: rgba(245,158,11,.5); }}
.alur .st.ok {{ border-color: rgba(34,197,94,.5); }}

.info-grid {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 14px; }}
.info {{ background:{PANEL}; border:1px solid {GARIS}; border-radius:12px; padding:16px 18px; }}
.info .hd {{ display:flex; align-items:center; gap:10px; font-weight:700; color:{TEKS}; margin-bottom:8px; }}
.info .ic {{ width:30px; height:30px; border-radius:8px; display:flex; align-items:center; justify-content:center;
    background: rgba(34,211,238,.12); color:{AKSEN}; font-size:1rem; }}
.info ul {{ margin:0; padding-left: 18px; color:#b6c2d9; font-size:.9rem; line-height:1.55; }}
.info li {{ margin: 3px 0; }}
.info b {{ color:{TEKS}; }}

table.algo {{ width:100%; border-collapse:separate; border-spacing:0; background:{PANEL}; border:1px solid {GARIS};
    border-radius:12px; overflow:hidden; font-size:.88rem; }}
table.algo th {{ text-align:left; background:#0d1628; color:{REDUP}; font-size:.72rem; text-transform:uppercase;
    letter-spacing:.07em; padding:10px 14px; border-bottom:1px solid {GARIS}; }}
table.algo td {{ padding:9px 14px; border-bottom:1px solid {GARIS}; color:#cbd5e1; }}
table.algo tr:last-child td {{ border-bottom:none; }}
table.algo td.mono {{ font-family:'JetBrains Mono', monospace; font-size:.8rem; color:#a5f3fc; }}
.tag {{ font-size:.7rem; font-weight:700; padding:2px 8px; border-radius:5px; background:rgba(34,211,238,.12); color:{AKSEN}; }}
.tag.b {{ background:rgba(167,139,250,.14); color:#c4b5fd; }}
.tag.c {{ background:rgba(52,211,153,.14); color:#6ee7b7; }}
.tag.d {{ background:rgba(245,158,11,.14); color:#fcd34d; }}

.scroll-hint {{ text-align:center; color:{REDUP}; font-size:.8rem; margin: 30px 0 4px; letter-spacing:.08em; text-transform:uppercase; }}
.sumber {{ font-size:.8rem; color:{REDUP}; background:#0b1323; border:1px dashed {GARIS}; border-radius:8px; padding:7px 12px; margin: 4px 0 14px; }}
.side-brand {{ display:flex; align-items:center; gap:10px; margin-bottom: 4px; }}
.side-brand .logo {{ width:34px; height:34px; border-radius:9px; background: linear-gradient(135deg,#0891b2,#22d3ee);
    display:flex; align-items:center; justify-content:center; color:#04121a; font-weight:800; font-size:.95rem; }}
.side-brand .nm {{ font-weight:700; color:{TEKS}; line-height:1.15; }}
.side-brand .ds {{ font-size:.72rem; color:{REDUP}; }}
.side-card {{ background:{PANEL}; border:1px solid {GARIS}; border-radius:10px; padding:12px 14px; font-size:.82rem; color:{REDUP}; }}
.side-card .r {{ display:flex; justify-content:space-between; margin: 3px 0; }}
.side-card .r b {{ color:{TEKS}; font-family:'JetBrains Mono', monospace; font-weight:600; }}

</style>
"""


def esc(x) -> str:
    return _html.escape(str(x))


def topbar(judul: str, sub: str, level: str, sumber: str) -> str:
    c = WARNA_STATUS[level]
    return f"""
<div class="topbar">
  <div class="kiri">
    <div>
      <div class="judul">{esc(judul)}</div>
      <div class="sub">{esc(sub)}</div>
    </div>
  </div>
  <div class="kanan">
    <span class="pill"><span class="lamp kedip" style="background:{AKSEN};box-shadow:0 0 8px {AKSEN}"></span>{esc(sumber)}</span>
    <span class="pill">Motor pompa · 2,2 kW</span>
    <span class="pill" style="color:{c};border-color:{c}66"><span class="lamp" style="background:{c};box-shadow:0 0 10px {c}"></span>Status {esc(level)}</span>
  </div>
</div>"""


def kpi(label: str, nilai: str, satuan: str = "", ket: str = "", warna: str = AKSEN) -> str:
    sat = f"<small>{esc(satuan)}</small>" if satuan else ""
    k = f"<div class='ket'>{esc(ket)}</div>" if ket else ""
    return f"<div class='kpi' style='--c:{warna}'><div class='lbl'>{esc(label)}</div><div class='val'>{esc(nilai)}{sat}</div>{k}</div>"


def kpi_grid(kartu: list[str]) -> str:
    return "<div class='kpi-grid'>" + "".join(kartu) + "</div>"


def status_panel(level: str, catatan: list[str]) -> str:
    c = WARNA_STATUS[level]
    li = "".join(f"<li>{esc(x)}</li>" for x in catatan)
    return f"""
<div class="status-panel" style="border-color:{c}55">
  <div class="big-lamp" style="background:radial-gradient(circle at 35% 35%, #fff8 0%, {c} 35%, {c}aa 70%);box-shadow:0 0 28px {c}aa"></div>
  <div>
    <div style="font-size:.75rem;color:{REDUP};letter-spacing:.12em;font-weight:700">STATUS KONDISI MOTOR</div>
    <div class="lvl" style="color:{c}">{esc(level)}</div>
    <ul class="cat" style="margin:0;padding-left:18px">{li}</ul>
  </div>
</div>"""


def seksi(no: str, judul: str) -> str:
    return f"<div class='seksi'><span class='no'>{esc(no)}</span><span class='tt'>{esc(judul)}</span><span class='ln'></span></div>"


def gauge(nilai: float, judul: str, maks: float, batas: list[tuple[float, float, str]],
          satuan: str = "", format_angka: str = ".3f", tinggi: int = 210) -> go.Figure:
    """Gauge setengah lingkaran dengan zona warna (gaya panel SCADA)."""
    maks = max(maks, float(nilai) * 1.1)
    warna_jarum = batas[-1][2]
    for lo, hi, w in batas:
        if lo <= nilai < hi:
            warna_jarum = w
            break
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=float(nilai),
        number=dict(suffix=f" {satuan}" if satuan else "", valueformat=format_angka,
                    font=dict(family="JetBrains Mono, monospace", size=26, color=TEKS)),
        title=dict(text=judul, font=dict(size=13, color=REDUP)),
        gauge=dict(
            axis=dict(range=[0, maks], tickcolor=REDUP, tickfont=dict(size=10, color=REDUP)),
            bar=dict(color=warna_jarum, thickness=0.28),
            bgcolor="#0b1323", borderwidth=0,
            steps=[dict(range=[lo, min(hi, maks)], color=w + "33") for lo, hi, w in batas],
        ),
    ))
    fig.update_layout(height=tinggi, margin=dict(l=24, r=24, t=48, b=8))
    return fig


# ---------------------------------------------------------------------------
# Ilustrasi motor + pompa + sensor (SVG sederhana, dibuat sendiri)
# ---------------------------------------------------------------------------
MOTOR_SVG = f"""
<svg class="motor-svg" viewBox="0 0 520 300" xmlns="http://www.w3.org/2000/svg" style="width:100%;height:auto">
  <style>
/* getaran kecil pada ilustrasi motor */
.getar {{ animation: getar .12s infinite alternate; transform-origin: center; }}
@keyframes getar {{ from {{ transform: translateY(-0.6px); }} to {{ transform: translateY(0.6px); }} }}
.gel {{ animation: gel 2s infinite; opacity:0; }}
.gel.g2 {{ animation-delay: .5s; }} .gel.g3 {{ animation-delay: 1s; }}
@keyframes gel {{ 0% {{ opacity:0; }} 30% {{ opacity:.9; }} 100% {{ opacity:0; }} }}
  </style>
  <defs>
    <linearGradient id="badan" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#3b5b8a"/><stop offset=".5" stop-color="#27406a"/><stop offset="1" stop-color="#16263f"/>
    </linearGradient>
    <linearGradient id="pompa" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#2f6f7c"/><stop offset="1" stop-color="#173b45"/>
    </linearGradient>
  </defs>
  <!-- lantai & base plate -->
  <rect x="20" y="238" width="480" height="14" rx="3" fill="#1b2740"/>
  <rect x="10" y="252" width="500" height="4" fill="#0f182b"/>
  <g class="getar">
    <!-- kaki motor -->
    <rect x="70" y="214" width="34" height="24" fill="#22365a"/><rect x="214" y="214" width="34" height="24" fill="#22365a"/>
    <!-- badan motor -->
    <rect x="48" y="104" width="222" height="116" rx="16" fill="url(#badan)" stroke="#4b6fa6" stroke-width="1.5"/>
    <!-- sirip pendingin -->
    {''.join(f'<line x1="{x}" y1="110" x2="{x}" y2="214" stroke="#1a2c4a" stroke-width="3"/>' for x in range(72, 262, 16))}
    <!-- tutup kipas -->
    <rect x="28" y="116" width="26" height="92" rx="8" fill="#203458" stroke="#4b6fa6"/>
    {''.join(f'<line x1="32" y1="{y}" x2="50" y2="{y}" stroke="#0f1a2e" stroke-width="2"/>' for y in range(126, 202, 9))}
    <!-- terminal box -->
    <rect x="128" y="78" width="62" height="30" rx="4" fill="#2a4572" stroke="#4b6fa6"/>
    <text x="159" y="98" text-anchor="middle" font-size="10" fill="#9fb3d6" font-family="Inter,sans-serif">3~ 2,2 kW</text>
    <!-- rumah bearing DE -->
    <rect x="266" y="138" width="22" height="48" rx="4" fill="#2a4572" stroke="#4b6fa6"/>
    <!-- poros & kopling -->
    <rect x="288" y="155" width="40" height="14" fill="#94a3b8"/>
    <rect x="322" y="146" width="20" height="32" rx="3" fill="#64748b"/>
    <rect x="342" y="155" width="18" height="14" fill="#94a3b8"/>
    <!-- pompa (volute) -->
    <rect x="378" y="214" width="70" height="24" fill="#1d4650"/>
    <circle cx="412" cy="162" r="56" fill="url(#pompa)" stroke="#4aa3b3" stroke-width="1.5"/>
    <circle cx="412" cy="162" r="20" fill="#163842" stroke="#4aa3b3"/>
    <rect x="356" y="152" width="10" height="20" fill="#2f6f7c"/>
    <rect x="398" y="70" width="28" height="40" fill="#2f6f7c" stroke="#4aa3b3"/>
    <rect x="392" y="64" width="40" height="8" rx="2" fill="#4aa3b3"/>
    <rect x="466" y="148" width="40" height="28" fill="#2f6f7c" stroke="#4aa3b3"/>
    <rect x="502" y="142" width="8" height="40" rx="2" fill="#4aa3b3"/>
    <!-- sensor ADXL345 pada bearing DE -->
    <rect x="268" y="122" width="18" height="14" rx="2" fill="#ef4444" stroke="#fecaca"/>
  </g>
  <!-- gelombang sinyal sensor -> ESP32 -->
  <path class="gel"    d="M 262 112 q 15 -16 30 0" fill="none" stroke="{AKSEN}" stroke-width="2"/>
  <path class="gel g2" d="M 254 100 q 23 -24 46 0" fill="none" stroke="{AKSEN}" stroke-width="2"/>
  <path class="gel g3" d="M 246 88 q 31 -32 62 0" fill="none" stroke="{AKSEN}" stroke-width="2"/>
  <!-- ESP32 -->
  <rect x="236" y="20" width="84" height="40" rx="6" fill="#0b1323" stroke="{AKSEN}"/>
  <text x="278" y="38" text-anchor="middle" font-size="11" font-weight="700" fill="{AKSEN}" font-family="JetBrains Mono,monospace">ESP32</text>
  <text x="278" y="52" text-anchor="middle" font-size="9" fill="#8b9bb8" font-family="Inter,sans-serif">WiFi · MQTT</text>
  <!-- label -->
  <line x1="270" y1="122" x2="232" y2="78" stroke="#fca5a5" stroke-width="1"/>
  <text x="228" y="74" text-anchor="end" font-size="10" fill="#fca5a5" font-family="Inter,sans-serif">ADXL345 (bearing DE)</text>
  <text x="159" y="235" text-anchor="middle" font-size="11" fill="#9fb3d6" font-family="Inter,sans-serif">Motor induksi 1450 rpm</text>
  <text x="412" y="272" text-anchor="middle" font-size="11" fill="#7dd3e0" font-family="Inter,sans-serif">Pompa sentrifugal</text>
</svg>
"""


def motor_img() -> str:
    """SVG disematkan sebagai <img> data-URI karena st.html menyaring tag <svg>."""
    import base64
    data = base64.b64encode(MOTOR_SVG.strip().encode("utf-8")).decode("ascii")
    return f"<img src='data:image/svg+xml;base64,{data}' alt='Ilustrasi motor, pompa, sensor ADXL345 dan ESP32' style='width:100%;height:auto;display:block'/>"
