# SiagaStudi

Sistem peringatan dini berbasis AI untuk membantu dosen pembimbing akademik (PA) dan ketua program studi
mengenali mahasiswa yang berisiko putus kuliah, lengkap dengan alasan dan saran tindak lanjut.

Proyek ini dibuat untuk Ujian Akhir Semester mata kuliah Inovasi dan Entrepreneurship Kecerdasan Artifisial,
Magister Ilmu Komputer.

## Fitur

| Fitur | Keterangan |
|---|---|
| Skor risiko 0-100 | Dihitung dua tahap: **tahap awal** (akhir semester 1) dan **tahap lanjut** (akhir semester 2) |
| Penjelasan faktor | Setiap skor disertai faktor yang menaikkan dan menurunkan risiko |
| Saran tindak lanjut | Saran konkret untuk dosen PA sesuai faktor penyebab terbesar |
| Catatan tindak lanjut | Dosen PA mencatat pendampingan yang dilakukan, statusnya, dan jadwal konsultasi berikutnya |
| Umpan balik prediksi | Dosen PA menilai apakah prediksi sesuai; dipakai untuk memantau kesalahan dan melatih ulang model |
| Hak akses per peran | Dosen PA hanya melihat mahasiswa bimbingannya; kaprodi melihat seluruh prodi |
| Laporan prodi | Sebaran risiko, cakupan tindak lanjut per dosen PA, dan tingkat kesesuaian prediksi |
| Log aktivitas | Setiap akses dan perubahan data tercatat |
| Unggah CSV | Data dari SIAKAD dan bagian keuangan diunggah tiap akhir semester |
| Simulasi | Melihat pengaruh perubahan data terhadap skor (what-if) |

## Riwayat perubahan

| Versi | Perubahan |
|---|---|
| 1.0 (UTS) | Prototype satu halaman, model dilatih dengan data simulasi |
| 2.0 | Backend Flask + SQLite, login per peran, model dua tahap dari data UCI nyata, catatan tindak lanjut, umpan balik prediksi, laporan kaprodi, log audit |
| 2.1 | **Berdasarkan masukan survei pengguna (Desember 2026):** tampilan dirapikan untuk layar HP, dan catatan tindak lanjut kini memiliki jadwal konsultasi berikutnya yang tampil di daftar mahasiswa |

## Arsitektur singkat

```
SIAKAD / Keuangan --(CSV)--> Backend Flask --> Model (logistic regression, JSON) --> skor + penjelasan + saran
                                  |                                                      |
                               SQLite  <-- catatan tindak lanjut, umpan balik, log --   Dashboard web (dosen PA, kaprodi)
```

## Struktur folder

```
app/server.py           backend Flask + SQLite (REST API)
app/model.py            perhitungan skor, penjelasan, saran, validasi input
app/static/index.html   antarmuka web
model/train.py          pelatihan dan evaluasi model
model/siagastudi_model.json   bobot model yang dipakai aplikasi
model/evaluation.json   hasil evaluasi lengkap
data/                   dataset UCI dan contoh data uji
demo/SiagaStudi-demo.html     versi demo tanpa server (data tersimpan di browser)
tests/                  pengujian model dan API
docs/figures/           grafik evaluasi
```

## Menjalankan

Membutuhkan Python 3.10 atau lebih baru.

```
pip install flask
python app/server.py
```

Buka http://127.0.0.1:5000. Di Windows dapat juga klik dua kali `Jalankan SiagaStudi.bat`.

Akun demo (kata sandi `demo123`): `dosenpa1`, `dosenpa2` (Dosen PA), `kaprodi` (Ketua Program Studi).

Tanpa Python, buka `demo/SiagaStudi-demo.html` langsung di browser.

## Melatih ulang model

```
pip install -r requirements.txt
python model/train.py
python build_demo.py
python -m pytest tests
```

## Data dan model

Model dilatih dan diuji dengan dataset publik **Predict Students' Dropout and Academic Success**
(Realinho dkk., 2022, UCI Machine Learning Repository, lisensi CC BY 4.0) berisi 4.424 mahasiswa.
Target: putus kuliah (1) dibandingkan lulus atau masih kuliah (0). Pembagian data 80% latih dan 20% uji,
ditambah validasi silang 5 lipatan.

| Tahap | Fitur | Recall | Precision | F1 | AUC |
|---|---|---|---|---|---|
| Awal (akhir semester 1) | 7 | 76,8% | 75,2% | 0,76 | 0,898 |
| Lanjut (akhir semester 2) | 8 | 84,2% | 77,6% | 0,81 | 0,925 |

Nilai skala 0-20 pada dataset dikonversi ke skala IPS 0-4. Contoh mahasiswa pada aplikasi diambil dari data uji
dengan nama fiktif.

## Keterbatasan

- Dataset berasal dari perguruan tinggi di Portugal; model perlu dikalibrasi ulang dengan data kampus pengguna.
- Recall untuk mahasiswa yang masuk pada usia 22 tahun ke bawah lebih rendah daripada kelompok usia di atasnya.
- Data kehadiran dan aktivitas LMS belum tersedia pada dataset dan direncanakan untuk versi berikutnya.
- Skor adalah alat bantu pendampingan, bukan dasar sanksi akademik.
