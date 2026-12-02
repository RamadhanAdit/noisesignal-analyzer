# NoiseSignal Analyzer: Sistem Analisis Sinyal dan Noise Sensor

Proyek Akhir Metode Numerik · Adittio Ramadhan (2126640020) · Bidang Sinyal & Telekomunikasi

<p align="center">
  <img src="poster/Poster_NoiseSignal_Analyzer.png" alt="Poster NoiseSignal Analyzer" width="800">
</p>

## Studi kasus

Monitoring getaran **motor induksi 3 fasa 2,2 kW (1450 rpm) penggerak pompa air**.
Akselerometer **ADXL345** dibaut di rumah bearing sisi beban, dibaca **ESP32** lewat SPI
pada 3200 Hz, dan dikirim per paket 16 sampel lewat **WiFi/MQTT** ke dashboard.

Data diperoleh dengan **simulasi** (sinyal referensi analitik + noise sintetis), sesuai panduan scope.
Semua data diberi label "DATA SIMULASI" di dashboard. Gangguan yang dimodelkan:

| Gangguan | Asal di sistem nyata | Penanganan numerik |
|---|---|---|
| Noise putih (σ 0,01 g) | noise elektronik sensor MEMS | rata-rata rekaman berulang |
| Interferensi 50 Hz | kabel daya motor | (terlihat pada residual) |
| Kuantisasi 3,9 mg | ADC 13-bit ADXL345 | – |
| Spike / glitch | gangguan SPI akibat EMI | buang spike (ambang sederhana) |
| Jitter timestamp (σ 20 µs) | latensi interrupt ESP32 | **interpolasi** ke grid seragam |
| Paket hilang (5%) | WiFi/MQTT | **interpolasi** pengisi celah |

Kondisi motor yang bisa disimulasikan: **Normal**, **Unbalance**, **Misalignment**, **Cacat bearing (outer race)**, dan **Unbalance berat (kondisi bahaya)**.

## Algoritma numerik (ditulis sendiri di `core/numerik.py`)

Fokus pada dua topik Metode Numerik:

- **Interpolasi**: linier (bawaan) dan Newton beda terbagi lokal orde 3 (tabel beda terbagi + Horner)
  sebagai pembanding. Dipakai untuk mengoreksi jitter timestamp dan mengisi paket yang hilang.
- **Diferensiasi numerik**: beda maju O(h), beda mundur O(h), beda pusat O(h²),
  dengan langkah h = k·Δt yang bisa diatur. Dipakai untuk menghitung **jerk da/dt**.
- Pra-proses sederhana: spike dibuang bila |yᵢ − (yᵢ₋₁ + yᵢ₊₁)/2| > 1 g, lalu rekaman berulang dirata-rata.

Output: sinyal getaran, jerk, indikator (RMS, puncak, crest factor, kurtosis) dan status **BAIK / WASPADA / BAHAYA**.

NumPy hanya dipakai untuk array dan aritmetika dasar. `np.interp` dan `np.gradient` hanya dipakai
di menu Evaluation sebagai **pembanding**.

## Menu dashboard

1. **Overview**: studi kasus, diagram sistem, variabel input/output, batas operasi, daftar algoritma.
2. **Data Management**: bangkitkan simulasi (parameter motor, noise, jaringan), upload CSV, unduh data mentah/log.
3. **Numerical Computation**: atur metode dan jalankan, telusuri perhitungan manual (beda pusat, tabel beda terbagi Newton).
4. **Visualization**: sinyal mentah vs referensi vs hasil, jerk, histogram noise, perbandingan beda maju/mundur/pusat, rekaman berulang.
5. **Evaluation**: error & residual terhadap referensi, perbandingan metode interpolasi dan turunan, studi ukuran langkah h
   (orde empiris), efek perekaman berulang, efek koreksi jitter, validasi vs NumPy, uji hold-out.
6. **Engineering Interpretation**: status BAIK/WASPADA/BAHAYA, indikator, interpretasi, keterbatasan, rekomendasi.
7. **Report**: unduh laporan HTML (bisa dicetak ke PDF), hasil komputasi CSV, konfigurasi JSON.

## Cara menjalankan

```bash
pip install -r requirements.txt
streamlit run app.py
```

Buka http://localhost:8501. Uji unit: `python -m pytest -q`.

## Format CSV untuk data sensor sungguhan

```
run,t_s,a_g
1,0.0000000,0.0351
1,0.0003366,0.2613
```

`t_s` dalam detik (timestamp asli dari ESP32), `a_g` dalam g, `run` opsional. Contoh ada di folder `data/`.

## Struktur

```
app.py               dashboard Streamlit (7 menu)
tampilan.py          tema gelap, CSS, kartu KPI, gauge, ilustrasi motor (khusus tampilan)
.streamlit/config.toml  tema dashboard (gelap)
core/numerik.py      algoritma numerik inti
core/simulasi.py     model motor + model akuisisi sensor
core/pipeline.py     alur analisis + indikator + status
core/evaluasi.py     skenario uji & validasi
core/laporan.py      pembuat laporan HTML
tests/               uji unit (9 uji)
data/                contoh data simulasi 5 kondisi (3 rekaman masing-masing); status: normal = BAIK,
                     unbalance/misalignment/bearing = WASPADA, bahaya_unbalance_berat = BAHAYA
```

## Asumsi & keterbatasan

- Data simulasi; batas status (RMS 0,10 / 0,25 g, kurtosis 4) adalah asumsi awal yang harus dikalibrasi dari baseline motor sehat.
- Tanpa analisis spektrum (FFT), unbalance dan misalignment belum dibedakan otomatis.
- Celah paket > 5 ms tidak dapat direkonstruksi dengan andal, sehingga titik di celah tidak dipakai untuk indikator.
- Resonansi di atas 1600 Hz tidak teramati pada fs 3200 Hz (batas Nyquist).
