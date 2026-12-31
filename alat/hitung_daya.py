"""Perkiraan daya listrik dan air pompa dari data E1 (model matematis, bukan hasil ukur)."""
import csv, pathlib
D = pathlib.Path(__file__).resolve().parent.parent / "data"
# Asumsi pompa mini 5 V, di dalam rentang lembar data DFRobot FIT0800 (130-220 mA, 80-100 L/jam)
TEGANGAN, ARUS, DEBIT = 5.0, 0.20, 90.0      # volt, ampere, liter per jam
N, W, LO, HI, DT, JAM = 3600, 10, 40, 60, 2, 2
VAR = ["Ambang tunggal", "Ambang + filter", "Hysteresis", "Hysteresis + filter"]
x = {}
baris = []
for b in (D / "e1_mentah.txt").read_text(encoding="utf-8", errors="ignore").splitlines():
    b = b.strip()
    if b[:2] in ("D,", "C,", "S,") or b == "SELESAI": baris.append(b)
    elif baris and b and b[0] in ",0123456789": baris[-1] += b   # baris yang terlipat saat disalin
for b in baris:
    p = b.split(",")
    if p[0] == "D": x.setdefault(int(p[1]), {})[int(p[2])] = [int(v) for v in p[3:]]
def filter_rata(a): return [sum(a[max(0, i-W+1):i+1]) / min(i+1, W) for i in range(len(a))]
def menit_nyala(a, hyst):
    """Lama pompa menyala, dalam menit per jam. a dalam satuan 0,1 persen."""
    on, n = False, 0
    for v in a:
        on = (v < LO*10) or (on and hyst and v <= HI*10)
        n += on
    return n * DT / 60 / JAM
total = [0.0] * 4
for u in sorted(x):
    a = [v for i in sorted(x[u]) for v in x[u][i]]
    assert len(a) == N, f"Ulangan {u} tidak lengkap"
    f = filter_rata(a)
    for i, (d, h) in enumerate([(a, 0), (f, 0), (a, 1), (f, 1)]): total[i] += menit_nyala(d, h) / len(x)
with open(D / "daya_air.csv", "w", newline="") as fo:
    w = csv.writer(fo); w.writerow(["varian", "nyala_menit_per_jam", "energi_Wh_per_jam", "air_liter_per_jam"])
    for v, t in zip(VAR, total):
        r = [v, round(t, 2), round(TEGANGAN*ARUS*t/60, 3), round(DEBIT*t/60, 2)]
        w.writerow(r); print(r)
