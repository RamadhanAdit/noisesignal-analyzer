"""Uji unit algoritma numerik. Jalankan: python -m pytest -q"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import numerik as nm  # noqa: E402
from core import pipeline as pl  # noqa: E402
from core import simulasi as sm  # noqa: E402


def test_linier_sama_dengan_numpy():
    x = np.sort(np.random.default_rng(1).uniform(0, 10, 50))
    y = np.sin(x)
    xq = np.linspace(x[0], x[-1], 333)
    assert np.max(np.abs(nm.interpolasi_linier(x, y, xq) - np.interp(xq, x, y))) < 1e-12


def test_newton_eksak_untuk_polinom_kubik():
    x = np.linspace(-2, 3, 9)
    f = lambda t: 2 * t ** 3 - t ** 2 + 4 * t - 7  # noqa: E731
    xq = np.linspace(-2, 3, 41)
    assert np.max(np.abs(nm.interpolasi_newton(x, f(x), xq, orde=3) - f(xq))) < 1e-10


def test_tabel_beda_terbagi_manual():
    # contoh buku: f(x)=x^2 di x=0,1,2 -> f[x0,x1]=1, f[x0,x1,x2]=1
    F = nm.tabel_beda_terbagi([0, 1, 2], [0, 1, 4])
    assert np.isclose(F[0, 1], 1.0) and np.isclose(F[0, 2], 1.0)


def test_thomas_sama_dengan_solve():
    rng = np.random.default_rng(2)
    n = 20
    a, c = rng.uniform(0, 1, n), rng.uniform(0, 1, n)
    b = 4 + rng.uniform(0, 1, n)
    d = rng.uniform(-1, 1, n)
    M = np.diag(b) + np.diag(a[1:], -1) + np.diag(c[:-1], 1)
    assert np.allclose(nm.algoritma_thomas(a, b, c, d), np.linalg.solve(M, d))


def test_spline_melalui_titik_dan_konvergen_orde4():
    errs = []
    for n in (20, 40, 80):
        x = np.linspace(0, 2 * np.pi, n)
        xq = np.linspace(1, 5, 500)  # jauh dari ujung (syarat natural)
        assert np.allclose(nm.interpolasi_spline(x, np.sin(x), x), np.sin(x))
        errs.append(np.max(np.abs(nm.interpolasi_spline(x, np.sin(x), xq) - np.sin(xq))))
    orde = np.log2(errs[0] / errs[1]), np.log2(errs[1] / errs[2])
    assert min(orde) > 3.5


def test_orde_beda_hingga():
    t = np.linspace(0, 1, 2001)
    for metode, orde in [("Beda maju O(h)", 1), ("Beda pusat O(h²)", 2), ("Beda pusat 5 titik O(h⁴)", 4)]:
        e = []
        for k in (8, 4):
            dt = t[1] - t[0]
            d = nm.turunan(np.sin(5 * t), dt, metode, k, isi_tepi=False)
            ok = ~np.isnan(d)
            e.append(np.max(np.abs(d[ok] - 5 * np.cos(5 * t[ok]))))
        assert abs(np.log2(e[0] / e[1]) - orde) < 0.3, metode


def test_beda_pusat_sama_dengan_gradient():
    y = np.random.default_rng(3).normal(size=100)
    assert np.allclose(nm.turunan_pusat(y, 0.1)[1:-1], np.gradient(y, 0.1)[1:-1])


def test_hampel_menemukan_spike():
    y = np.sin(np.linspace(0, 10, 500))
    y[[50, 200, 333]] += 5
    assert set(np.where(nm.filter_hampel(y, 11, 5))[0]) == {50, 200, 333}


def test_jerk_referensi_adalah_turunan_akselerasi():
    p = sm.SKENARIO["Cacat bearing (outer race)"]
    t = np.linspace(0, 0.1, 200001)
    a = sm.akselerasi_referensi(t, p)
    j = sm.jerk_referensi(t, p)
    d = nm.turunan_pusat(a, t[1] - t[0])
    assert np.nanmax(np.abs(d[1:-1] - j[1:-1])) < 0.01 * np.max(np.abs(j))


def test_pipeline_status_tiap_skenario():
    harapan = {"Normal": "BAIK", "Unbalance (rotor tidak seimbang)": "WASPADA",
               "Misalignment (poros tidak sebaris)": "WASPADA", "Cacat bearing (outer race)": "WASPADA"}
    for nama, lvl in harapan.items():
        df, _ = sm.bangkitkan_data(sm.SKENARIO[nama], sm.ParameterAkuisisi())
        h = pl.analisis(df, pl.KonfigurasiAnalisis(), durasi=1.0)
        assert h.status["level"] == lvl, nama
        if "bearing" not in nama:
            assert abs(h.indikator["Estimasi kecepatan [rpm]"] - 1450) < 10
