"""
Membuat versi demo SiagaStudi yang berjalan tanpa server (satu file HTML).
Model dan contoh data disisipkan ke dalam halaman; data demo tersimpan di browser.
Jalankan: python build_demo.py  ->  demo/SiagaStudi-demo.html
"""
import csv, json, os
ROOT = os.path.dirname(os.path.abspath(__file__))
FITUR = ["ips1","mk_gagal1","rasio_lulus1","ips2","mk_gagal2","rasio_lulus2","tunggakan","ukt_lancar","beasiswa","usia_masuk"]
D = ["Andi","Bunga","Citra","Dimas","Eka","Fajar","Gita","Hadi","Intan","Joko","Kartika","Lukman","Maya","Nanda","Oki","Putri","Rizki","Sari","Taufik","Utami"]
B = ["Pratama","Lestari","Saputra","Wulandari","Hidayat","Rahmawati","Nugroho","Anggraini"]
model = json.load(open(os.path.join(ROOT, "model", "siagastudi_model.json"), encoding="utf-8"))
ev = json.load(open(os.path.join(ROOT, "model", "evaluation.json"), encoding="utf-8"))
contoh = []
for i, r in enumerate(csv.DictReader(open(os.path.join(ROOT, "data", "contoh_mahasiswa_uji.csv"), encoding="utf-8"))):
    ang = 2024 if i % 2 == 0 else 2025
    v = {k: float(r[k]) for k in FITUR}
    if ang == 2025: v.update(ips2=None, mk_gagal2=None, rasio_lulus2=None)
    contoh.append(dict(id=i + 1, kode=f"MHS-{i + 1:03d}", nama=f"{D[i % 20]} {B[(i * 3) % 8]}", angkatan=ang, pa_id=1 + ((i // 2) % 2), **v))
kartu = {"versi": model["versi"], "dataset": ev["dataset"],
         "tahap": {t: {"fitur": [model["label"][k] for k in v["fitur"]], "metrik": v["metrik"]} for t, v in model["tahap"].items()},
         "batas": {"sedang": 35, "tinggi": 65},
         "evaluasi": {t: {k: ev["final"][t][k] for k in ("metrik", "confusion", "keadilan")} for t in ev["final"]}}
html = open(os.path.join(ROOT, "app", "static", "index.html"), encoding="utf-8").read()
emb = json.dumps({"model": model, "contoh": contoh, "kartu": kartu}, ensure_ascii=False).replace("</", "<\\/")
html = html.replace('<script id="embedded" type="application/json">null</script>', f'<script id="embedded" type="application/json">{emb}</script>')
os.makedirs(os.path.join(ROOT, "demo"), exist_ok=True)
open(os.path.join(ROOT, "demo", "SiagaStudi-demo.html"), "w", encoding="utf-8").write(html)
print("demo/SiagaStudi-demo.html", len(html))
