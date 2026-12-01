"""
Pengujian & validasi: membandingkan hasil numerik dengan
  (1) sinyal referensi analitik (simulator),
  (2) library pembanding NumPy (np.interp, np.gradient),
  (3) perhitungan manual langkah demi langkah,
  (4) uji hold-out (untuk data upload yang tidak punya referensi).
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd

from . import numerik as nm
from . import pipeline as pl
from . import simulasi as sm


def banding_interpolasi(df, cfg, motor, durasi):
    rows = []
    for m in nm.METODE_INTERPOLASI:
        h = pl.analisis(df, replace(cfg, metode_interp=m), durasi=durasi)
        ref = sm.akselerasi_referensi(h.t, motor)
        e_all = nm.metrik_error(h.a, ref)
        e_gap = nm.metrik_error(h.a[h.dalam_celah], ref[h.dalam_celah])
        e_ok = nm.metrik_error(h.a[~h.dalam_celah], ref[~h.dalam_celah])
        rows.append({
            "Metode": m,
            "RMSE total [g]": e_all["RMSE"],
            "RMSE di luar celah [g]": e_ok["RMSE"],
            "RMSE di dalam celah [g]": e_gap["RMSE"],
            "Error maks di celah [g]": e_gap["Error maks"],
            "Titik celah": e_gap["N"],
        })
    return pd.DataFrame(rows)


def banding_turunan(h, motor, cfg):
    dt = 1.0 / cfg.fs
    jr = sm.jerk_referensi(h.t, motor)
    a_ref = sm.akselerasi_referensi(h.t, motor)
    valid = h.detail["valid"]
    rows = []
    for m in nm.METODE_TURUNAN:
        j_bersih = nm.turunan(a_ref, dt, m, cfg.langkah_k)
        j_ukur = nm.turunan(h.a_halus, dt, m, cfg.langkah_k)
        e1 = nm.metrik_error(j_bersih[valid], jr[valid])
        e2 = nm.metrik_error(j_ukur[valid], jr[valid])
        rows.append({
            "Metode": m,
            "RMSE pada sinyal referensi [g/s] (error pemotongan)": e1["RMSE"],
            "RMSE pada sinyal terukur [g/s] (pemotongan + noise)": e2["RMSE"],
        })
    return pd.DataFrame(rows)


def studi_langkah(h, motor, cfg, k_list=None, jendela_ma=None):
    """Error turunan vs ukuran langkah h = k*dt untuk tiap metode."""
    if k_list is None:
        k_list = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20]
    dt = 1.0 / cfg.fs
    jr = sm.jerk_referensi(h.t, motor)
    a_ref = sm.akselerasi_referensi(h.t, motor)
    a_ukur = h.a if jendela_ma is None else nm.moving_average(h.a, jendela_ma)
    valid = h.detail["valid"].copy()
    tepi = 2 * max(k_list)
    valid[:tepi] = False
    valid[-tepi:] = False
    rows = []
    for m in nm.METODE_TURUNAN:
        for k in k_list:
            jb = nm.turunan(a_ref, dt, m, k, isi_tepi=False)
            ju = nm.turunan(a_ukur, dt, m, k, isi_tepi=False)
            rows.append({"Metode": m, "k": k, "h [ms]": k * dt * 1e3,
                         "RMSE referensi": nm.metrik_error(jb[valid], jr[valid])["RMSE"],
                         "RMSE terukur": nm.metrik_error(ju[valid], jr[valid])["RMSE"]})
    return pd.DataFrame(rows)


def orde_empiris(df_langkah, metode, kolom="RMSE referensi", k_maks=4):
    """Kemiringan log(error) vs log(h) pada langkah kecil = orde akurasi empiris."""
    d = df_langkah[(df_langkah["Metode"] == metode) & (df_langkah["k"] <= k_maks)]
    x = np.log(d["h [ms]"].to_numpy())
    y = np.log(d[kolom].to_numpy())
    if len(x) < 2:
        return np.nan
    # regresi linier kuadrat terkecil (ditulis manual)
    xm, ym = x.mean(), y.mean()
    return float(np.sum((x - xm) * (y - ym)) / np.sum((x - xm) ** 2))


def studi_ulang(motor, akuisisi, cfg, n_list=(1, 2, 4, 8, 16)):
    rows = []
    for n in n_list:
        df, _ = sm.bangkitkan_data(motor, replace(akuisisi, n_ulang=n))
        h = pl.analisis(df, cfg, durasi=akuisisi.durasi)
        ref = sm.akselerasi_referensi(h.t, motor)
        jr = sm.jerk_referensi(h.t, motor)
        v = h.detail["valid"]
        rows.append({"Jumlah rekaman N": n,
                     "RMSE akselerasi [g]": nm.metrik_error(h.a[v], ref[v])["RMSE"],
                     "RMSE jerk [g/s]": nm.metrik_error(h.jerk[v], jr[v])["RMSE"],
                     "SNR akselerasi [dB]": nm.snr_db(ref[v], h.a[v])})
    return pd.DataFrame(rows)


def efek_jitter(df, cfg, motor, durasi):
    """Bandingkan: timestamp asli (dikoreksi interpolasi) vs timestamp dibulatkan ke grid nominal."""
    h_asli = pl.analisis(df, cfg, durasi=durasi)
    d2 = df.copy()
    d2["t_s"] = np.round(d2["t_s"] * cfg.fs) / cfg.fs
    d2 = d2.drop_duplicates(["run", "t_s"])
    h_bulat = pl.analisis(d2, cfg, durasi=durasi)
    ref = sm.akselerasi_referensi(h_asli.t, motor)
    v = h_asli.detail["valid"] & h_bulat.detail["valid"]
    return pd.DataFrame([
        {"Perlakuan timestamp": "Asli (jitter dikoreksi dengan interpolasi)",
         "RMSE akselerasi [g]": nm.metrik_error(h_asli.a[v], ref[v])["RMSE"]},
        {"Perlakuan timestamp": "Dianggap seragam (jitter diabaikan)",
         "RMSE akselerasi [g]": nm.metrik_error(h_bulat.a[v], ref[v])["RMSE"]},
    ])


def validasi_library(t_data, y_data, t_query, y_uniform, dt):
    """Implementasi sendiri vs NumPy (hanya sebagai pembanding, bukan dipakai)."""
    lin_sendiri = nm.interpolasi_linier(t_data, y_data, t_query)
    lin_numpy = np.interp(t_query, t_data, y_data)
    d_sendiri = nm.turunan_pusat(y_uniform, dt)[1:-1]
    d_numpy = np.gradient(y_uniform, dt)[1:-1]
    return pd.DataFrame([
        {"Pengujian": "Interpolasi linier vs np.interp",
         "Selisih maks absolut": float(np.max(np.abs(lin_sendiri - lin_numpy)))},
        {"Pengujian": "Beda pusat vs np.gradient (titik interior)",
         "Selisih maks absolut": float(np.max(np.abs(d_sendiri - d_numpy)))},
    ])


def uji_holdout(df, cfg, fraksi=0.1, seed=0):
    """
    Untuk data tanpa referensi: buang sebagian sampel valid secara acak,
    interpolasi dari sisanya, bandingkan dengan nilai terukur yang dibuang.
    """
    rng = np.random.default_rng(seed)
    rows = []
    d = df[df["run"] == df["run"].min()].sort_values("t_s")
    t = d["t_s"].to_numpy(float)
    a = d["a_g"].to_numpy(float)
    spike = nm.filter_hampel(a, cfg.hampel_jendela, cfg.hampel_sigma)
    t, a = t[~spike], a[~spike]
    idx = np.arange(1, len(t) - 1)
    uji = np.sort(rng.choice(idx, int(fraksi * len(idx)), replace=False))
    latih = np.setdiff1d(np.arange(len(t)), uji)
    for m, f in nm.METODE_INTERPOLASI.items():
        pred = f(t[latih], a[latih], t[uji])
        e = nm.metrik_error(pred, a[uji])
        rows.append({"Metode": m, "MAE [g]": e["MAE"], "RMSE [g]": e["RMSE"],
                     "Error maks [g]": e["Error maks"], "Titik uji": e["N"]})
    return pd.DataFrame(rows)


def contoh_manual_turunan(t, y, i, dt):
    """Langkah perhitungan beda pusat di indeks i (k=1)."""
    ym, y0, yp = y[i - 1], y[i], y[i + 1]
    hasil = (yp - ym) / (2 * dt)
    return {
        "i": i, "t_i [s]": t[i], "y_(i-1)": ym, "y_i": y0, "y_(i+1)": yp, "h [s]": dt,
        "rumus": f"({yp:.6f} - ({ym:.6f})) / (2 × {dt:.6f}) = {hasil:.4f} g/s",
        "hasil manual": hasil,
        "hasil fungsi": nm.turunan_pusat(np.asarray(y), dt)[i],
    }


def contoh_manual_newton(t_data, y_data, tq, orde=3):
    """Tabel beda terbagi untuk satu titik interpolasi tq."""
    i = int(np.searchsorted(t_data, tq)) - 1
    m = orde + 1
    awal = int(min(max(i - (m - 2) // 2, 0), len(t_data) - m))
    xs, ys = t_data[awal: awal + m], y_data[awal: awal + m]
    F = nm.tabel_beda_terbagi(xs, ys)
    tabel = pd.DataFrame(F, columns=[f"orde {j}" for j in range(m)])
    tabel.insert(0, "t_i [s]", xs)
    p = nm.evaluasi_newton(xs, F[0, :], tq)
    suku = [f"{F[0,0]:.6f}"]
    for j in range(1, m):
        faktor = "".join(f"(t-{xs[q]:.6f})" for q in range(j))
        suku.append(f"{F[0,j]:+.4f}·{faktor}")
    return {"tabel": tabel, "polinom": "P(t) = " + " ".join(suku), "tq": tq, "P(tq)": p,
            "hasil fungsi": nm.interpolasi_newton(t_data, y_data, [tq], orde)[0]}
