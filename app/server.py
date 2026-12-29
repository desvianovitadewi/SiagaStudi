"""
Backend SiagaStudi (Flask + SQLite).

Jalankan:  python app/server.py      lalu buka http://127.0.0.1:5000
Akun demo: dosenpa1 / demo123 (Dosen PA), dosenpa2 / demo123, kaprodi / demo123 (Ketua Prodi)
"""
import csv
import io
import json
import os
import sqlite3
from datetime import datetime
from functools import wraps

from flask import Flask, g, jsonify, request, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash

from model import ModelSiagaStudi

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)
DB_PATH = os.environ.get("SIAGASTUDI_DB", os.path.join(BASE, "siagastudi.db"))

app = Flask(__name__, static_folder=os.path.join(BASE, "static"), static_url_path="")
app.secret_key = os.environ.get("SIAGASTUDI_SECRET", "ganti-di-produksi")
MODEL = ModelSiagaStudi()

FITUR = ["ips1", "mk_gagal1", "rasio_lulus1", "ips2", "mk_gagal2", "rasio_lulus2",
         "tunggakan", "ukt_lancar", "beasiswa", "usia_masuk"]

SKEMA = """
CREATE TABLE IF NOT EXISTS pengguna (
  id INTEGER PRIMARY KEY, username TEXT UNIQUE, nama TEXT, peran TEXT CHECK(peran IN ('pa','kaprodi')),
  pw_hash TEXT);
CREATE TABLE IF NOT EXISTS mahasiswa (
  id INTEGER PRIMARY KEY, kode TEXT UNIQUE, nama TEXT, angkatan INTEGER, pa_id INTEGER REFERENCES pengguna(id),
  ips1 REAL, mk_gagal1 REAL, rasio_lulus1 REAL, ips2 REAL, mk_gagal2 REAL, rasio_lulus2 REAL,
  tunggakan INTEGER, ukt_lancar INTEGER, beasiswa INTEGER, usia_masuk INTEGER, diperbarui TEXT);
CREATE TABLE IF NOT EXISTS prediksi (
  id INTEGER PRIMARY KEY, mhs_id INTEGER REFERENCES mahasiswa(id), tahap TEXT, skor INTEGER, tingkat TEXT,
  hasil TEXT, model_versi TEXT, dibuat TEXT);
CREATE TABLE IF NOT EXISTS tindak_lanjut (
  id INTEGER PRIMARY KEY, mhs_id INTEGER REFERENCES mahasiswa(id), user_id INTEGER REFERENCES pengguna(id),
  tanggal TEXT, jenis TEXT, catatan TEXT, status TEXT, jadwal_berikutnya TEXT);
CREATE TABLE IF NOT EXISTS umpan_balik (
  id INTEGER PRIMARY KEY, prediksi_id INTEGER REFERENCES prediksi(id), user_id INTEGER REFERENCES pengguna(id),
  penilaian TEXT CHECK(penilaian IN ('sesuai','tidak_sesuai')), alasan TEXT, dibuat TEXT);
CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY, user_id INTEGER, aksi TEXT, detail TEXT, waktu TEXT);
"""

NAMA_DEPAN = ["Andi", "Bunga", "Citra", "Dimas", "Eka", "Fajar", "Gita", "Hadi", "Intan", "Joko", "Kartika",
              "Lukman", "Maya", "Nanda", "Oki", "Putri", "Rizki", "Sari", "Taufik", "Utami"]
NAMA_BELAKANG = ["Pratama", "Lestari", "Saputra", "Wulandari", "Hidayat", "Rahmawati", "Nugroho", "Anggraini"]


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def tutup(_):
    d = g.pop("db", None)
    if d is not None:
        d.close()


def audit(aksi, detail=""):
    db().execute("INSERT INTO audit(user_id, aksi, detail, waktu) VALUES (?,?,?,?)",
                 (session.get("uid"), aksi, detail, now()))


def fitur_dari(row):
    return {k: row[k] for k in FITUR}


def hitung_dan_simpan(mhs_id, fitur):
    h = MODEL.prediksi(fitur)
    db().execute("INSERT INTO prediksi(mhs_id, tahap, skor, tingkat, hasil, model_versi, dibuat) VALUES (?,?,?,?,?,?,?)",
                 (mhs_id, h["tahap"], h["skor"], h["tingkat"], json.dumps(h), h["model_versi"], now()))
    return h


def inisialisasi():
    baru = not os.path.exists(DB_PATH)
    con = sqlite3.connect(DB_PATH)
    con.executescript(SKEMA)
    kolom = [r[1] for r in con.execute("PRAGMA table_info(tindak_lanjut)")]
    if "jadwal_berikutnya" not in kolom:                      # migrasi dari versi sebelumnya
        con.execute("ALTER TABLE tindak_lanjut ADD COLUMN jadwal_berikutnya TEXT")
    if baru or con.execute("SELECT COUNT(*) FROM pengguna").fetchone()[0] == 0:
        akun = [("dosenpa1", "Dosen PA 1 (demo)", "pa"), ("dosenpa2", "Dosen PA 2 (demo)", "pa"),
                ("kaprodi", "Ketua Prodi (demo)", "kaprodi")]
        for u, n, p in akun:
            con.execute("INSERT INTO pengguna(username, nama, peran, pw_hash) VALUES (?,?,?,?)",
                        (u, n, p, generate_password_hash("demo123")))
        contoh = os.path.join(ROOT, "data", "contoh_mahasiswa_uji.csv")
        with open(contoh, encoding="utf-8") as f:
            for i, r in enumerate(csv.DictReader(f)):
                angkatan = 2024 if i % 2 == 0 else 2025      # angkatan 2025 baru punya data semester 1
                nama = f"{NAMA_DEPAN[i % 20]} {NAMA_BELAKANG[(i * 3) % 8]}"
                v = {k: float(r[k]) for k in FITUR}
                if angkatan == 2025:
                    v.update(ips2=None, mk_gagal2=None, rasio_lulus2=None)
                con.execute(f"INSERT INTO mahasiswa(kode, nama, angkatan, pa_id, {', '.join(FITUR)}, diperbarui) "
                            f"VALUES (?,?,?,?,{', '.join('?' * len(FITUR))},?)",
                            (f"MHS-{i + 1:03d}", nama, angkatan, 1 + ((i // 2) % 2), *[v[k] for k in FITUR], now()))
                h = MODEL.prediksi(v)
                con.execute("INSERT INTO prediksi(mhs_id, tahap, skor, tingkat, hasil, model_versi, dibuat) "
                            "VALUES (?,?,?,?,?,?,?)", (i + 1, h["tahap"], h["skor"], h["tingkat"], json.dumps(h),
                                                       h["model_versi"], now()))
    con.commit()
    con.close()


def butuh_login(peran=None):
    def dek(fn):
        @wraps(fn)
        def inner(*a, **kw):
            if "uid" not in session:
                return jsonify(error="Silakan masuk terlebih dahulu."), 401
            if peran and session.get("peran") != peran:
                return jsonify(error="Halaman ini hanya untuk " + peran + "."), 403
            return fn(*a, **kw)
        return inner
    return dek


def boleh_akses(mhs):
    return session.get("peran") == "kaprodi" or mhs["pa_id"] == session.get("uid")


# ------------------------------------------------------------------ halaman
@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


# ------------------------------------------------------------------ autentikasi
@app.post("/api/login")
def login():
    d = request.get_json(force=True)
    u = db().execute("SELECT * FROM pengguna WHERE username=?", (d.get("username", ""),)).fetchone()
    if not u or not check_password_hash(u["pw_hash"], d.get("password", "")):
        return jsonify(error="Username atau kata sandi salah."), 401
    session.update(uid=u["id"], peran=u["peran"], nama=u["nama"])
    audit("login")
    db().commit()
    return jsonify(id=u["id"], nama=u["nama"], peran=u["peran"])


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


@app.get("/api/me")
def me():
    if "uid" not in session:
        return jsonify(error="belum masuk"), 401
    return jsonify(id=session["uid"], nama=session["nama"], peran=session["peran"])


# ------------------------------------------------------------------ mahasiswa
SQL_DAFTAR = """
SELECT m.*, p.skor, p.tingkat, p.tahap, p.id AS prediksi_id, u.nama AS nama_pa,
  (SELECT COUNT(*) FROM tindak_lanjut t WHERE t.mhs_id = m.id) AS jml_tindak,
  (SELECT MIN(t.jadwal_berikutnya) FROM tindak_lanjut t WHERE t.mhs_id = m.id
     AND t.jadwal_berikutnya >= date('now','localtime')) AS jadwal_berikutnya
FROM mahasiswa m JOIN pengguna u ON u.id = m.pa_id
JOIN prediksi p ON p.id = (SELECT MAX(id) FROM prediksi WHERE mhs_id = m.id)
"""


@app.get("/api/mahasiswa")
@butuh_login()
def daftar():
    if session["peran"] == "kaprodi":
        rows = db().execute(SQL_DAFTAR + " ORDER BY p.skor DESC").fetchall()
    else:
        rows = db().execute(SQL_DAFTAR + " WHERE m.pa_id=? ORDER BY p.skor DESC", (session["uid"],)).fetchall()
    return jsonify([dict(r) for r in rows])


@app.get("/api/mahasiswa/<int:mid>")
@butuh_login()
def detail(mid):
    m = db().execute("SELECT m.*, u.nama AS nama_pa FROM mahasiswa m JOIN pengguna u ON u.id=m.pa_id WHERE m.id=?",
                     (mid,)).fetchone()
    if not m or not boleh_akses(m):
        return jsonify(error="Data tidak ditemukan atau bukan mahasiswa bimbingan Anda."), 404
    pr = db().execute("SELECT * FROM prediksi WHERE mhs_id=? ORDER BY id DESC", (mid,)).fetchall()
    tl = db().execute("SELECT t.*, u.nama AS oleh FROM tindak_lanjut t JOIN pengguna u ON u.id=t.user_id "
                      "WHERE mhs_id=? ORDER BY t.id DESC", (mid,)).fetchall()
    ub = db().execute("SELECT * FROM umpan_balik WHERE prediksi_id=?", (pr[0]["id"],)).fetchone()
    audit("lihat_mahasiswa", m["kode"])
    db().commit()
    return jsonify(mahasiswa=dict(m), prediksi=json.loads(pr[0]["hasil"]) | {"id": pr[0]["id"], "dibuat": pr[0]["dibuat"]},
                   riwayat=[{"skor": r["skor"], "tingkat": r["tingkat"], "tahap": r["tahap"], "dibuat": r["dibuat"]} for r in pr],
                   tindak_lanjut=[dict(t) for t in tl], umpan_balik=dict(ub) if ub else None)


@app.post("/api/mahasiswa/<int:mid>/tindak-lanjut")
@butuh_login()
def tambah_tindak(mid):
    m = db().execute("SELECT * FROM mahasiswa WHERE id=?", (mid,)).fetchone()
    if not m or not boleh_akses(m):
        return jsonify(error="Tidak diizinkan."), 403
    d = request.get_json(force=True)
    if not d.get("jenis") or not d.get("catatan", "").strip():
        return jsonify(error="Jenis dan catatan wajib diisi."), 400
    jadwal = (d.get("jadwal_berikutnya") or "").strip() or None
    if jadwal and jadwal < now()[:10]:
        return jsonify(error="Jadwal konsultasi berikutnya tidak boleh di masa lalu."), 400
    db().execute("INSERT INTO tindak_lanjut(mhs_id, user_id, tanggal, jenis, catatan, status, jadwal_berikutnya) "
                 "VALUES (?,?,?,?,?,?,?)",
                 (mid, session["uid"], d.get("tanggal") or now()[:10], d["jenis"], d["catatan"].strip(),
                  d.get("status", "direncanakan"), jadwal))
    audit("tambah_tindak_lanjut", m["kode"])
    db().commit()
    return jsonify(ok=True)


@app.post("/api/prediksi/<int:pid>/umpan-balik")
@butuh_login()
def umpan_balik(pid):
    d = request.get_json(force=True)
    if d.get("penilaian") not in ("sesuai", "tidak_sesuai"):
        return jsonify(error="Penilaian tidak valid."), 400
    db().execute("DELETE FROM umpan_balik WHERE prediksi_id=? AND user_id=?", (pid, session["uid"]))
    db().execute("INSERT INTO umpan_balik(prediksi_id, user_id, penilaian, alasan, dibuat) VALUES (?,?,?,?,?)",
                 (pid, session["uid"], d["penilaian"], d.get("alasan", ""), now()))
    audit("umpan_balik", f"prediksi {pid}: {d['penilaian']}")
    db().commit()
    return jsonify(ok=True)


@app.post("/api/simulasi")
@butuh_login()
def simulasi():
    d = request.get_json(force=True)
    try:
        return jsonify(MODEL.prediksi({k: d.get(k) for k in FITUR}, d.get("tahap")))
    except ValueError as e:
        return jsonify(error=str(e)), 400


@app.post("/api/import")
@butuh_login()
def impor():
    """Unggah CSV: kode,nama,angkatan,ips1,mk_gagal1,rasio_lulus1,ips2,mk_gagal2,rasio_lulus2,tunggakan,ukt_lancar,beasiswa,usia_masuk"""
    f = request.files.get("file")
    if not f:
        return jsonify(error="File CSV belum dipilih."), 400
    teks = f.read().decode("utf-8-sig")
    ok, gagal = 0, []
    for n, r in enumerate(csv.DictReader(io.StringIO(teks)), start=2):
        try:
            v = {k: (float(r[k]) if r.get(k, "").strip() != "" else None) for k in FITUR}
            MODEL.prediksi(v)                       # validasi
            ada = db().execute("SELECT id FROM mahasiswa WHERE kode=?", (r["kode"],)).fetchone()
            if ada:
                db().execute(f"UPDATE mahasiswa SET {', '.join(k + '=?' for k in FITUR)}, diperbarui=? WHERE id=?",
                             (*[v[k] for k in FITUR], now(), ada["id"]))
                mid = ada["id"]
            else:
                cur = db().execute(f"INSERT INTO mahasiswa(kode, nama, angkatan, pa_id, {', '.join(FITUR)}, diperbarui) "
                                   f"VALUES (?,?,?,?,{', '.join('?' * len(FITUR))},?)",
                                   (r["kode"], r.get("nama", r["kode"]), int(r.get("angkatan") or 0),
                                    session["uid"] if session["peran"] == "pa" else 1, *[v[k] for k in FITUR], now()))
                mid = cur.lastrowid
            hitung_dan_simpan(mid, v)
            ok += 1
        except (ValueError, KeyError) as e:
            gagal.append(f"Baris {n}: {e}")
    audit("impor_csv", f"{ok} berhasil, {len(gagal)} gagal")
    db().commit()
    return jsonify(berhasil=ok, gagal=gagal)


# ------------------------------------------------------------------ laporan prodi
@app.get("/api/laporan")
@butuh_login("kaprodi")
def laporan():
    rows = [dict(r) for r in db().execute(SQL_DAFTAR).fetchall()]
    per_tingkat = {t: sum(r["tingkat"] == t for r in rows) for t in ("tinggi", "sedang", "rendah")}
    per_pa = {}
    for r in rows:
        p = per_pa.setdefault(r["nama_pa"], {"total": 0, "tinggi": 0, "ditindak": 0})
        p["total"] += 1
        p["tinggi"] += r["tingkat"] == "tinggi"
        p["ditindak"] += (r["tingkat"] != "rendah" and r["jml_tindak"] > 0)
    perlu = [r for r in rows if r["tingkat"] != "rendah"]
    ub = db().execute("SELECT penilaian, COUNT(*) n FROM umpan_balik GROUP BY penilaian").fetchall()
    jenis = db().execute("SELECT jenis, COUNT(*) n FROM tindak_lanjut GROUP BY jenis ORDER BY n DESC").fetchall()
    return jsonify(total=len(rows), per_tingkat=per_tingkat, per_pa=per_pa,
                   cakupan=round(100 * sum(r["jml_tindak"] > 0 for r in perlu) / max(1, len(perlu))),
                   umpan_balik={r["penilaian"]: r["n"] for r in ub}, jenis_tindak={r["jenis"]: r["n"] for r in jenis})


@app.get("/api/audit")
@butuh_login("kaprodi")
def log_audit():
    rows = db().execute("SELECT a.waktu, COALESCE(u.nama,'-') AS pengguna, a.aksi, a.detail FROM audit a "
                        "LEFT JOIN pengguna u ON u.id=a.user_id ORDER BY a.id DESC LIMIT 100").fetchall()
    return jsonify([dict(r) for r in rows])


@app.get("/api/model")
def kartu_model():
    with open(os.path.join(ROOT, "model", "evaluation.json"), encoding="utf-8") as f:
        ev = json.load(f)
    return jsonify(MODEL.kartu_model() | {"evaluasi": {t: {k: ev["final"][t][k] for k in ("metrik", "confusion", "keadilan")}
                                                        for t in ev["final"]}})


inisialisasi()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=False)
