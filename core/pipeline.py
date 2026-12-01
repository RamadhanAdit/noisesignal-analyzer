"""
Pipeline analisis: data mentah sensor -> sinyal bersih seragam -> jerk -> indikator.

Langkah:
  1. Buang spike (sampel yang melonjak jauh dari kedua tetangganya).
  2. INTERPOLASI ke grid waktu seragam (mengoreksi jitter + mengisi paket hilang).
  3. Rata-rata antar rekaman berulang.
  4. DIFERENSIASI NUMERIK -> jerk da/dt.
  5. Indikator getaran (RMS, puncak, crest factor, kurtosis) + status
     BAIK / WASPADA / BAHAYA.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import numerik as nm


@dataclass
class KonfigurasiAnalisis:
    fs: float = 3200.0
    ambang_spike: float = 1.0  # [g] simpangan dari rata-rata 2 tetangga
    metode_interp: str = "Linier"
    metode_turunan: str = "Beda pusat O(h²)"
    langkah_k: int = 1          # h = k * dt


@dataclass
class HasilAnalisis:
    t: np.ndarray
    a_per_run: list
    a: np.ndarray            # sinyal seragam (rata-rata rekaman berulang)
    jerk: np.ndarray
    dalam_celah: np.ndarray  # True = titik grid berada di celah paket hilang
    n_spike: int
    n_mentah: int
    n_diharapkan: int
    indikator: dict
    status: dict
    detail: dict = field(default_factory=dict)


def _kurtosis(x):
    x = x[~np.isnan(x)]
    m = x - x.mean()
    v = np.mean(m ** 2)
    return float(np.mean(m ** 4) / v ** 2) if v > 0 else np.nan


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
        spike = nm.deteksi_spike(ai, cfg.ambang_spike)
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
    jerk = nm.turunan(a, dt, cfg.metode_turunan, cfg.langkah_k)

    # Titik yang dipengaruhi celah: celah itu sendiri + tetangga sejauh stencil
    # turunan. Titik ini TIDAK dipakai untuk indikator, karena isi celah
    # hanyalah tebakan interpolasi.
    r = cfg.langkah_k
    terdampak = dalam_celah.copy()
    for s_ in range(1, r + 1):
        terdampak[s_:] |= dalam_celah[:-s_]
        terdampak[:-s_] |= dalam_celah[s_:]
    valid = ~terdampak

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
    }
    n_diharapkan = len(t) * len(runs)
    return HasilAnalisis(
        t=t, a_per_run=a_runs, a=a, jerk=jerk,
        dalam_celah=dalam_celah, n_spike=n_spike, n_mentah=len(df),
        n_diharapkan=n_diharapkan, indikator=ind, status=tentukan_status(ind),
        detail={"valid": valid, "terdampak": terdampak},
    )
