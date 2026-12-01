"""
Simulasi akuisisi data getaran motor.

Skenario implementasi (diasumsikan nyata, data dibangkitkan secara simulasi):
  * Objek   : motor induksi 3 fasa 2,2 kW, 4 kutub, 1450 rpm, penggerak pompa air.
  * Sensor  : akselerometer MEMS ADXL345 (mode full-resolution, rentang ±4 g,
              resolusi 3,9 mg/LSB), dibaut pada rumah bearing sisi beban (DE),
              sumbu ukur radial horizontal.
  * Akuisisi: ESP32 membaca sensor lewat SPI dengan timer interrupt 3200 Hz (ODR maksimum ADXL345).
              Latensi interrupt membuat timestamp tidak seragam (jitter).
              Setiap 16 sampel dikemas menjadi 1 paket MQTT via WiFi; paket bisa
              hilang (packet loss).
  * Perekaman dipicu sensor tachometer (1 pulsa per putaran) sehingga rekaman
    berulang memiliki fase yang sama (memungkinkan synchronous averaging).

Impuls cacat bearing dimodelkan sebagai respons resonansi teredam
    a_k(τ) = B (1 - e^{-τ/τ_r}) e^{-ζω_n τ} sin(ω_d τ),   τ = t - t_k ≥ 0
dengan t_k berjarak 1/BPFO. Faktor (1 - e^{-τ/τ_r}) membuat jerk kontinu.

Sinyal referensi (tanpa noise) punya rumus analitik, sehingga turunan eksaknya
(jerk) juga diketahui dan dipakai sebagai acuan validasi.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import numpy as np
import pandas as pd

G = 9.80665  # m/s^2


@dataclass
class ParameterMotor:
    rpm: float = 1450.0
    a1: float = 0.05          # amplitude komponen 1x putaran [g]
    a2: float = 0.01          # amplitude komponen 2x putaran [g]
    phi1: float = 0.3         # fase [rad]
    phi2: float = 1.1
    impuls_bearing: float = 0.0   # amplitude impuls cacat bearing [g]
    rasio_bpfo: float = 3.58      # BPFO / f_putar (geometri bearing 6205)
    f_resonansi: float = 400.0    # frekuensi resonansi struktur [Hz]
    zeta: float = 0.12            # rasio redaman resonansi
    tau_naik: float = 0.3e-3      # waktu naik kontak bola-cacat [s]

    @property
    def f_putar(self):
        return self.rpm / 60.0


SKENARIO = {
    "Normal": ParameterMotor(a1=0.05, a2=0.01),
    "Unbalance (rotor tidak seimbang)": ParameterMotor(a1=0.30, a2=0.02),
    "Misalignment (poros tidak sebaris)": ParameterMotor(a1=0.12, a2=0.25),
    "Cacat bearing (outer race)": ParameterMotor(a1=0.06, a2=0.01, impuls_bearing=0.5),
}


@dataclass
class ParameterAkuisisi:
    fs: float = 3200.0            # laju sampling nominal [Hz] (ODR maks ADXL345)
    durasi: float = 1.0           # lama rekaman per run [s]
    n_ulang: int = 1              # jumlah rekaman berulang
    sigma_noise: float = 0.010    # noise putih sensor [g RMS]
    amp_jala: float = 0.005       # interferensi jala-jala 50 Hz [g]
    resolusi: float = 0.0039      # kuantisasi ADC [g/LSB]
    rentang: float = 4.0          # batas saturasi sensor [±g]
    sigma_jitter: float = 20e-6   # jitter timestamp [s]
    p_spike: float = 0.002        # peluang glitch SPI per sampel
    amp_spike: float = 1.5        # amplitude glitch [g]
    ukuran_paket: int = 16        # sampel per paket MQTT
    p_loss: float = 0.05          # peluang paket hilang
    seed: int = 20


def _waktu_impuls(p: ParameterMotor, t_maks: float):
    f_bpfo = p.rasio_bpfo * p.f_putar
    return np.arange(0.0, t_maks + 1.0 / f_bpfo, 1.0 / f_bpfo)


def akselerasi_referensi(t, p: ParameterMotor):
    """a(t) [g] tanpa noise."""
    t = np.asarray(t, dtype=float)
    w = 2 * np.pi * p.f_putar
    a = p.a1 * np.sin(w * t + p.phi1) + p.a2 * np.sin(2 * w * t + p.phi2)
    if p.impuls_bearing > 0:
        wn = 2 * np.pi * p.f_resonansi
        sig = p.zeta * wn
        wd = wn * np.sqrt(1 - p.zeta ** 2)
        for tk in _waktu_impuls(p, float(np.max(t))):
            tau = t - tk
            on = tau >= 0
            u = tau[on]
            naik = 1 - np.exp(-u / p.tau_naik)
            a[on] += p.impuls_bearing * naik * np.exp(-sig * u) * np.sin(wd * u)
    return a


def jerk_referensi(t, p: ParameterMotor):
    """da/dt [g/s] analitik (turunan eksak sinyal referensi)."""
    t = np.asarray(t, dtype=float)
    w = 2 * np.pi * p.f_putar
    j = p.a1 * w * np.cos(w * t + p.phi1) + p.a2 * 2 * w * np.cos(2 * w * t + p.phi2)
    if p.impuls_bearing > 0:
        wn = 2 * np.pi * p.f_resonansi
        sig = p.zeta * wn
        wd = wn * np.sqrt(1 - p.zeta ** 2)
        for tk in _waktu_impuls(p, float(np.max(t))):
            tau = t - tk
            on = tau >= 0
            u = tau[on]
            e = np.exp(-sig * u)
            r = np.exp(-u / p.tau_naik)
            j[on] += p.impuls_bearing * e * (
                (r / p.tau_naik) * np.sin(wd * u)
                + (1 - r) * (wd * np.cos(wd * u) - sig * np.sin(wd * u)))
    return j


def bangkitkan_data(motor: ParameterMotor, akuisisi: ParameterAkuisisi):
    """
    Membangkitkan rekaman sensor seperti yang diterima server dari ESP32.
    Return DataFrame kolom: run, t_s, a_g  (baris dari paket hilang tidak ada).
    Juga mengembalikan DataFrame log (semua sampel + label penyebab).
    """
    rng = np.random.default_rng(akuisisi.seed)
    n = int(round(akuisisi.fs * akuisisi.durasi))
    t_nom = np.arange(n) / akuisisi.fs
    baris, log = [], []
    for run in range(1, akuisisi.n_ulang + 1):
        jitter = rng.normal(0, akuisisi.sigma_jitter, n)
        jitter[0] = 0.0
        t = np.maximum.accumulate(t_nom + jitter)  # tetap monoton
        a_ref = akselerasi_referensi(t, motor)
        noise = rng.normal(0, akuisisi.sigma_noise, n)
        hum = akuisisi.amp_jala * np.sin(2 * np.pi * 50 * t + rng.uniform(0, 2 * np.pi))
        a = a_ref + noise + hum
        spike = rng.random(n) < akuisisi.p_spike
        a[spike] += akuisisi.amp_spike * rng.choice([-1, 1], spike.sum())
        a = np.clip(a, -akuisisi.rentang, akuisisi.rentang)
        a = np.round(a / akuisisi.resolusi) * akuisisi.resolusi
        n_paket = int(np.ceil(n / akuisisi.ukuran_paket))
        paket_hilang = rng.random(n_paket) < akuisisi.p_loss
        paket_hilang[0] = False  # paket pertama (trigger) selalu diterima
        hilang = np.repeat(paket_hilang, akuisisi.ukuran_paket)[:n]
        for i in range(n):
            status = "hilang (packet loss)" if hilang[i] else ("spike" if spike[i] else "ok")
            log.append((run, t[i], a[i], a_ref[i], status))
            if not hilang[i]:
                baris.append((run, round(t[i], 7), a[i]))
    df = pd.DataFrame(baris, columns=["run", "t_s", "a_g"])
    df_log = pd.DataFrame(log, columns=["run", "t_s", "a_g", "a_ref_g", "status"])
    return df, df_log


def ringkas_parameter(motor: ParameterMotor, akuisisi: ParameterAkuisisi):
    d = {f"motor.{k}": v for k, v in asdict(motor).items()}
    d.update({f"akuisisi.{k}": v for k, v in asdict(akuisisi).items()})
    return d
