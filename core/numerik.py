"""
Algoritma numerik inti NoiseSignal Analyzer.

Semua metode di file ini ditulis sendiri (tanpa scipy / np.interp / np.gradient)
agar setiap langkah perhitungan bisa ditelusuri. NumPy hanya dipakai sebagai
wadah array dan operasi aritmetika dasar.

Isi:
  1. Interpolasi : linier, Newton beda terbagi (lokal), cubic spline natural
  2. Diferensiasi: beda maju, beda mundur, beda pusat, beda pusat 5 titik
  3. Pra-pemrosesan: filter Hampel (deteksi spike), moving average
  4. Metrik error : MAE, RMSE, error maksimum, SNR
"""

from __future__ import annotations

import numpy as np


# ---------------------------------------------------------------------------
# Utilitas
# ---------------------------------------------------------------------------
def _cari_interval(x: np.ndarray, xq: float) -> int:
    """Pencarian biner: indeks i sehingga x[i] <= xq <= x[i+1]."""
    lo, hi = 0, len(x) - 2
    if xq <= x[0]:
        return 0
    if xq >= x[-1]:
        return len(x) - 2
    while lo <= hi:
        mid = (lo + hi) // 2
        if x[mid] <= xq < x[mid + 1]:
            return mid
        if xq < x[mid]:
            hi = mid - 1
        else:
            lo = mid + 1
    return min(max(lo, 0), len(x) - 2)


def _cek_data(x, y):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if x.shape != y.shape:
        raise ValueError("Panjang x dan y harus sama.")
    if len(x) < 2:
        raise ValueError("Minimal 2 titik data untuk interpolasi.")
    if np.any(np.diff(x) <= 0):
        raise ValueError("x harus naik tegas (strictly increasing).")
    return x, y


# ---------------------------------------------------------------------------
# 1. INTERPOLASI
# ---------------------------------------------------------------------------
def interpolasi_linier(x, y, xq):
    """
    Interpolasi linier sepotong-sepotong:
        P(xq) = y_i + (y_{i+1} - y_i) * (xq - x_i) / (x_{i+1} - x_i)
    """
    x, y = _cek_data(x, y)
    xq = np.atleast_1d(np.asarray(xq, dtype=float))
    hasil = np.empty_like(xq)
    for k, q in enumerate(xq):
        i = _cari_interval(x, q)
        hasil[k] = y[i] + (y[i + 1] - y[i]) * (q - x[i]) / (x[i + 1] - x[i])
    return hasil


def tabel_beda_terbagi(x, y):
    """
    Tabel beda terbagi Newton. F[i][j] = f[x_i, ..., x_{i+j}].
    Rekurens: f[x_i..x_{i+j}] = (f[x_{i+1}..x_{i+j}] - f[x_i..x_{i+j-1}]) / (x_{i+j} - x_i)
    Mengembalikan matriks segitiga atas (n x n).
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    n = len(x)
    F = np.full((n, n), np.nan)
    F[:, 0] = y
    for j in range(1, n):
        for i in range(n - j):
            F[i, j] = (F[i + 1, j - 1] - F[i, j - 1]) / (x[i + j] - x[i])
    return F


def evaluasi_newton(x_simpul, koef, xq):
    """Evaluasi polinom Newton dengan skema Horner bersarang."""
    n = len(koef)
    p = koef[n - 1]
    for j in range(n - 2, -1, -1):
        p = koef[j] + (xq - x_simpul[j]) * p
    return p


def interpolasi_newton(x, y, xq, orde: int = 3):
    """
    Interpolasi polinom Newton beda terbagi secara LOKAL.
    Untuk setiap titik xq dipilih (orde+1) titik data terdekat, lalu dibangun
    polinom Newton derajat `orde`. Pendekatan lokal dipakai karena polinom
    global berderajat tinggi pada ratusan titik berisik akan berosilasi
    (fenomena Runge).
    """
    x, y = _cek_data(x, y)
    xq = np.atleast_1d(np.asarray(xq, dtype=float))
    m = min(orde + 1, len(x))
    hasil = np.empty_like(xq)
    for k, q in enumerate(xq):
        i = _cari_interval(x, q)
        # jendela m titik yang "memeluk" interval [x_i, x_{i+1}]
        awal = i - (m - 2) // 2
        awal = int(min(max(awal, 0), len(x) - m))
        xs = x[awal:awal + m]
        ys = y[awal:awal + m]
        koef = tabel_beda_terbagi(xs, ys)[0, :]
        hasil[k] = evaluasi_newton(xs, koef, q)
    return hasil


def algoritma_thomas(a, b, c, d):
    """
    Penyelesaian sistem tridiagonal  a_i x_{i-1} + b_i x_i + c_i x_{i+1} = d_i
    (a[0] dan c[-1] diabaikan). Eliminasi maju + substitusi mundur, O(n).
    """
    n = len(b)
    cp = np.zeros(n)
    dp = np.zeros(n)
    cp[0] = c[0] / b[0]
    dp[0] = d[0] / b[0]
    for i in range(1, n):
        m = b[i] - a[i] * cp[i - 1]
        cp[i] = c[i] / m if i < n - 1 else 0.0
        dp[i] = (d[i] - a[i] * dp[i - 1]) / m
    xs = np.zeros(n)
    xs[-1] = dp[-1]
    for i in range(n - 2, -1, -1):
        xs[i] = dp[i] - cp[i] * xs[i + 1]
    return xs


def koefisien_spline_natural(x, y):
    """
    Cubic spline natural (S''=0 di kedua ujung).
    Pada interval i:  S_i(t) = a_i + b_i (t-x_i) + c_i (t-x_i)^2 + d_i (t-x_i)^3
    c_i diperoleh dari sistem tridiagonal:
        h_{i-1} c_{i-1} + 2(h_{i-1}+h_i) c_i + h_i c_{i+1}
            = 3[(y_{i+1}-y_i)/h_i - (y_i-y_{i-1})/h_{i-1}]
    """
    x, y = _cek_data(x, y)
    n = len(x)
    h = np.diff(x)
    if n == 2:
        b = np.array([(y[1] - y[0]) / h[0]])
        return y[:1].copy(), b, np.zeros(1), np.zeros(1)
    A = np.zeros(n)
    B = np.ones(n)
    C = np.zeros(n)
    D = np.zeros(n)
    for i in range(1, n - 1):
        A[i] = h[i - 1]
        B[i] = 2.0 * (h[i - 1] + h[i])
        C[i] = h[i]
        D[i] = 3.0 * ((y[i + 1] - y[i]) / h[i] - (y[i] - y[i - 1]) / h[i - 1])
    c = algoritma_thomas(A, B, C, D)
    a = y[:-1].copy()
    b = np.empty(n - 1)
    d = np.empty(n - 1)
    for i in range(n - 1):
        b[i] = (y[i + 1] - y[i]) / h[i] - h[i] * (2.0 * c[i] + c[i + 1]) / 3.0
        d[i] = (c[i + 1] - c[i]) / (3.0 * h[i])
    return a, b, c[:-1], d


def interpolasi_spline(x, y, xq):
    """Evaluasi cubic spline natural di titik-titik xq."""
    x, y = _cek_data(x, y)
    a, b, c, d = koefisien_spline_natural(x, y)
    xq = np.atleast_1d(np.asarray(xq, dtype=float))
    hasil = np.empty_like(xq)
    for k, q in enumerate(xq):
        i = _cari_interval(x, q)
        t = q - x[i]
        hasil[k] = a[i] + t * (b[i] + t * (c[i] + t * d[i]))
    return hasil


METODE_INTERPOLASI = {
    "Linier": interpolasi_linier,
    "Newton orde-3 (lokal)": lambda x, y, xq: interpolasi_newton(x, y, xq, orde=3),
    "Cubic spline natural": interpolasi_spline,
}


def isi_data_hilang(t, y, metode: str = "Cubic spline natural"):
    """Mengisi nilai NaN pada y (grid t seragam) memakai metode interpolasi."""
    t = np.asarray(t, dtype=float)
    y = np.asarray(y, dtype=float)
    valid = ~np.isnan(y)
    if valid.sum() < 2:
        raise ValueError("Data valid terlalu sedikit untuk interpolasi.")
    hasil = y.copy()
    if (~valid).any():
        f = METODE_INTERPOLASI[metode]
        hasil[~valid] = f(t[valid], y[valid], t[~valid])
    return hasil


# ---------------------------------------------------------------------------
# 2. DIFERENSIASI NUMERIK  (grid seragam, jarak sampel dt, langkah h = k*dt)
# ---------------------------------------------------------------------------
def _geser(y, s):
    """y[i+s] dengan nilai NaN bila keluar batas."""
    n = len(y)
    out = np.full(n, np.nan)
    if s >= 0:
        out[: n - s] = y[s:]
    else:
        out[-s:] = y[: n + s]
    return out


def turunan_maju(y, dt, k=1):
    """f'(t) ≈ [f(t+h) - f(t)] / h               , error O(h)"""
    h = k * dt
    return (_geser(y, k) - y) / h


def turunan_mundur(y, dt, k=1):
    """f'(t) ≈ [f(t) - f(t-h)] / h               , error O(h)"""
    h = k * dt
    return (y - _geser(y, -k)) / h


def turunan_pusat(y, dt, k=1):
    """f'(t) ≈ [f(t+h) - f(t-h)] / (2h)          , error O(h^2)"""
    h = k * dt
    return (_geser(y, k) - _geser(y, -k)) / (2.0 * h)


def turunan_pusat5(y, dt, k=1):
    """f'(t) ≈ [-f(t+2h) + 8f(t+h) - 8f(t-h) + f(t-2h)] / (12h), error O(h^4)"""
    h = k * dt
    return (-_geser(y, 2 * k) + 8 * _geser(y, k) - 8 * _geser(y, -k) + _geser(y, -2 * k)) / (12.0 * h)


METODE_TURUNAN = {
    "Beda maju O(h)": turunan_maju,
    "Beda mundur O(h)": turunan_mundur,
    "Beda pusat O(h²)": turunan_pusat,
    "Beda pusat 5 titik O(h⁴)": turunan_pusat5,
}


def turunan(y, dt, metode="Beda pusat O(h²)", k=1, isi_tepi=True):
    """
    Turunan numerik dengan metode pilihan. Di tepi data (di mana titik tetangga
    tidak tersedia) nilai diisi dengan beda maju / mundur jika isi_tepi=True.
    """
    y = np.asarray(y, dtype=float)
    d = METODE_TURUNAN[metode](y, dt, k)
    if isi_tepi:
        maju = turunan_maju(y, dt, k)
        mundur = turunan_mundur(y, dt, k)
        kosong = np.isnan(d)
        d[kosong] = np.where(np.isnan(maju[kosong]), mundur[kosong], maju[kosong])
    return d


# ---------------------------------------------------------------------------
# 3. PRA-PEMROSESAN
# ---------------------------------------------------------------------------
def filter_hampel(y, jendela=7, n_sigma=3.0):
    """
    Deteksi spike/outlier. Untuk setiap sampel dihitung median lokal dan
    MAD (median absolute deviation). Sampel ditandai outlier bila
        |y_i - median| > n_sigma * 1.4826 * MAD
    Mengembalikan mask boolean (True = outlier). NaN diabaikan.
    """
    y = np.asarray(y, dtype=float)
    n = len(y)
    r = jendela // 2
    mask = np.zeros(n, dtype=bool)
    for i in range(n):
        if np.isnan(y[i]):
            continue
        w = y[max(0, i - r): i + r + 1]
        w = w[~np.isnan(w)]
        if len(w) < 3:
            continue
        med = np.median(w)
        mad = 1.4826 * np.median(np.abs(w - med))
        if mad > 0 and abs(y[i] - med) > n_sigma * mad:
            mask[i] = True
    return mask


def moving_average(y, jendela=5):
    """Rata-rata bergerak terpusat (jendela ganjil); tepi memakai jendela terpotong."""
    y = np.asarray(y, dtype=float)
    if jendela <= 1:
        return y.copy()
    r = jendela // 2
    n = len(y)
    # prefix sum agar O(n)
    cs = np.concatenate([[0.0], np.cumsum(y)])
    out = np.empty(n)
    for i in range(n):
        a, b = max(0, i - r), min(n, i + r + 1)
        out[i] = (cs[b] - cs[a]) / (b - a)
    return out


# ---------------------------------------------------------------------------
# 4. METRIK
# ---------------------------------------------------------------------------
def metrik_error(nilai, referensi):
    nilai = np.asarray(nilai, dtype=float)
    referensi = np.asarray(referensi, dtype=float)
    ok = ~(np.isnan(nilai) | np.isnan(referensi))
    e = nilai[ok] - referensi[ok]
    if len(e) == 0:
        return {"MAE": np.nan, "RMSE": np.nan, "Error maks": np.nan, "N": 0}
    return {
        "MAE": float(np.mean(np.abs(e))),
        "RMSE": float(np.sqrt(np.mean(e ** 2))),
        "Error maks": float(np.max(np.abs(e))),
        "N": int(len(e)),
    }


def snr_db(sinyal_bersih, sinyal_berisik):
    s = np.asarray(sinyal_bersih, dtype=float)
    x = np.asarray(sinyal_berisik, dtype=float)
    ok = ~(np.isnan(s) | np.isnan(x))
    s0 = s[ok] - np.mean(s[ok])
    noise = x[ok] - s[ok]
    p_n = np.mean(noise ** 2)
    if p_n == 0:
        return np.inf
    return float(10 * np.log10(np.mean(s0 ** 2) / p_n))
