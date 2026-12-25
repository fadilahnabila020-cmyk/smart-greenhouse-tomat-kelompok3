"""E2: baca 4 file data/e2_<kondisi>_qos<0|1>.csv, buat tabel e2_hasil.csv dan grafik e2_latensi.png."""
import csv, pathlib
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
D = pathlib.Path(__file__).resolve().parent.parent / "data"
data, label, tabel = [], [], []
for k in ("normal", "gangguan"):
    for q in (0, 1):
        with open(D/f"e2_{k}_qos{q}.csv", newline="") as f: r = list(csv.DictReader(f))
        if len(r) != 30: raise SystemExit(f"e2_{k}_qos{q}.csv berisi {len(r)} baris, harus 30")
        a = np.array([float(x["latensi_ms"]) for x in r if x["latensi_ms"]])
        hilang = len(r)-len(a)
        data.append(a/1000); label.append(f"{k.capitalize()}\nQoS {q}")
        tabel.append([k, q, len(r), hilang, round(100*hilang/len(r), 1), round(float(np.median(a)), 1),
                      round(float(np.percentile(a, 95)), 1), round(float(a.min()), 1), round(float(a.max()), 1)])
        print(tabel[-1])
with open(D/"e2_hasil.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["kondisi","qos","percobaan","hilang","persen_hilang","median_ms","p95_ms","min_ms","maks_ms"]); w.writerows(tabel)
fig, ax = plt.subplots(figsize=(6, 3.6))
b = ax.boxplot(data, tick_labels=label, patch_artist=True, medianprops={"color": "black"})
for i, p in enumerate(b["boxes"]): p.set_facecolor("#9ecae1" if i % 2 == 0 else "#3b7a57")
ax.set_yscale("log"); ax.set_yticks([.5, 1, 2, 5, 10, 20, 50], ["0,5", "1", "2", "5", "10", "20", "50"]); ax.minorticks_off(); ax.set_ylim(.3, 120)
for i, t in enumerate(tabel): ax.text(i+1, 70, f"hilang {t[3]}/30", ha="center", fontsize=8)
ax.set_ylabel("Latensi perintah (detik, skala log)"); fig.tight_layout(); fig.savefig(D/"e2_latensi.png", dpi=300)
