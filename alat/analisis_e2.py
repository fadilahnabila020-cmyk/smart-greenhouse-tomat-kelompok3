"""E2: baca 4 file data/e2_<kondisi>_qos<0|1>.csv, buat tabel e2_hasil.csv dan grafik e2_latensi.png.
Latensi = dari perintah dikirim dashboard sampai relay bergerak. Perintah hilang = tidak pernah dibalas.
Perintah yang sampai tetapi tidak mengubah relay (perintah sebelumnya hilang) tidak punya latensi relay dan dihitung terpisah."""
import csv, pathlib
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
D = pathlib.Path(__file__).resolve().parent.parent / "data"
data, label, tabel = [], [], []
for k in ("normal", "gangguan"):
    for q in (0, 1):
        with open(D/f"e2_{k}_qos{q}.csv", newline="") as f: r = list(csv.DictReader(f))
        if len(r) != 30: raise SystemExit(f"e2_{k}_qos{q}.csv berisi {len(r)} baris, harus 30")
        if "relay_bergerak" not in r[0]: raise SystemExit("Data E2 masih versi lama. Jalankan Eksperimen 2 dari dashboard dulu.")
        a = np.array([float(x["latensi_ms"]) for x in r if x["latensi_ms"]])
        hilang = sum(not x["relay_bergerak"] for x in r); diam = sum(x["relay_bergerak"] == "0" for x in r)
        data.append(a/1000); label.append(f"{k.capitalize()}\nQoS {q}")
        tabel.append([k, q, len(r), hilang, diam, round(100*hilang/len(r), 1), round(float(np.median(a)), 1),
                      round(float(np.percentile(a, 95)), 1), round(float(a.min()), 1), round(float(a.max()), 1)])
        print(tabel[-1])
with open(D/"e2_hasil.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["kondisi","qos","percobaan","hilang","relay_tidak_bergerak","persen_hilang","median_ms","p95_ms","min_ms","maks_ms"]); w.writerows(tabel)
fig, ax = plt.subplots(figsize=(6, 3.6))
b = ax.boxplot(data, tick_labels=label, patch_artist=True, medianprops={"color": "black"})
for i, p in enumerate(b["boxes"]): p.set_facecolor("#9ecae1" if i % 2 == 0 else "#3b7a57")
ax.set_yscale("log"); ax.set_yticks([.1, .2, .5, 1, 2, 5, 10, 20, 50], ["0,1", "0,2", "0,5", "1", "2", "5", "10", "20", "50"]); ax.minorticks_off(); ax.set_ylim(.05, 120)
for i, t in enumerate(tabel): ax.text(i+1, 70, f"hilang {t[3]}/30", ha="center", fontsize=8)
ax.set_ylabel("Latensi sampai relay bergerak\n(detik, skala log)"); fig.tight_layout(); fig.savefig(D/"e2_latensi.png", dpi=300)
