"""
Model SiagaStudi: menghitung skor risiko, penjelasan faktor, dan saran tindak lanjut.

Bobot dibaca dari model/siagastudi_model.json (hasil model/train.py), sehingga aplikasi
tidak membutuhkan scikit-learn saat dijalankan.
"""
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_PATH = os.path.join(ROOT, "model", "siagastudi_model.json")

BATAS_SEDANG = 35   # skor >= 35 : risiko sedang
BATAS_TINGGI = 65   # skor >= 65 : risiko tinggi

# Rentang nilai yang masuk akal untuk validasi input
RENTANG = {
    "ips1": (0, 4), "ips2": (0, 4),
    "mk_gagal1": (0, 15), "mk_gagal2": (0, 15),
    "rasio_lulus1": (0, 1), "rasio_lulus2": (0, 1),
    "tunggakan": (0, 1), "ukt_lancar": (0, 1), "beasiswa": (0, 1),
    "usia_masuk": (16, 60),
}

# Saran tindak lanjut untuk faktor yang menaikkan risiko
SARAN = {
    "mk_gagal1": "Bahas mata kuliah yang tidak lulus, susun rencana mengulang, dan tawarkan tutor sebaya.",
    "mk_gagal2": "Bahas mata kuliah yang tidak lulus, susun rencana mengulang, dan tawarkan tutor sebaya.",
    "rasio_lulus1": "Tinjau beban SKS semester berikutnya agar sesuai kemampuan mahasiswa.",
    "rasio_lulus2": "Tinjau beban SKS semester berikutnya agar sesuai kemampuan mahasiswa.",
    "ips1": "Tawarkan konsultasi akademik dan bantu menyusun strategi belajar.",
    "ips2": "Tawarkan konsultasi akademik dan bantu menyusun strategi belajar.",
    "tunggakan": "Rujuk ke bagian keuangan untuk membahas opsi cicilan atau keringanan.",
    "ukt_lancar": "Tanyakan kendala pembayaran UKT dan hubungkan dengan bagian keuangan.",
    "beasiswa": "Informasikan peluang beasiswa yang sedang dibuka.",
    "usia_masuk": "Tanyakan apakah mahasiswa bekerja dan pastikan jadwal kuliahnya memungkinkan.",
}
# Faktor konteks: ditampilkan, tetapi tidak boleh dijadikan dasar penilaian terhadap mahasiswa
FAKTOR_KONTEKS = {"usia_masuk"}


class ModelSiagaStudi:
    def __init__(self, path=MODEL_PATH):
        with open(path, encoding="utf-8") as f:
            self.data = json.load(f)
        self.versi = self.data["versi"]
        self.label = self.data["label"]

    def tahap_untuk(self, fitur):
        """Pakai tahap lanjut bila data semester 2 tersedia, selain itu tahap awal."""
        lanjut = self.data["tahap"]["lanjut"]["fitur"]
        if all(fitur.get(k) is not None for k in lanjut):
            return "lanjut"
        return "awal"

    def validasi(self, fitur, tahap):
        salah = []
        wajib = self.data["tahap"][tahap]["fitur"]
        for k in RENTANG:
            v = fitur.get(k)
            if v is None:
                if k in wajib:
                    salah.append(f"{self.label[k]} belum diisi")
                continue
            lo, hi = RENTANG[k]
            if not (lo <= float(v) <= hi):
                salah.append(f"{self.label[k]} harus antara {lo} dan {hi}")
        return salah

    def prediksi(self, fitur, tahap=None):
        tahap = tahap or self.tahap_untuk(fitur)
        salah = self.validasi(fitur, tahap)
        if salah:
            raise ValueError("; ".join(salah))
        m = self.data["tahap"][tahap]
        z = m["intercept"]
        kontribusi = []
        for k, mu, sd, w in zip(m["fitur"], m["mean"], m["scale"], m["coef"]):
            c = w * (float(fitur[k]) - mu) / sd
            z += c
            kontribusi.append({"fitur": k, "label": self.label[k], "nilai": float(fitur[k]),
                               "kontribusi": round(c, 3), "konteks": k in FAKTOR_KONTEKS})
        p = 1 / (1 + math.exp(-z))
        skor = round(p * 100)
        tingkat = "tinggi" if skor >= BATAS_TINGGI else "sedang" if skor >= BATAS_SEDANG else "rendah"
        kontribusi.sort(key=lambda x: -abs(x["kontribusi"]))
        saran = list(dict.fromkeys(SARAN[c["fitur"]] for c in kontribusi if c["kontribusi"] > 0.15))[:3]
        if not saran:
            saran = ["Belum ada faktor risiko yang menonjol. Lanjutkan pemantauan rutin saat perwalian."]
        return {"tahap": tahap, "skor": skor, "peluang": round(p, 4), "tingkat": tingkat,
                "faktor": kontribusi, "saran": saran, "model_versi": self.versi}

    def kartu_model(self):
        return {"versi": self.versi, "dataset": self.data["dataset"],
                "tahap": {t: {"fitur": [self.label[k] for k in v["fitur"]], "metrik": v["metrik"]}
                          for t, v in self.data["tahap"].items()},
                "batas": {"sedang": BATAS_SEDANG, "tinggi": BATAS_TINGGI}}
