"""
Pipeline analisis: data mentah sensor -> sinyal bersih seragam -> jerk -> indikator.

Langkah:
  1. Deteksi spike (filter Hampel) pada data mentah, spike dibuang.
  2. Interpolasi ke grid waktu seragam (mengoreksi jitter + mengisi paket hilang).
  3. Rata-rata ensemble antar rekaman berulang (synchronous averaging).
  4. (Opsional) moving average sebelum diferensiasi.
  5. Diferensiasi numerik -> jerk da/dt.
  6. Estimasi RPM: autokorelasi + penyempurnaan puncak memakai
     interpolasi Newton 3 titik dan syarat turunan = 0.
  7. Indikator kesehatan motor + status.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import numerik as nm


@dataclass
class KonfigurasiAnalisis:
    fs: float = 3200.0
    hampel_jendela: int = 11
    hampel_sigma: float = 5.0
    metode_interp: str = "Linier"
    metode_turunan: str = "Beda pusat O(h²)"
    langkah_k: int = 1          # h = k * dt
    jendela_ma: int = 1         # 1 = tanpa smoothing
    rpm_min: float = 600.0
    rpm_max: float = 3600.0


@dataclass
class HasilAnalisis:
    t: np.ndarray
    a_per_run: list
    a: np.ndarray            # sinyal seragam (rata-rata ensemble)
    a_halus: np.ndarray      # setelah moving average
    jerk: np.ndarray
    dalam_celah: np.ndarray  # True = titik grid berada di celah paket hilang
    n_spike: int
    n_mentah: int
    n_diharapkan: int
    rpm: dict
    indikator: dict
    status: dict
    detail: dict = field(default_factory=dict)


def _kurtosis(x):
    x = x[~np.isnan(x)]
    m = x - x.mean()
    v = np.mean(m ** 2)
    return float(np.mean(m ** 4) / v ** 2) if v > 0 else np.nan


def autokorelasi(x, lag_min, lag_max):
    """R(L) = 1/(N-L) * sum_{i} x_i x_{i+L}, L = lag_min..lag_max (tak bias),
    dinormalisasi terhadap R(0)."""
    x = x - np.mean(x)
    n = len(x)
    lags = np.arange(lag_min, lag_max + 1)
    R = np.array([np.dot(x[: n - L], x[L:]) / (n - L) for L in lags])
    return lags, R / (np.dot(x, x) / n)


def estimasi_rpm(a, fs, rpm_min=600.0, rpm_max=3600.0, jendela_lpf=None, abaikan=None):
    """
    Periode putaran dari puncak autokorelasi.
    Sinyal di-low-pass dulu (moving average) agar impuls bearing frekuensi tinggi
    tidak mendominasi. Lokasi puncak diskret L* lalu disempurnakan:
      - bangun polinom Newton derajat 2 melalui (L*-1, L*, L*+1)
      - P'(L) = 0 -> L_puncak (sub-sampel)
    """
    if jendela_lpf is None:
        # jendela ~ 1/107 s (31 sampel @3200 Hz): meredam noise & resonansi
        jendela_lpf = max(3, int(round(fs / 107.0)) | 1)
    x = nm.moving_average(a, jendela_lpf)
    x = nm.moving_average(x, jendela_lpf)
    x = x - np.mean(x)
    if abaikan is not None:
        x[abaikan] = 0.0   # titik di celah paket hilang tidak ikut dikorelasikan
    lag_min = max(2, int(np.floor(fs * 60.0 / rpm_max)))
    lag_max = min(len(x) // 2, int(np.ceil(fs * 60.0 / rpm_min)))
    lags, R = autokorelasi(x, lag_min, lag_max)
    # puncak lokal pertama yang tingginya >= 80% puncak global (hindari 2T, 3T)
    kandidat = [i for i in range(1, len(R) - 1) if R[i] >= R[i - 1] and R[i] >= R[i + 1]]
    if not kandidat:
        return {"rpm": np.nan, "f_putar": np.nan, "lags": lags, "R": R}
    r_maks = max(R[i] for i in kandidat)
    i0 = next((i for i in kandidat if R[i] >= 0.8 * r_maks), max(kandidat, key=lambda i: R[i]))
    xs = lags[i0 - 1: i0 + 2].astype(float)
    ys = R[i0 - 1: i0 + 2]
    F = nm.tabel_beda_terbagi(xs, ys)
    b0, b1, b2 = F[0, 0], F[0, 1], F[0, 2]
    # P(L) = b0 + b1 (L-x0) + b2 (L-x0)(L-x1)
    # P'(L) = b1 + b2 (2L - x0 - x1) = 0
    L_puncak = (xs[0] + xs[1]) / 2 - b1 / (2 * b2) if b2 != 0 else xs[1]
    periode = L_puncak / fs
    return {
        "rpm": 60.0 / periode,
        "f_putar": 1.0 / periode,
        "lag_diskret": int(lags[i0]),
        "lag_puncak": float(L_puncak),
        "titik_newton": list(zip(xs.tolist(), ys.tolist())),
        "koef_newton": (float(b0), float(b1), float(b2)),
        "lags": lags,
        "R": R,
    }


# Batas status (asumsi teknik, dinyatakan terbuka di dashboard & laporan)
BATAS = {
    "rms_waspada": 0.10,   # g
    "rms_bahaya": 0.25,    # g
    "kurtosis_impuls": 4.0,
    "crest_jerk_impuls": 6.0,
}


def tentukan_status(ind):
    if ind["RMS akselerasi [g]"] >= BATAS["rms_bahaya"]:
        level = "BAHAYA"
    elif ind["RMS akselerasi [g]"] >= BATAS["rms_waspada"]:
        level = "WASPADA"
    else:
        level = "BAIK"
    impulsif = (ind["Kurtosis akselerasi"] >= BATAS["kurtosis_impuls"]
                or ind["Crest factor jerk"] >= BATAS["crest_jerk_impuls"])
    if impulsif and level == "BAIK":
        level = "WASPADA"
    catatan = []
    if impulsif:
        catatan.append("Sinyal impulsif (kurtosis/crest factor jerk tinggi): indikasi cacat bearing atau benturan.")
    if ind["RMS akselerasi [g]"] >= BATAS["rms_waspada"] and not impulsif:
        catatan.append("Getaran periodik besar tanpa impuls: kemungkinan unbalance atau misalignment.")
    if not catatan:
        catatan.append("Getaran dalam batas normal.")
    return {"level": level, "impulsif": impulsif, "catatan": catatan}


def analisis(df: pd.DataFrame, cfg: KonfigurasiAnalisis, durasi: float | None = None):
    runs = sorted(df["run"].unique()) if "run" in df else [1]
    if "run" not in df:
        df = df.assign(run=1)
    t0 = float(df["t_s"].min())
    t1 = float(df["t_s"].max()) if durasi is None else t0 + durasi - 1.0 / cfg.fs
    t = t0 + np.arange(int(np.floor((t1 - t0) * cfg.fs)) + 1) / cfg.fs
    dt = 1.0 / cfg.fs

    a_runs, celah_runs, n_spike = [], [], 0
    for r in runs:
        d = df[df["run"] == r].sort_values("t_s")
        ti = d["t_s"].to_numpy(float)
        ai = d["a_g"].to_numpy(float)
        spike = nm.filter_hampel(ai, cfg.hampel_jendela, cfg.hampel_sigma)
        n_spike += int(spike.sum())
        ti, ai = ti[~spike], ai[~spike]
        f = nm.METODE_INTERPOLASI[cfg.metode_interp]
        a_runs.append(f(ti, ai, t))
        # titik grid yang jauh dari sampel valid terdekat = di dalam celah
        idx = np.searchsorted(ti, t).clip(1, len(ti) - 1)
        jarak = np.minimum(np.abs(t - ti[idx - 1]), np.abs(ti[idx] - t))
        celah_runs.append(jarak > 1.5 * dt)

    # Rata-rata ensemble: di tiap titik grid hanya run yang punya data asli
    # (bukan hasil isian celah) yang dirata-rata. Bila semua run kosong di
    # titik itu, dipakai rata-rata hasil interpolasi.
    A = np.vstack(a_runs)
    C = np.vstack(celah_runs)
    n_ok = (~C).sum(axis=0)
    jumlah_ok = np.where(C, 0.0, A).sum(axis=0)
    a = np.where(n_ok > 0, jumlah_ok / np.maximum(n_ok, 1), A.mean(axis=0))
    dalam_celah = n_ok == 0
    a_halus = nm.moving_average(a, cfg.jendela_ma)
    jerk = nm.turunan(a_halus, dt, cfg.metode_turunan, cfg.langkah_k)

    # Titik yang dipengaruhi celah: celah itu sendiri + tetangga sejauh stencil
    # turunan & jendela smoothing. Titik ini TIDAK dipakai untuk indikator,
    # karena isi celah hanyalah tebakan interpolasi.
    r = 2 * cfg.langkah_k + cfg.jendela_ma // 2
    terdampak = dalam_celah.copy()
    for s_ in range(1, r + 1):
        terdampak[s_:] |= dalam_celah[:-s_]
        terdampak[:-s_] |= dalam_celah[s_:]
    valid = ~terdampak

    rpm = estimasi_rpm(a, cfg.fs, cfg.rpm_min, cfg.rpm_max)

    a_ok = a[valid]
    rms = float(np.sqrt(np.mean(a_ok ** 2)))
    puncak = float(np.max(np.abs(a_ok)))
    j_ok = jerk[valid & ~np.isnan(jerk)]
    j_rms = float(np.sqrt(np.mean(j_ok ** 2)))
    ind = {
        "RMS akselerasi [g]": rms,
        "Puncak akselerasi [g]": puncak,
        "Crest factor akselerasi": puncak / rms if rms > 0 else np.nan,
        "Kurtosis akselerasi": _kurtosis(a_ok),
        "RMS jerk [g/s]": j_rms,
        "Puncak jerk [g/s]": float(np.max(np.abs(j_ok))),
        "Crest factor jerk": float(np.max(np.abs(j_ok)) / j_rms) if j_rms > 0 else np.nan,
        "Estimasi kecepatan [rpm]": rpm["rpm"],
    }
    n_diharapkan = len(t) * len(runs)
    return HasilAnalisis(
        t=t, a_per_run=a_runs, a=a, a_halus=a_halus, jerk=jerk,
        dalam_celah=dalam_celah, n_spike=n_spike, n_mentah=len(df),
        n_diharapkan=n_diharapkan, rpm=rpm, indikator=ind, status=tentukan_status(ind),
        detail={"valid": valid, "terdampak": terdampak},
    )
