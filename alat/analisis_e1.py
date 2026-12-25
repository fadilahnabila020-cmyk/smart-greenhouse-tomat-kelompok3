"""E1: baca data/e1_mentah.txt (salinan Serial Wokwi), putar ulang ke 4 varian, buat tabel + grafik."""
import csv, pathlib, statistics as st, sys
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
D = pathlib.Path(__file__).resolve().parent.parent / "data"
N, W, LO, HI = 3600, 10, 40, 60
VAR = ["Ambang tunggal", "Ambang + filter", "Hysteresis", "Hysteresis + filter"]
x, cek, esp = {}, {}, {}
baris = []
for b in (D / "e1_mentah.txt").read_text(encoding="utf-8", errors="ignore").splitlines():
    b = b.strip()
    if b[:2] in ("D,", "C,", "S,") or b == "SELESAI": baris.append(b)
    elif baris and b and b[0] in ",0123456789": baris[-1] += b   # baris yang terlipat saat disalin
for b in baris:
    p = b.strip().split(",")
    if p[0] == "D": x.setdefault(int(p[1]), {})[int(p[2])] = [int(v) for v in p[3:]]
    elif p[0] == "C": cek[int(p[1])] = int(p[2])
    elif p[0] == "S": esp[int(p[1])] = [int(v) for v in p[2:]]
def ma(a): a = np.round(np.asarray(a)*10, 6); c = np.cumsum(np.r_[0, a]); i = np.arange(1, len(a)+1); j = np.maximum(0, i-W); return (c[i]-c[j])/(10*(i-j))
def switching(a, hyst):
    on, n = False, 0
    for v in a:
        b = (v < LO) or (on and hyst and v <= HI)
        n += int(b != on); on = b
    return n
k = np.arange(N) % 1800
dasar = np.where(k < 1500, 65-29*k/1500, 36+29*(k-1500)/300)
if len(x) != 5: sys.exit(f"Data tidak lengkap: ada {len(x)} ulangan, harus 5. Salin ulang Serial Monitor.")
hasil, sd0, sd1 = [], [], []
for u in sorted(x):
    xi = [v for i in sorted(x[u]) for v in x[u][i]]
    h = 0
    for v in xi: h = (h*31+v) & 0xFFFFFFFF
    if len(xi) != N or h != cek.get(u): sys.exit(f"Ulangan {u} terpotong/berubah ({len(xi)}/{N}). Salin ulang Serial Monitor.")
    a = np.array(xi)/10; f = ma(a)
    r = [switching(a,0), switching(f,0), switching(a,1), switching(f,1)]
    if r != esp.get(u): print(f"Catatan: ulangan {u}, Python {r} vs ESP32 {esp.get(u)}")
    hasil.append([v/2 for v in r]); sd0.append(np.std(a-dasar, ddof=1)); sd1.append(np.std((f-ma(dasar))[W:], ddof=1))
H = np.array(hasil)
with open(D/"e1_hasil.csv", "w", newline="") as fo:
    w = csv.writer(fo); w.writerow(["varian","rata2_switching_per_jam","simpangan_baku","min","maks"])
    for i, v in enumerate(VAR):
        baris = [v] + [round(float(z),2) for z in (H[:,i].mean(), H[:,i].std(ddof=1), H[:,i].min(), H[:,i].max())]
        w.writerow(baris); print(baris)
teori = (1.5**2 + 0.02*15**2)**.5
print(f"SD derau sebelum filter: {st.mean(sd0):.2f} % (teori {teori:.2f}); sesudah: {st.mean(sd1):.2f} % (teori {teori/W**.5:.2f})")
plt.figure(figsize=(6,3.4)); plt.bar(VAR, H.mean(0), yerr=H.std(0, ddof=1), capsize=4, color="#3b7a57")
for i, m in enumerate(H.mean(0)): plt.text(i, m+H[:,i].std(ddof=1)+1, f"{m:.1f}", ha="center")
plt.ylabel("Switching per jam"); plt.xticks(fontsize=8); plt.tight_layout(); plt.savefig(D/"e1_switching.png", dpi=300)
plt.figure(figsize=(6,3.4)); t = np.arange(N)/30; plt.plot(t, a, lw=.4, color="#bbb", label="Mentah"); plt.plot(t, f, lw=1.2, color="#c0392b", label="Moving average")
plt.axhline(LO, ls="--", c="k", lw=.7); plt.axhline(HI, ls="--", c="k", lw=.7); plt.xlabel("Waktu (menit)"); plt.ylabel("Kelembapan tanah (%)"); plt.legend(); plt.tight_layout(); plt.savefig(D/"e1_profil.png", dpi=300)
