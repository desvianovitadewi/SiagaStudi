"""
Melatih dan mengevaluasi model SiagaStudi.

Data: UCI "Predict Students' Dropout and Academic Success" (Realinho dkk., 2022),
4.424 mahasiswa. Target: 1 = putus kuliah (Dropout), 0 = lulus atau masih kuliah.

Keluaran:
  model/siagastudi_model.json   bobot model untuk aplikasi (tanpa perlu scikit-learn)
  model/evaluation.json         seluruh hasil evaluasi
  docs/figures/*.png            grafik untuk laporan
Jalankan: python model/train.py
"""
import json, os
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_validate
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.dummy import DummyClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (accuracy_score, precision_score, recall_score, f1_score,
                             roc_auc_score, confusion_matrix, roc_curve, brier_score_loss)
from sklearn.calibration import calibration_curve

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEED = 42
FIG = os.path.join(ROOT, "docs", "figures")
os.makedirs(FIG, exist_ok=True)

# ---------------------------------------------------------------- data
raw = pd.read_csv(os.path.join(ROOT, "data", "uci_dropout.csv"), sep=";")
raw.columns = [c.strip() for c in raw.columns]
s1, s2 = "Curricular units 1st sem ", "Curricular units 2nd sem "

def rasio(app, enr):
    return np.where(enr > 0, app / enr.replace(0, 1), 0.0)

df = pd.DataFrame({
    "ips1": raw[s1 + "(grade)"] / 20 * 4,                 # skala 0-20 dikonversi ke 0-4
    "mk_lulus1": raw[s1 + "(approved)"],
    "mk_gagal1": (raw[s1 + "(enrolled)"] - raw[s1 + "(approved)"]).clip(lower=0),
    "rasio_lulus1": rasio(raw[s1 + "(approved)"], raw[s1 + "(enrolled)"]),
    "mk_tanpa_ujian1": raw[s1 + "(without evaluations)"],
    "ips2": raw[s2 + "(grade)"] / 20 * 4,
    "mk_lulus2": raw[s2 + "(approved)"],
    "mk_gagal2": (raw[s2 + "(enrolled)"] - raw[s2 + "(approved)"]).clip(lower=0),
    "rasio_lulus2": rasio(raw[s2 + "(approved)"], raw[s2 + "(enrolled)"]),
    "mk_tanpa_ujian2": raw[s2 + "(without evaluations)"],
    "tunggakan": raw["Debtor"],
    "ukt_lancar": raw["Tuition fees up to date"],
    "beasiswa": raw["Scholarship holder"],
    "usia_masuk": raw["Age at enrollment"],
})
y = (raw["Target"] == "Dropout").astype(int).values
gender = np.where(raw["Gender"] == 1, "Laki-laki", "Perempuan")
umur = np.where(raw["Age at enrollment"] <= 22, "Usia masuk <= 22", "Usia masuk > 22")

LABEL = {
    "ips1": "IPS semester 1", "mk_lulus1": "MK lulus semester 1", "mk_gagal1": "MK tidak lulus semester 1",
    "rasio_lulus1": "Rasio kelulusan MK semester 1", "mk_tanpa_ujian1": "MK tanpa ujian semester 1",
    "ips2": "IPS semester 2", "mk_lulus2": "MK lulus semester 2", "mk_gagal2": "MK tidak lulus semester 2",
    "rasio_lulus2": "Rasio kelulusan MK semester 2", "mk_tanpa_ujian2": "MK tanpa ujian semester 2",
    "tunggakan": "Menunggak pembayaran", "ukt_lancar": "UKT dibayar tepat waktu",
    "beasiswa": "Penerima beasiswa", "usia_masuk": "Usia saat masuk",
}
TAHAP = {
    # dipilih agar semua bobot searah dengan logika (mis. MK tidak lulus selalu menaikkan risiko)
    "awal": ["ips1", "mk_gagal1", "rasio_lulus1", "tunggakan", "ukt_lancar", "beasiswa", "usia_masuk"],
    "lanjut": ["mk_gagal1", "ips2", "mk_gagal2", "rasio_lulus2", "tunggakan", "ukt_lancar", "beasiswa", "usia_masuk"],
}
SEMUA36 = [c for c in raw.columns if c != "Target"]

idx = np.arange(len(df))
tr, te = train_test_split(idx, test_size=0.2, stratify=y, random_state=SEED)
cv = StratifiedKFold(5, shuffle=True, random_state=SEED)

def lr():
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight="balanced", C=1.0))

def metrik(yt, p, pr=None):
    m = dict(accuracy=accuracy_score(yt, p), precision=precision_score(yt, p, zero_division=0),
             recall=recall_score(yt, p), f1=f1_score(yt, p))
    m["auc"] = roc_auc_score(yt, pr) if pr is not None else 0.5
    return {k: round(float(v), 4) for k, v in m.items()}

hasil = {"dataset": {"nama": "UCI Predict Students' Dropout and Academic Success", "n": int(len(df)),
                     "dropout": int(y.sum()), "bukan_dropout": int(len(y) - y.sum()),
                     "n_latih": int(len(tr)), "n_uji": int(len(te))}}

# ---------------------------------------------------------------- 1. perbandingan model
models = {
    "Baseline (selalu tidak berisiko)": lambda: DummyClassifier(strategy="most_frequent"),
    "Logistic Regression": lr,
    "Random Forest": lambda: RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=SEED, n_jobs=-1),
    "Gradient Boosting": lambda: HistGradientBoostingClassifier(class_weight="balanced", random_state=SEED),
}
paket = {"Tahap awal (7 fitur, akhir semester 1)": (df, TAHAP["awal"]),
         "Tahap lanjut (8 fitur, akhir semester 2)": (df, TAHAP["lanjut"]),
         "Semua fitur dataset (36 fitur)": (raw, SEMUA36)}
banding = []
for pn, (src, cols) in paket.items():
    X = src[cols].values
    for mn, mk in models.items():
        m = mk(); m.fit(X[tr], y[tr])
        pr = m.predict_proba(X[te])[:, 1]
        r = metrik(y[te], m.predict(X[te]), pr if not mn.startswith("Baseline") else None)
        c = cross_validate(mk(), X, y, cv=cv, scoring=["recall", "f1", "roc_auc"])
        r.update(cv_recall=round(float(c["test_recall"].mean()), 4), cv_recall_sd=round(float(c["test_recall"].std()), 4),
                 cv_f1=round(float(c["test_f1"].mean()), 4), cv_auc=round(float(c["test_roc_auc"].mean()), 4))
        banding.append(dict(paket=pn, model=mn, **r))
hasil["perbandingan"] = banding

# ---------------------------------------------------------------- 2. model final per tahap
export = {"versi": "2.0", "dataset": hasil["dataset"]["nama"], "label": LABEL, "tahap": {}}
hasil["final"] = {}
for t, cols in TAHAP.items():
    X = df[cols].values
    m = lr(); m.fit(X[tr], y[tr])
    sc, cl = m.named_steps["standardscaler"], m.named_steps["logisticregression"]
    pr = m.predict_proba(X[te])[:, 1]
    p = (pr >= 0.5).astype(int)
    cm = confusion_matrix(y[te], p).tolist()
    # ambang alternatif
    ambang = []
    for th in [0.3, 0.4, 0.5, 0.6, 0.7]:
        pp = (pr >= th).astype(int)
        ambang.append(dict(ambang=th, **metrik(y[te], pp, pr), ditandai=int(pp.sum())))
    # keadilan
    adil = []
    for nama, grp in [("Gender", gender), ("Usia masuk", umur)]:
        for g in np.unique(grp[te]):
            msk = grp[te] == g
            adil.append(dict(atribut=nama, kelompok=str(g), n=int(msk.sum()), dropout=int(y[te][msk].sum()),
                             **metrik(y[te][msk], p[msk], pr[msk])))
    # kalibrasi
    fy, fx = calibration_curve(y[te], pr, n_bins=10)
    hasil["final"][t] = dict(fitur=cols, metrik=metrik(y[te], p, pr), confusion=cm, ambang=ambang,
                             keadilan=adil, brier=round(float(brier_score_loss(y[te], pr)), 4),
                             bobot={c: round(float(w), 4) for c, w in zip(cols, cl.coef_[0])})
    export["tahap"][t] = dict(fitur=cols, mean=[float(v) for v in sc.mean_], scale=[float(v) for v in sc.scale_],
                              coef=[float(v) for v in cl.coef_[0]], intercept=float(cl.intercept_[0]),
                              metrik=hasil["final"][t]["metrik"])
    # grafik
    fpr, tpr, _ = roc_curve(y[te], pr)
    plt.figure(figsize=(4.2, 4)); plt.plot(fpr, tpr, color="#0f5c63", lw=2, label=f"AUC = {hasil['final'][t]['metrik']['auc']:.3f}".replace(".", ","))
    plt.plot([0, 1], [0, 1], "--", color="#999"); plt.xlabel("False positive rate"); plt.ylabel("True positive rate (recall)")
    plt.title(f"Kurva ROC, tahap {t}"); plt.legend(loc="lower right"); plt.tight_layout(); plt.savefig(f"{FIG}/roc_{t}.png", dpi=160); plt.close()
    plt.figure(figsize=(4.2, 4)); plt.plot(fx, fy, "o-", color="#0f5c63"); plt.plot([0, 1], [0, 1], "--", color="#999")
    plt.xlabel("Peluang prediksi"); plt.ylabel("Proporsi dropout sebenarnya"); plt.title(f"Kalibrasi, tahap {t}")
    plt.tight_layout(); plt.savefig(f"{FIG}/kalibrasi_{t}.png", dpi=160); plt.close()
    o = np.argsort(np.abs(cl.coef_[0]))
    plt.figure(figsize=(6, 0.38 * len(cols) + 0.8))
    plt.barh([LABEL[cols[i]] for i in o], cl.coef_[0][o], color=["#c0392b" if w > 0 else "#2f8a5b" for w in cl.coef_[0][o]])
    plt.axvline(0, color="#333", lw=.8); plt.xlabel("Bobot (positif = menaikkan risiko)"); plt.title(f"Bobot faktor, tahap {t}")
    plt.tight_layout(); plt.savefig(f"{FIG}/bobot_{t}.png", dpi=160); plt.close()

json.dump(export, open(os.path.join(ROOT, "model", "siagastudi_model.json"), "w"), indent=1)
json.dump(hasil, open(os.path.join(ROOT, "model", "evaluation.json"), "w"), indent=1, ensure_ascii=False)

# contoh data demo: 40 mahasiswa dari data uji (identitas fiktif)
rng = np.random.default_rng(7)
pick = rng.choice(te, 40, replace=False)
demo = df.iloc[pick].copy(); demo["dropout_aktual"] = y[pick]
demo.to_csv(os.path.join(ROOT, "data", "contoh_mahasiswa_uji.csv"), index=False)
print(pd.DataFrame(banding).to_string())
for t in TAHAP: print(t, hasil["final"][t]["metrik"], hasil["final"][t]["confusion"])
