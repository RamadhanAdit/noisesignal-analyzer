"""
NoiseSignal Analyzer: Sistem Analisis Sinyal dan Noise Sensor
Studi kasus: monitoring getaran motor induksi penggerak pompa (ADXL345 + ESP32)

Jalankan:  streamlit run app.py
"""

from __future__ import annotations

import json
from dataclasses import asdict, replace

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from core import evaluasi as ev
from core import laporan as lp
from core import numerik as nm
from core import pipeline as pl
from core import simulasi as sm

st.set_page_config(page_title="NoiseSignal Analyzer", page_icon="📈", layout="wide")

JUDUL = "NoiseSignal Analyzer: Sistem Analisis Sinyal dan Noise Sensor"
IDENTITAS = "Proyek Akhir Metode Numerik · Adittio Ramadhan (2126640020) · Bidang Sinyal & Telekomunikasi"
WARNA = {"ref": "#2e8b57", "ukur": "#9aa5b8", "hasil": "#3b5bdb", "celah": "#e8590c", "spike": "#c92a2a"}
WARNA_STATUS = {"BAIK": "#2e8b57", "WASPADA": "#d98c00", "BAHAYA": "#c0392b"}

MENU = ["Overview", "Data Management", "Numerical Computation", "Visualization",
        "Evaluation", "Engineering Interpretation", "Report"]

ss = st.session_state


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
def buat_simulasi(nama_skenario, motor, akuisisi):
    df, log = sm.bangkitkan_data(motor, akuisisi)
    ss.update(df=df, log=log, sumber="simulasi", skenario=nama_skenario,
              motor=motor, akuisisi=akuisisi, durasi=akuisisi.durasi, eval=None)
    jalankan_komputasi()


def jalankan_komputasi():
    cfg = ss.get("cfg") or pl.KonfigurasiAnalisis()
    if ss.get("akuisisi") is not None and ss.sumber == "simulasi":
        cfg = replace(cfg, fs=ss.akuisisi.fs)
    ss.cfg = cfg
    ss.hasil = pl.analisis(ss.df, cfg, durasi=ss.get("durasi"))
    ss.eval = None


if "df" not in ss:
    ss.cfg = pl.KonfigurasiAnalisis()
    buat_simulasi("Normal", sm.SKENARIO["Normal"], sm.ParameterAkuisisi())

punya_ref = ss.sumber == "simulasi"


def label_sumber():
    if punya_ref:
        return (f"DATA SIMULASI · skenario «{ss.skenario}» · {ss.akuisisi.n_ulang} rekaman · "
                f"seed {ss.akuisisi.seed}. Nilai referensi analitik tersedia untuk validasi.")
    return f"DATA UPLOAD · {ss.get('nama_file', 'file CSV')} · tanpa referensi analitik."


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 📈 NoiseSignal Analyzer")
    st.caption("Monitoring getaran motor pompa")
    menu = st.radio("Menu", MENU, label_visibility="collapsed")
    st.divider()
    h_ = ss.hasil
    st.markdown(f"**Data aktif:** {'Simulasi' if punya_ref else 'Upload'}")
    if punya_ref:
        st.caption(ss.skenario)
    lvl = h_.status["level"]
    st.markdown(f"<span style='background:{WARNA_STATUS[lvl]};color:white;padding:3px 10px;"
                f"border-radius:10px;font-weight:600'>{lvl}</span>", unsafe_allow_html=True)
    st.caption(IDENTITAS)


def judul_halaman(teks, sub=None):
    st.title(teks)
    if sub:
        st.caption(sub)
    st.info(label_sumber(), icon="🏷️")


def fig_dasar(tinggi=380, judul_y="Akselerasi [g]"):
    fig = go.Figure()
    fig.update_layout(height=tinggi, margin=dict(l=10, r=10, t=30, b=10),
                      xaxis_title="Waktu [s]", yaxis_title=judul_y,
                      legend=dict(orientation="h", y=1.08), hovermode="x unified")
    return fig


# ---------------------------------------------------------------------------
# 1. OVERVIEW
# ---------------------------------------------------------------------------
def halaman_overview():
    st.title(JUDUL)
    st.caption(IDENTITAS)
    st.markdown("""
**Studi kasus.** Sebuah motor induksi 3 fasa **2,2 kW, 4 kutub, 1450 rpm** menggerakkan pompa air
sentrifugal. Akselerometer MEMS **ADXL345** dibaut pada **rumah bearing sisi beban (drive end)**,
sumbu ukur radial horizontal. **ESP32** membaca sensor lewat SPI pada **3200 Hz**, mengemas setiap
16 sampel menjadi satu paket, lalu mengirimnya lewat **WiFi/MQTT** ke server dashboard ini.

Masalah yang dianalisis: sinyal yang diterima server **tidak bersih**. Ada noise sensor, interferensi
jala-jala 50 Hz, kuantisasi ADC, glitch SPI (spike), timestamp yang tidak seragam karena latensi interrupt
(jitter), dan paket yang hilang di jaringan. Sistem ini membersihkan sinyal dengan **interpolasi**, lalu
menghitung **jerk (da/dt)** dengan **diferensiasi numerik** untuk mendeteksi kerusakan motor.
""")
    st.graphviz_chart("""
digraph {
 rankdir=LR; node [shape=box style="rounded,filled" fillcolor="#eef2f8" color="#5470c6" fontname="Helvetica" fontsize=11];
 motor [label="Motor + pompa\\n(sumber getaran)"]; sensor [label="ADXL345\\n±4 g, 3,9 mg/LSB"];
 esp [label="ESP32\\nSPI 3200 Hz\\npaket 16 sampel"]; net [label="WiFi / MQTT\\n(packet loss)" fillcolor="#fff4e6" color="#e8590c"];
 hampel [label="Filter Hampel\\n(buang spike)"]; interp [label="Interpolasi\\n(jitter + celah)"];
 avg [label="Rata-rata\\nrekaman berulang"]; diff [label="Diferensiasi numerik\\n(jerk da/dt)"];
 ind [label="Indikator &\\nstatus motor" fillcolor="#e6f4ea" color="#2e8b57"];
 motor->sensor->esp->net->hampel->interp->avg->diff->ind;
}""")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.subheader("Variabel input")
        st.markdown("""
- Timestamp sampel *tᵢ* [s] (tidak seragam)
- Akselerasi radial *aᵢ* [g]
- Nomor rekaman (run) untuk perekaman berulang
- Parameter metode: jenis interpolasi, jenis beda hingga, langkah *h*, jendela smoothing
""")
    with c2:
        st.subheader("Variabel output")
        st.markdown("""
- Sinyal akselerasi seragam *a(t)* [g]
- Jerk *da/dt* [g/s]
- RMS, puncak, crest factor, kurtosis
- Estimasi kecepatan putar [rpm]
- Status: **BAIK / WASPADA / BAHAYA**
""")
    with c3:
        st.subheader("Batas operasi")
        st.markdown("""
- Rentang sensor ±4 g (lebih dari itu tersaturasi)
- Laju sampling 3200 Hz → frekuensi analisis ≤ 1600 Hz (Nyquist)
- Kecepatan motor 600 sampai 3600 rpm
- Celah paket ≤ 16 sampel (5 ms); celah lebih panjang ditandai tidak valid
- Suhu & beban dianggap konstan selama perekaman 1 s
""")
    st.subheader("Algoritma numerik yang diimplementasikan sendiri")
    st.markdown("""
| Tahap | Metode | Rumus inti | Orde error |
|---|---|---|---|
| Interpolasi | Linier | P(t) = yᵢ + (yᵢ₊₁ − yᵢ)(t − tᵢ)/(tᵢ₊₁ − tᵢ) | O(h²) |
| Interpolasi | Newton beda terbagi (lokal, orde 3) | P(t) = Σ f[t₀..tⱼ] Π(t − tₖ) | O(h⁴) |
| Interpolasi | Cubic spline natural (+ algoritma Thomas) | sistem tridiagonal untuk cᵢ | O(h⁴) |
| Diferensiasi | Beda maju / mundur | (f(t±h) − f(t)) / ±h | O(h) |
| Diferensiasi | Beda pusat 3 titik | (f(t+h) − f(t−h)) / 2h | O(h²) |
| Diferensiasi | Beda pusat 5 titik | (−f₂ + 8f₁ − 8f₋₁ + f₋₂) / 12h | O(h⁴) |
| Pra-proses | Filter Hampel, moving average | median ± 1,4826·MAD | – |
| Estimasi rpm | Autokorelasi + puncak Newton derajat 2 (P′(L)=0) | – | – |
""")
    h = ss.hasil
    st.subheader("Ringkasan data aktif")
    k = st.columns(4)
    k[0].metric("Status", h.status["level"])
    k[1].metric("RMS akselerasi", f"{h.indikator['RMS akselerasi [g]']:.3f} g")
    k[2].metric("Puncak jerk", f"{h.indikator['Puncak jerk [g/s]']:.0f} g/s")
    k[3].metric("Kecepatan", f"{h.indikator['Estimasi kecepatan [rpm]']:.0f} rpm")
    st.info(label_sumber(), icon="🏷️")


# ---------------------------------------------------------------------------
# 2. DATA MANAGEMENT
# ---------------------------------------------------------------------------
def halaman_data():
    judul_halaman("Data Management", "Bangkitkan data simulasi atau unggah rekaman sensor (CSV).")
    tab_sim, tab_up, tab_lihat = st.tabs(["Simulasi akuisisi", "Upload CSV", "Lihat & unduh data"])

    with tab_sim:
        st.markdown("Data dibangkitkan dari **sinyal referensi analitik + noise sintetis**, sesuai "
                    "panduan scope: *tambahkan noise sintetis pada sinyal referensi* dan *rekam berulang*.")
        nama = st.selectbox("Kondisi motor", list(sm.SKENARIO), index=list(sm.SKENARIO).index(ss.get("skenario", "Normal")) if punya_ref else 0)
        m0 = sm.SKENARIO[nama]
        a0 = ss.akuisisi if punya_ref else sm.ParameterAkuisisi()
        with st.form("form_sim"):
            c1, c2, c3 = st.columns(3)
            with c1:
                st.markdown("**Motor**")
                rpm = st.number_input("Kecepatan [rpm]", 600.0, 3600.0, m0.rpm, 10.0)
                a1 = st.number_input("Amplitudo 1× [g]", 0.0, 2.0, m0.a1, 0.01)
                a2 = st.number_input("Amplitudo 2× [g]", 0.0, 2.0, m0.a2, 0.01)
                imp = st.number_input("Impuls bearing [g]", 0.0, 3.0, m0.impuls_bearing, 0.05)
            with c2:
                st.markdown("**Noise sensor**")
                sig = st.number_input("Noise putih σ [g]", 0.0, 0.5, a0.sigma_noise, 0.001, format="%.3f")
                hum = st.number_input("Interferensi 50 Hz [g]", 0.0, 0.5, a0.amp_jala, 0.001, format="%.3f")
                psp = st.number_input("Peluang spike per sampel", 0.0, 0.05, a0.p_spike, 0.001, format="%.3f")
                jit = st.number_input("Jitter timestamp σ [µs]", 0.0, 200.0, a0.sigma_jitter * 1e6, 5.0)
            with c3:
                st.markdown("**Akuisisi & jaringan**")
                fs = st.selectbox("Laju sampling [Hz]", [800.0, 1600.0, 3200.0], index=[800.0, 1600.0, 3200.0].index(a0.fs))
                dur = st.number_input("Durasi per rekaman [s]", 0.25, 5.0, a0.durasi, 0.25)
                nul = st.number_input("Jumlah rekaman berulang", 1, 32, a0.n_ulang, 1)
                ploss = st.number_input("Peluang paket hilang", 0.0, 0.5, a0.p_loss, 0.01)
                seed = st.number_input("Seed acak", 0, 9999, a0.seed, 1)
            ok = st.form_submit_button("Bangkitkan data", type="primary")
        if ok:
            motor = replace(m0, rpm=rpm, a1=a1, a2=a2, impuls_bearing=imp)
            ak = replace(a0, sigma_noise=sig, amp_jala=hum, p_spike=psp, sigma_jitter=jit * 1e-6,
                         fs=fs, durasi=dur, n_ulang=int(nul), p_loss=ploss, seed=int(seed))
            with st.spinner("Membangkitkan & memproses..."):
                buat_simulasi(nama, motor, ak)
            st.success("Data simulasi dibangkitkan dan diproses.")
            st.rerun()

    with tab_up:
        st.markdown("Format CSV: kolom **`t_s`** (detik) dan **`a_g`** (akselerasi, g). Kolom **`run`** "
                    "opsional untuk rekaman berulang. Baris paket yang hilang cukup tidak ditulis.")
        st.code("run,t_s,a_g\n1,0.0000000,0.0156\n1,0.0003127,0.0234\n...", language="text")
        f = st.file_uploader("Pilih file CSV", type=["csv"])
        fs_up = st.number_input("Laju sampling nominal data [Hz]", 100.0, 20000.0, 3200.0, 100.0)
        if f is not None and st.button("Gunakan file ini", type="primary"):
            try:
                d = pd.read_csv(f)
                d.columns = [c.strip().lower() for c in d.columns]
                if not {"t_s", "a_g"} <= set(d.columns):
                    raise ValueError("Kolom t_s dan a_g wajib ada.")
                if "run" not in d:
                    d["run"] = 1
                d = d[["run", "t_s", "a_g"]].dropna().sort_values(["run", "t_s"])
                d = d.drop_duplicates(["run", "t_s"])
                ss.update(df=d, log=None, sumber="upload", nama_file=f.name, motor=None,
                          akuisisi=None, durasi=None, skenario=None)
                ss.cfg = replace(ss.cfg, fs=fs_up)
                jalankan_komputasi()
                st.success(f"{len(d)} sampel dimuat.")
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(f"Gagal membaca file: {e}")

    with tab_lihat:
        h = ss.hasil
        k = st.columns(4)
        k[0].metric("Sampel diterima", f"{h.n_mentah:,}")
        k[1].metric("Sampel diharapkan", f"{h.n_diharapkan:,}")
        k[2].metric("Hilang (packet loss)", f"{100 * (1 - h.n_mentah / h.n_diharapkan):.1f} %")
        k[3].metric("Spike terdeteksi", h.n_spike)
        d = ss.df
        dt = d.groupby("run")["t_s"].diff().dropna() * 1e6
        st.markdown(f"Selang antar-sampel: rata-rata **{dt.median():.1f} µs**, simpangan **{dt[dt < 1.5 * dt.median()].std():.1f} µs** "
                    f"(nominal {1e6 / ss.cfg.fs:.1f} µs), selang maks **{dt.max():.0f} µs** (celah paket).")
        st.dataframe(d.head(500), width="stretch", height=260)
        st.download_button("Unduh data mentah (CSV)", d.to_csv(index=False).encode(), "data_mentah.csv", "text/csv")
        if punya_ref and ss.log is not None:
            st.markdown("**Log akuisisi lengkap** (hanya pada simulasi: termasuk sampel yang hilang & label penyebab).")
            st.dataframe(ss.log["status"].value_counts().rename("jumlah"), width="content")
            st.download_button("Unduh log + referensi (CSV)", ss.log.to_csv(index=False).encode(),
                               "log_akuisisi_dengan_referensi.csv", "text/csv")
            st.download_button("Unduh parameter simulasi (JSON)",
                               json.dumps(sm.ringkas_parameter(ss.motor, ss.akuisisi), indent=2).encode(),
                               "parameter_simulasi.json", "application/json")


# ---------------------------------------------------------------------------
# 3. NUMERICAL COMPUTATION
# ---------------------------------------------------------------------------
def halaman_komputasi():
    judul_halaman("Numerical Computation", "Atur metode, jalankan, dan telusuri langkah perhitungannya.")
    cfg = ss.cfg
    with st.form("form_cfg"):
        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown("**1. Deteksi spike (Hampel)**")
            hw = st.slider("Jendela [sampel]", 3, 31, cfg.hampel_jendela, 2)
            hs = st.slider("Ambang [× σ robust]", 2.0, 10.0, cfg.hampel_sigma, 0.5)
        with c2:
            st.markdown("**2. Interpolasi ke grid seragam**")
            mi = st.selectbox("Metode interpolasi", list(nm.METODE_INTERPOLASI), index=list(nm.METODE_INTERPOLASI).index(cfg.metode_interp))
            ma = st.slider("Moving average sebelum turunan [sampel]", 1, 31, cfg.jendela_ma, 2)
        with c3:
            st.markdown("**3. Diferensiasi numerik**")
            mt = st.selectbox("Metode turunan", list(nm.METODE_TURUNAN), index=list(nm.METODE_TURUNAN).index(cfg.metode_turunan))
            k = st.slider("Langkah h = k·Δt, k =", 1, 20, cfg.langkah_k)
        if st.form_submit_button("Jalankan komputasi", type="primary"):
            ss.cfg = replace(cfg, hampel_jendela=hw, hampel_sigma=hs, metode_interp=mi,
                             jendela_ma=ma, metode_turunan=mt, langkah_k=k)
            with st.spinner("Menghitung..."):
                jalankan_komputasi()
            st.rerun()

    h, cfg = ss.hasil, ss.cfg
    dt = 1.0 / cfg.fs
    st.subheader("Hasil per tahap")
    k = st.columns(5)
    k[0].metric("Sampel diterima", f"{h.n_mentah:,}")
    k[1].metric("Spike dibuang", h.n_spike)
    k[2].metric("Titik grid seragam", f"{len(h.t):,}")
    k[3].metric("Titik dalam celah", int(h.dalam_celah.sum()))
    k[4].metric("Langkah h", f"{cfg.langkah_k * dt * 1e3:.4f} ms")

    st.subheader("Penelusuran perhitungan manual")
    t1, t2, t3, t4 = st.tabs(["Beda pusat (jerk)", "Newton beda terbagi", "Cubic spline", "Estimasi rpm"])
    with t1:
        i = st.number_input("Indeks sampel i", 2, len(h.t) - 3, min(800, len(h.t) // 2), 1)
        c = ev.contoh_manual_turunan(h.t, h.a_halus, int(i), dt)
        st.latex(r"f'(t_i) \approx \frac{f(t_{i+1}) - f(t_{i-1})}{2h}")
        st.markdown(f"t = {c['t_i [s]']:.6f} s, y₍ᵢ₋₁₎ = {c['y_(i-1)']:.6f} g, y₍ᵢ₊₁₎ = {c['y_(i+1)']:.6f} g, h = {dt:.6f} s")
        st.code(c["rumus"])
        st.markdown(f"Hasil fungsi `turunan_pusat()` = **{c['hasil fungsi']:.4f} g/s** "
                    f"(selisih dengan manual: {abs(c['hasil fungsi'] - c['hasil manual']):.2e})")
    with t2:
        d1 = ss.df[ss.df["run"] == ss.df["run"].min()].sort_values("t_s")
        td, yd = d1["t_s"].to_numpy(), d1["a_g"].to_numpy()
        celah_idx = np.where(np.diff(td) > 1.5 * dt)[0]
        if len(celah_idx):
            j = st.selectbox("Pilih celah paket ke-", range(1, len(celah_idx) + 1)) - 1
            g = celah_idx[j]
            tq = (td[g] + td[g + 1]) / 2
            st.markdown(f"Celah dari t = {td[g]:.6f} s sampai {td[g + 1]:.6f} s "
                        f"({(td[g + 1] - td[g]) * 1e3:.2f} ms). Titik uji: tengah celah, t = {tq:.6f} s.")
        else:
            tq = (td[10] + td[11]) / 2
            st.markdown("Tidak ada celah; contoh di antara sampel ke-10 dan ke-11.")
        c = ev.contoh_manual_newton(td, yd, tq)
        st.dataframe(c["tabel"], width="stretch")
        st.code(c["polinom"])
        st.markdown(f"P({tq:.6f}) = **{c['P(tq)']:.6f} g** · fungsi `interpolasi_newton()` = {c['hasil fungsi']:.6f} g")
        if punya_ref:
            st.markdown(f"Nilai referensi sebenarnya = {sm.akselerasi_referensi([tq], ss.motor)[0]:.6f} g")
    with t3:
        n_show = st.slider("Jumlah titik data", 4, 12, 6)
        xs, ys = td[:n_show], yd[:n_show]
        a, b, cc, d = nm.koefisien_spline_natural(xs, ys)
        st.markdown("Koefisien Sᵢ(t) = aᵢ + bᵢ(t−tᵢ) + cᵢ(t−tᵢ)² + dᵢ(t−tᵢ)³ untuk beberapa titik pertama. "
                    "cᵢ diperoleh dengan **algoritma Thomas** pada sistem tridiagonal.")
        st.dataframe(pd.DataFrame({"tᵢ": xs[:-1], "aᵢ": a, "bᵢ": b, "cᵢ": cc, "dᵢ": d}), width="stretch")
    with t4:
        r = h.rpm
        if np.isnan(r["rpm"]):
            st.warning("Puncak autokorelasi tidak ditemukan.")
        else:
            st.markdown(f"Puncak diskret autokorelasi di lag **L = {r['lag_diskret']}** sampel. Polinom Newton "
                        f"derajat 2 melalui 3 titik di sekitarnya, lalu syarat **P′(L) = 0** memberi "
                        f"**L = {r['lag_puncak']:.3f}** sampel → periode {r['lag_puncak'] / cfg.fs * 1e3:.3f} ms → "
                        f"**{r['rpm']:.1f} rpm**.")
            st.latex(r"P'(L)=b_1+b_2(2L-L_0-L_1)=0 \Rightarrow L^*=\frac{L_0+L_1}{2}-\frac{b_1}{2b_2}")
            st.dataframe(pd.DataFrame(r["titik_newton"], columns=["lag L", "R(L)"]), width="content")


# ---------------------------------------------------------------------------
# 4. VISUALIZATION
# ---------------------------------------------------------------------------
def halaman_visual():
    judul_halaman("Visualization")
    h, cfg = ss.hasil, ss.cfg
    t_max = float(h.t[-1])
    rentang = st.slider("Rentang waktu ditampilkan [s]", 0.0, t_max, (0.0, min(0.12, t_max)), 0.005)
    sel = (h.t >= rentang[0]) & (h.t <= rentang[1])
    d1 = ss.df[ss.df["run"] == ss.df["run"].min()]
    dsel = d1[(d1["t_s"] >= rentang[0]) & (d1["t_s"] <= rentang[1])]

    st.subheader("Sinyal akselerasi: mentah vs hasil interpolasi")
    fig = fig_dasar()
    fig.add_scatter(x=dsel["t_s"], y=dsel["a_g"], mode="markers", name="Mentah (run 1)",
                    marker=dict(size=4, color=WARNA["ukur"]))
    if punya_ref:
        fig.add_scatter(x=h.t[sel], y=sm.akselerasi_referensi(h.t[sel], ss.motor), name="Referensi",
                        line=dict(color=WARNA["ref"], width=1.5))
    fig.add_scatter(x=h.t[sel], y=h.a[sel], name=f"Hasil ({cfg.metode_interp})", line=dict(color=WARNA["hasil"], width=1.5))
    cel = sel & h.dalam_celah
    fig.add_scatter(x=h.t[cel], y=h.a[cel], mode="markers", name="Isian celah paket", marker=dict(size=5, color=WARNA["celah"]))
    st.plotly_chart(fig, width="stretch")

    st.subheader("Jerk da/dt")
    fig = fig_dasar(judul_y="Jerk [g/s]")
    if punya_ref:
        fig.add_scatter(x=h.t[sel], y=sm.jerk_referensi(h.t[sel], ss.motor), name="Jerk referensi (analitik)",
                        line=dict(color=WARNA["ref"], width=1.5))
    fig.add_scatter(x=h.t[sel], y=h.jerk[sel], name=f"Jerk numerik ({cfg.metode_turunan}, k={cfg.langkah_k})",
                    line=dict(color=WARNA["hasil"], width=1.2))
    st.plotly_chart(fig, width="stretch")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Noise sensor (residual)")
        if punya_ref:
            res = h.a - sm.akselerasi_referensi(h.t, ss.motor)
            label = "Hasil − referensi [g]"
        else:
            res = h.a - nm.moving_average(h.a, 9)
            label = "Hasil − moving average 9 [g]"
        fig = go.Figure(go.Histogram(x=res[h.detail["valid"]], nbinsx=60, marker_color=WARNA["hasil"]))
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), xaxis_title=label, yaxis_title="Jumlah")
        st.plotly_chart(fig, width="stretch")
        st.caption(f"σ residual = {np.nanstd(res[h.detail['valid']]):.4f} g")
    with c2:
        st.subheader("Autokorelasi (estimasi rpm)")
        r = h.rpm
        fig = go.Figure(go.Scatter(x=r["lags"] / cfg.fs * 1e3, y=r["R"], line=dict(color=WARNA["hasil"])))
        if not np.isnan(r["rpm"]):
            fig.add_vline(x=r["lag_puncak"] / cfg.fs * 1e3, line_dash="dash", line_color=WARNA["celah"],
                          annotation_text=f"{r['rpm']:.0f} rpm")
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="Lag [ms]", yaxis_title="R(L)/R(0)")
        st.plotly_chart(fig, width="stretch")

    if len(h.a_per_run) > 1:
        st.subheader("Rekaman berulang vs rata-rata ensemble")
        fig = fig_dasar(320)
        for i, ar in enumerate(h.a_per_run[:8]):
            fig.add_scatter(x=h.t[sel], y=ar[sel], name=f"run {i + 1}", line=dict(width=0.8), opacity=0.45)
        fig.add_scatter(x=h.t[sel], y=h.a[sel], name="Rata-rata", line=dict(color="black", width=2))
        st.plotly_chart(fig, width="stretch")


# ---------------------------------------------------------------------------
# 5. EVALUATION
# ---------------------------------------------------------------------------
def hitung_evaluasi():
    h, cfg = ss.hasil, ss.cfg
    hasil = {}
    d1 = ss.df[ss.df["run"] == ss.df["run"].min()].sort_values("t_s")
    hasil["library"] = ev.validasi_library(d1["t_s"].to_numpy(), d1["a_g"].to_numpy(), h.t[5:-5], h.a, 1 / cfg.fs)
    hasil["holdout"] = ev.uji_holdout(ss.df, cfg)
    if punya_ref:
        hasil["interp"] = ev.banding_interpolasi(ss.df, cfg, ss.motor, ss.durasi)
        hasil["turunan"] = ev.banding_turunan(h, ss.motor, cfg)
        hasil["langkah"] = ev.studi_langkah(h, ss.motor, cfg, jendela_ma=None)
        hasil["ulang"] = ev.studi_ulang(ss.motor, ss.akuisisi, cfg)
        hasil["jitter"] = ev.efek_jitter(ss.df, cfg, ss.motor, ss.durasi)
        ref = sm.akselerasi_referensi(h.t, ss.motor)
        jr = sm.jerk_referensi(h.t, ss.motor)
        v = h.detail["valid"]
        hasil["ringkas"] = pd.DataFrame([
            {"Besaran": "Akselerasi", **nm.metrik_error(h.a[v], ref[v])},
            {"Besaran": "Jerk", **nm.metrik_error(h.jerk[v], jr[v])},
        ])
        hasil["snr"] = nm.snr_db(ref[v], h.a[v])
    ss.eval = hasil


def halaman_evaluasi():
    judul_halaman("Evaluation", "Validasi terhadap referensi analitik, library pembanding, dan uji hold-out.")
    if ss.get("eval") is None:
        with st.spinner("Menjalankan semua skenario uji (± 10 detik)..."):
            hitung_evaluasi()
    E, h, cfg = ss.eval, ss.hasil, ss.cfg

    if punya_ref:
        st.subheader("1. Error konfigurasi aktif terhadap referensi")
        st.dataframe(E["ringkas"].style.format(precision=4), width="stretch")
        st.caption(f"SNR akselerasi setelah diproses = {E['snr']:.1f} dB. Titik yang terdampak celah paket tidak dihitung.")

        st.subheader("Residual terhadap waktu")
        res = h.a - sm.akselerasi_referensi(h.t, ss.motor)
        resj = h.jerk - sm.jerk_referensi(h.t, ss.motor)
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08)
        fig.add_scatter(x=h.t, y=res, name="residual a [g]", line=dict(width=0.8, color=WARNA["hasil"]), row=1, col=1)
        fig.add_scatter(x=h.t, y=resj, name="residual jerk [g/s]", line=dict(width=0.8, color=WARNA["celah"]), row=2, col=1)
        fig.update_layout(height=420, margin=dict(l=10, r=10, t=20, b=10))
        fig.update_yaxes(title_text="Res. a [g]", row=1, col=1)
        fig.update_yaxes(title_text="Res. jerk [g/s]", row=2, col=1)
        fig.update_xaxes(title_text="Waktu [s]", row=2, col=1)
        st.plotly_chart(fig, width="stretch")

        st.subheader("2. Perbandingan metode interpolasi")
        st.dataframe(E["interp"].style.format(precision=4), width="stretch")
        st.caption("Di luar celah, interpolasi hanya mengoreksi jitter. Di dalam celah (paket hilang), interpolasi menebak "
                   "16 sampel berturut-turut, sehingga error lebih besar.")

        st.subheader("3. Perbandingan metode diferensiasi")
        st.dataframe(E["turunan"].style.format(precision=3), width="stretch")

        st.subheader("4. Studi ukuran langkah h (error pemotongan vs penguatan noise)")
        L = E["langkah"]
        fig = make_subplots(rows=1, cols=2, subplot_titles=("Sinyal referensi (tanpa noise)", "Sinyal terukur (dengan noise)"))
        for m in nm.METODE_TURUNAN:
            d = L[L["Metode"] == m]
            fig.add_scatter(x=d["h [ms]"], y=d["RMSE referensi"], name=m, legendgroup=m, row=1, col=1)
            fig.add_scatter(x=d["h [ms]"], y=d["RMSE terukur"], name=m, legendgroup=m, showlegend=False, row=1, col=2)
        fig.update_xaxes(type="log", title_text="h [ms]")
        fig.update_yaxes(type="log", title_text="RMSE jerk [g/s]")
        fig.update_layout(height=420, margin=dict(l=10, r=10, t=40, b=10), legend=dict(orientation="h", y=-0.25))
        st.plotly_chart(fig, width="stretch")
        orde = pd.DataFrame([{"Metode": m, "Orde teoretis": o, "Orde empiris (kemiringan log-log)": ev.orde_empiris(L, m)}
                             for m, o in zip(nm.METODE_TURUNAN, [1, 1, 2, 4])])
        st.dataframe(orde.style.format(precision=2), width="stretch")
        best = L.loc[L.groupby("Metode")["RMSE terukur"].idxmin()][["Metode", "h [ms]", "RMSE terukur"]]
        st.markdown("**Langkah optimum pada data terukur:**")
        st.dataframe(best.rename(columns={"h [ms]": "h optimum [ms]"}).style.format(precision=3), width="stretch")

        c1, c2 = st.columns(2)
        with c1:
            st.subheader("5. Efek perekaman berulang")
            U = E["ulang"]
            fig = go.Figure()
            fig.add_scatter(x=U["Jumlah rekaman N"], y=U["RMSE akselerasi [g]"], mode="lines+markers", name="Terukur")
            n = U["Jumlah rekaman N"].to_numpy()
            fig.add_scatter(x=n, y=U["RMSE akselerasi [g]"].iloc[0] / np.sqrt(n), mode="lines", name="Teori σ/√N",
                            line=dict(dash="dash"))
            fig.update_xaxes(type="log", title_text="N")
            fig.update_yaxes(type="log", title_text="RMSE akselerasi [g]")
            fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10))
            st.plotly_chart(fig, width="stretch")
            st.dataframe(U.style.format(precision=4), width="stretch")
        with c2:
            st.subheader("6. Efek koreksi jitter timestamp")
            st.dataframe(E["jitter"].style.format(precision=5), width="stretch")
            st.caption("Error akibat jitter ≈ |da/dt|·δt, jadi pengaruhnya besar pada sinyal yang berubah cepat (impuls bearing).")
    else:
        st.warning("Data upload tidak memiliki referensi analitik. Validasi memakai uji hold-out dan library pembanding.")

    st.subheader("7. Validasi implementasi terhadap library NumPy")
    st.dataframe(E["library"].style.format({"Selisih maks absolut": "{:.2e}"}), width="stretch")
    st.caption("NumPy hanya dipakai sebagai pembanding. Selisih ~1e-15 berarti implementasi sendiri benar secara aritmetika.")
    st.subheader("8. Uji hold-out interpolasi (10% sampel valid disembunyikan)")
    st.dataframe(E["holdout"].style.format(precision=4), width="stretch")
    st.caption("Error hold-out mencakup noise sensor pada titik uji, jadi tidak bisa lebih kecil dari σ noise.")


# ---------------------------------------------------------------------------
# 6. ENGINEERING INTERPRETATION
# ---------------------------------------------------------------------------
def poin_interpretasi():
    h, cfg = ss.hasil, ss.cfg
    ind = h.indikator
    p = []
    p.append(f"Status motor: {h.status['level']}. " + " ".join(h.status["catatan"]))
    p.append(f"RMS akselerasi {ind['RMS akselerasi [g]']:.3f} g dibandingkan batas waspada {pl.BATAS['rms_waspada']} g "
             f"dan bahaya {pl.BATAS['rms_bahaya']} g (batas asumsi untuk motor kelas ini, perlu dikalibrasi dengan data baseline).")
    p.append(f"Kurtosis {ind['Kurtosis akselerasi']:.2f} (sinus murni ≈ 1,5; noise Gauss = 3; > {pl.BATAS['kurtosis_impuls']} menandakan impuls). "
             f"Crest factor jerk {ind['Crest factor jerk']:.2f} (ambang {pl.BATAS['crest_jerk_impuls']}).")
    if punya_ref:
        err = abs(ind["Estimasi kecepatan [rpm]"] - ss.motor.rpm) / ss.motor.rpm * 100
        p.append(f"Estimasi kecepatan {ind['Estimasi kecepatan [rpm]']:.1f} rpm vs nominal {ss.motor.rpm:.0f} rpm "
                 f"(selisih {err:.2f}%)." + (" Estimasi kurang andal karena sinyal didominasi impuls; gunakan tachometer."
                                              if err > 1 else ""))
        f_bpfo = ss.motor.rasio_bpfo * ss.motor.f_putar
        p.append(f"Frekuensi cacat outer race bearing yang diharapkan BPFO = {ss.motor.rasio_bpfo} × {ss.motor.f_putar:.2f} Hz = "
                 f"{f_bpfo:.1f} Hz, yaitu satu impuls tiap {1000 / f_bpfo:.1f} ms.")
    if ss.get("eval") and punya_ref:
        E = ss.eval
        L = E["langkah"]
        k1 = L[(L["Metode"] == "Beda pusat O(h²)") & (L["k"] == 1)]
        best = L.loc[L["RMSE terukur"].idxmin()]
        p.append(f"Diferensiasi memperkuat noise. Dengan h = Δt, RMSE jerk beda pusat = {float(k1['RMSE terukur'].iloc[0]):.1f} g/s, "
                 f"sedangkan error pemotongan murni hanya {float(k1['RMSE referensi'].iloc[0]):.2f} g/s. Langkah terbaik pada data ini: "
                 f"{best['Metode']} dengan h = {best['h [ms]']:.3f} ms (RMSE {best['RMSE terukur']:.1f} g/s).")
        p.append("Untuk sinyal halus (normal, unbalance, misalignment), error didominasi noise sehingga h yang lebih besar atau "
                 "smoothing lebih baik. Untuk impuls bearing yang berubah cepat, error didominasi pemotongan, sehingga h kecil "
                 "dan metode orde tinggi (5 titik) lebih baik. Pemilihan h adalah kompromi kedua error tersebut.")
        I = E["interp"].set_index("Metode")
        p.append(f"Interpolasi di dalam celah paket: linier RMSE {I.loc['Linier', 'RMSE di dalam celah [g]']:.3f} g, spline "
                 f"{I.loc['Cubic spline natural', 'RMSE di dalam celah [g]']:.3f} g. Metode orde tinggi lebih akurat bila data rapat, "
                 "tetapi dapat overshoot saat menebak celah panjang. Karena itu titik dalam celah tidak dipakai untuk indikator.")
        U = E["ulang"]
        p.append(f"Perekaman berulang (synchronous averaging) menurunkan RMSE akselerasi dari {U.iloc[0]['RMSE akselerasi [g]']:.4f} g "
                 f"(N=1) menjadi {U.iloc[-1]['RMSE akselerasi [g]']:.4f} g (N={int(U.iloc[-1]['Jumlah rekaman N'])}), mendekati σ/√N.")
    p.append("Keterbatasan model: data bersifat simulasi; batas status adalah asumsi; tidak ada analisis spektrum (FFT), sehingga "
             "unbalance dan misalignment belum dapat dibedakan secara otomatis; celah > 5 ms tidak dapat direkonstruksi dengan andal; "
             "resonansi struktur di atas 1600 Hz tidak teramati pada fs 3200 Hz.")
    p.append("Manfaat praktikum: modul ini bisa dipakai di praktikum elektronika/IoT dengan ADXL345 + ESP32 sungguhan. Cukup "
             "ekspor data ke CSV (t_s, a_g) lalu unggah di menu Data Management.")
    return p


def halaman_interpretasi():
    judul_halaman("Engineering Interpretation")
    h = ss.hasil
    lvl = h.status["level"]
    st.markdown(f"<div style='background:{WARNA_STATUS[lvl]};color:white;padding:16px 20px;border-radius:10px;"
                f"font-size:22px;font-weight:700'>Status motor: {lvl}</div>", unsafe_allow_html=True)
    for c in h.status["catatan"]:
        st.markdown(f"- {c}")
    ind = pd.DataFrame([{"Indikator": k, "Nilai": v} for k, v in h.indikator.items()])
    st.dataframe(ind.style.format({"Nilai": "{:.3f}"}), width="stretch")
    with st.expander("Aturan status yang dipakai"):
        st.markdown(f"""
- **BAIK**: RMS < {pl.BATAS['rms_waspada']} g dan tidak impulsif
- **WASPADA**: {pl.BATAS['rms_waspada']} ≤ RMS < {pl.BATAS['rms_bahaya']} g, atau sinyal impulsif
- **BAHAYA**: RMS ≥ {pl.BATAS['rms_bahaya']} g
- **Impulsif**: kurtosis ≥ {pl.BATAS['kurtosis_impuls']} atau crest factor jerk ≥ {pl.BATAS['crest_jerk_impuls']}

Batas ini adalah asumsi awal. Pada implementasi nyata, batas ditentukan dari baseline motor yang sehat
(misalnya rata-rata + 3σ dari 2 minggu data normal).
""")
    if ss.get("eval") is None:
        st.info("Buka menu **Evaluation** sekali agar interpretasi error metode ikut ditampilkan.")
    st.subheader("Interpretasi")
    for p in poin_interpretasi():
        st.markdown(f"- {p}")
    if punya_ref:
        st.subheader("Rekomendasi tindakan")
        rek = {
            "Normal": "Lanjutkan pemantauan rutin; simpan data sebagai baseline.",
            "Unbalance (rotor tidak seimbang)": "Lakukan balancing impeller/rotor; periksa kotoran atau kerak yang menempel pada impeller.",
            "Misalignment (poros tidak sebaris)": "Periksa kesebarisan kopling motor dan pompa dengan dial indicator atau laser alignment.",
            "Cacat bearing (outer race)": "Jadwalkan penggantian bearing DE; periksa pelumasan; tingkatkan frekuensi pemantauan.",
        }
        st.success(rek.get(ss.skenario, "Bandingkan dengan baseline motor yang sehat."))


# ---------------------------------------------------------------------------
# 7. REPORT
# ---------------------------------------------------------------------------
def halaman_report():
    judul_halaman("Report", "Unduh laporan dan data hasil komputasi.")
    if ss.get("eval") is None:
        with st.spinner("Menyiapkan evaluasi untuk laporan..."):
            hitung_evaluasi()
    h, cfg, E = ss.hasil, ss.cfg, ss.eval
    out = pd.DataFrame({"t_s": h.t, "a_g": h.a, "a_halus_g": h.a_halus, "jerk_g_per_s": h.jerk,
                        "dalam_celah": h.dalam_celah, "valid_untuk_indikator": h.detail["valid"]})
    if punya_ref:
        out["a_ref_g"] = sm.akselerasi_referensi(h.t, ss.motor)
        out["jerk_ref_g_per_s"] = sm.jerk_referensi(h.t, ss.motor)
    c1, c2, c3 = st.columns(3)

    sel = h.t <= min(0.12, h.t[-1])
    fa = fig_dasar(320)
    if punya_ref:
        fa.add_scatter(x=h.t[sel], y=out["a_ref_g"][sel], name="Referensi", line=dict(color=WARNA["ref"]))
    fa.add_scatter(x=h.t[sel], y=h.a[sel], name="Hasil", line=dict(color=WARNA["hasil"]))
    fj = fig_dasar(320, "Jerk [g/s]")
    if punya_ref:
        fj.add_scatter(x=h.t[sel], y=out["jerk_ref_g_per_s"][sel], name="Referensi", line=dict(color=WARNA["ref"]))
    fj.add_scatter(x=h.t[sel], y=h.jerk[sel], name="Numerik", line=dict(color=WARNA["hasil"]))
    gambar = {"Akselerasi (0–120 ms)": fa, "Jerk (0–120 ms)": fj}
    tabel = {}
    if punya_ref:
        tabel = {"Error konfigurasi aktif": E["ringkas"], "Perbandingan interpolasi": E["interp"],
                 "Perbandingan diferensiasi": E["turunan"], "Efek perekaman berulang": E["ulang"],
                 "Efek koreksi jitter": E["jitter"]}
    tabel.update({"Validasi vs NumPy": E["library"], "Uji hold-out interpolasi": E["holdout"]})
    param = sm.ringkas_parameter(ss.motor, ss.akuisisi) if punya_ref else {"file": ss.get("nama_file")}
    html = lp.buat_laporan(JUDUL, IDENTITAS, label_sumber(), param, asdict(cfg), h.status,
                           h.indikator, tabel, gambar, poin_interpretasi())
    c1.download_button("📄 Laporan (HTML, bisa dicetak ke PDF)", html.encode("utf-8"), "laporan_noisesignal.html", "text/html", type="primary")
    c2.download_button("📊 Hasil komputasi (CSV)", out.to_csv(index=False).encode(), "hasil_komputasi.csv", "text/csv")
    c3.download_button("⚙️ Konfigurasi (JSON)", json.dumps({"konfigurasi": asdict(cfg), "parameter": param}, indent=2, default=str).encode(),
                       "konfigurasi.json", "application/json")
    st.subheader("Pratinjau ringkasan")
    st.markdown(f"**Status:** {h.status['level']}  \n" + "  \n".join(h.status["catatan"]))
    st.dataframe(pd.DataFrame([{"Indikator": k, "Nilai": v} for k, v in h.indikator.items()]), width="stretch")
    st.dataframe(out.head(200), width="stretch", height=240)


HALAMAN = {
    "Overview": halaman_overview, "Data Management": halaman_data, "Numerical Computation": halaman_komputasi,
    "Visualization": halaman_visual, "Evaluation": halaman_evaluasi,
    "Engineering Interpretation": halaman_interpretasi, "Report": halaman_report,
}
HALAMAN[menu]()
