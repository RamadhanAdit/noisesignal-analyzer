"""Pembuatan laporan HTML yang bisa diunduh dari dashboard (bisa dicetak ke PDF)."""
from __future__ import annotations

import datetime as _dt
import html

import pandas as pd

CSS = """
body{font-family:Segoe UI,Arial,sans-serif;max-width:1000px;margin:24px auto;padding:0 16px;color:#1d2433;line-height:1.5}
h1{font-size:26px;margin-bottom:4px} h2{font-size:19px;border-bottom:2px solid #dde3ee;padding-bottom:4px;margin-top:32px}
table{border-collapse:collapse;margin:8px 0;font-size:13px} th,td{border:1px solid #cfd6e4;padding:4px 8px;text-align:right}
th{background:#eef2f8} td:first-child,th:first-child{text-align:left}
.badge{display:inline-block;padding:4px 12px;border-radius:12px;color:#fff;font-weight:600}
.BAIK{background:#2e8b57}.WASPADA{background:#d98c00}.BAHAYA{background:#c0392b}
.label{background:#eef2f8;border-left:4px solid #5470c6;padding:8px 12px;margin:12px 0}
@media print{.pagebreak{page-break-before:always}}
"""


def _tabel(df: pd.DataFrame, fmt="{:.4g}"):
    return df.to_html(index=False, float_format=lambda v: fmt.format(v), border=0)


def buat_laporan(judul, identitas, sumber_data, parameter: dict, konfigurasi: dict,
                 status: dict, indikator: dict, tabel_eval: dict, gambar: dict, interpretasi: list):
    waktu = _dt.datetime.now().strftime("%d-%m-%Y %H:%M")
    bag = [f"<!doctype html><html><head><meta charset='utf-8'><title>{html.escape(judul)}</title>",
           f"<style>{CSS}</style></head><body>",
           f"<h1>{html.escape(judul)}</h1><div>{html.escape(identitas)} · dibuat {waktu}</div>",
           f"<div class='label'><b>Sumber data:</b> {html.escape(sumber_data)}</div>",
           "<h2>1. Status Kesehatan Motor</h2>",
           f"<span class='badge {status['level']}'>{status['level']}</span>",
           "<ul>" + "".join(f"<li>{html.escape(c)}</li>" for c in status["catatan"]) + "</ul>",
           _tabel(pd.DataFrame([{"Indikator": k, "Nilai": v} for k, v in indikator.items()])),
           "<h2>2. Parameter Data & Komputasi</h2>",
           _tabel(pd.DataFrame([{"Parameter": k, "Nilai": str(v)} for k, v in parameter.items()])),
           _tabel(pd.DataFrame([{"Konfigurasi": k, "Nilai": str(v)} for k, v in konfigurasi.items()])),
           "<h2>3. Visualisasi</h2>"]
    for nama, fig in gambar.items():
        bag.append(f"<h3>{html.escape(nama)}</h3>")
        bag.append(fig.to_html(include_plotlyjs="cdn", full_html=False))
    bag.append("<h2 class='pagebreak'>4. Evaluasi & Validasi Error</h2>")
    for nama, t in tabel_eval.items():
        bag.append(f"<h3>{html.escape(nama)}</h3>{_tabel(t)}")
    bag.append("<h2>5. Interpretasi Teknik</h2><ul>")
    bag += [f"<li>{html.escape(p)}</li>" for p in interpretasi]
    bag.append("</ul></body></html>")
    return "\n".join(bag)
