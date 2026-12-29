"""Uji dasar model dan API SiagaStudi. Jalankan: python -m pytest tests"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
os.environ["SIAGASTUDI_DB"] = os.path.join(tempfile.mkdtemp(), "uji.db")
import pytest
from model import ModelSiagaStudi

M = ModelSiagaStudi()
AMAN = dict(ips1=3.5, mk_gagal1=0, rasio_lulus1=1, tunggakan=0, ukt_lancar=1, beasiswa=1, usia_masuk=18)
RAWAN = dict(ips1=1.2, mk_gagal1=5, rasio_lulus1=0.2, tunggakan=1, ukt_lancar=0, beasiswa=0, usia_masuk=30)


def test_skor_rentang():
    h = M.prediksi(AMAN)
    assert 0 <= h["skor"] <= 100 and h["tahap"] == "awal"


def test_mahasiswa_rawan_lebih_tinggi():
    assert M.prediksi(RAWAN)["skor"] > M.prediksi(AMAN)["skor"]
    assert M.prediksi(RAWAN)["tingkat"] == "tinggi"
    assert M.prediksi(AMAN)["tingkat"] == "rendah"


def test_tahap_lanjut_dipakai_jika_data_lengkap():
    f = dict(AMAN, ips2=3.4, mk_gagal2=0, rasio_lulus2=1)
    assert M.prediksi(f)["tahap"] == "lanjut"


def test_validasi_menolak_nilai_salah():
    with pytest.raises(ValueError):
        M.prediksi(dict(AMAN, ips1=5))
    with pytest.raises(ValueError):
        M.prediksi({k: v for k, v in AMAN.items() if k != "ukt_lancar"})


def test_penjelasan_dan_saran_ada():
    h = M.prediksi(RAWAN)
    assert len(h["faktor"]) == 7 and 1 <= len(h["saran"]) <= 3


def test_api_hak_akses():
    import server
    c = server.app.test_client()
    assert c.get("/api/mahasiswa").status_code == 401
    assert c.post("/api/login", json={"username": "dosenpa1", "password": "salah"}).status_code == 401
    assert c.post("/api/login", json={"username": "dosenpa1", "password": "demo123"}).status_code == 200
    data = c.get("/api/mahasiswa").get_json()
    assert data and all(r["pa_id"] == 1 for r in data)          # dosen PA hanya melihat bimbingannya
    lain = c.get("/api/mahasiswa/2")                             # mahasiswa milik dosenpa2
    assert lain.status_code == 404
    assert c.get("/api/laporan").status_code == 403              # laporan hanya untuk kaprodi


def test_jadwal_konsultasi():
    import server
    c = server.app.test_client()
    c.post("/api/login", json={"username": "dosenpa1", "password": "demo123"})
    lalu = c.post("/api/mahasiswa/1/tindak-lanjut", json={"jenis": "Konsultasi akademik", "catatan": "uji", "jadwal_berikutnya": "2020-01-01"})
    assert lalu.status_code == 400
    ok = c.post("/api/mahasiswa/1/tindak-lanjut", json={"jenis": "Konsultasi akademik", "catatan": "uji", "jadwal_berikutnya": "2099-01-05"})
    assert ok.status_code == 200
    baris = [r for r in c.get("/api/mahasiswa").get_json() if r["id"] == 1][0]
    assert baris["jadwal_berikutnya"] == "2099-01-05"
