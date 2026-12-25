"""E2: python e2_qos.py normal   lalu geser saklar Gangguan dan   python e2_qos.py gangguan

Kriteria blok sah (ditetapkan sebelum pengambilan data, sama untuk QoS 0 dan QoS 1):
telemetry node, yang terpisah dari balasan perintah, tidak boleh terlambat lebih dari BATAS_TELAT.
Pada kondisi normal node juga tidak boleh offline. Blok yang melanggar disimpan sebagai
e2_batal_*.csv lalu blok itu diulang penuh. Blok yang sah tidak pernah diulang.
"""
import csv, json, os, pathlib, random, sys, time
from umum import *
if len(sys.argv) < 2 or sys.argv[1] not in ("normal", "gangguan"): sys.exit(__doc__)
kondisi, ULANG, BATAS, JEDA, MAKS_ULANG = sys.argv[1], 30, 60, (5, 10), 6
BATAS_TELAT = 15 if kondisi == "normal" else 45      # detik
D = pathlib.Path(__file__).resolve().parent.parent/"data"
if os.name == "nt":                                  # cegah laptop tidur selama uji
    import ctypes; ctypes.windll.kernel32.SetThreadExecutionState(0x80000003)
lama = D/f"e2_{kondisi}.csv"
if lama.exists(): lama.rename(D/f"e2_batal_{kondisi}_awal_{int(time.time())}.csv")

tiba, tele, masalah = {}, {"t": None, "ts": None, "sehat": 0}, []
def masuk(m):
    t, topik = time.perf_counter(), m.topic.split("/")[-1]
    if topik == "state": tiba.setdefault(json.loads(m.payload)["cmd"], t)
    elif topik == "status" and m.payload == b"offline" and kondisi == "normal":
        masalah.append("node offline"); tele["sehat"] = 0
    elif topik == "telemetry":
        ts = json.loads(m.payload)["ts"]
        if tele["t"] is not None:
            telat = (t-tele["t"]) - (ts-tele["ts"])
            if telat > BATAS_TELAT: masalah.append(f"telemetry terlambat {telat:.0f} detik"); tele["sehat"] = 0
            else: tele["sehat"] += 1
        tele["t"], tele["ts"] = t, ts
def cek():
    if tele["t"] is not None and time.perf_counter()-tele["t"] > 65+BATAS_TELAT:
        masalah.append("telemetry berhenti"); tele["sehat"] = 0
    return not masalah
c = klien(R.OPERATOR, "operator"); print("Koneksi:", sambung(c)); langganan(c, f"{DASAR}/node1/#", masuk)
def kirim(isi, qos): n = ctr(); t = time.perf_counter(); c.publish(f"{DASAR}/node1/cmd", f"{n}|{isi}", qos); return n, t
def tidur(d):
    akhir = time.perf_counter()+d
    while time.perf_counter() < akhir:
        if not cek(): return False
        time.sleep(.1)
    return True
def tunggu_sehat():
    print("Menunggu simulasi stabil (sekitar 2 menit)...", flush=True)
    tele.update(t=None, sehat=0); mulai = ingat = time.perf_counter()
    while tele["sehat"] < 1:
        if tele["t"] is not None and time.perf_counter()-tele["t"] > 65+BATAS_TELAT: tele["t"] = None
        if time.perf_counter()-ingat > 180:
            print("  Belum stabil. Cek Wokwi: harus tulisan 'online' dan jendelanya tidak tertutup.", flush=True); ingat = time.perf_counter()
        time.sleep(.1)
    masalah.clear()
def tulis(nama, b):
    with open(D/nama, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["kondisi", "qos", "percobaan", "id", "latensi_ms"])
        for q, i, n, t in b: w.writerow([kondisi, q, i, n, round((tiba[n]-t)*1000, 1) if n in tiba else ""])
def blok(qos):
    b = []
    n, t = kirim("MODE|MANUAL", 1); kirim("RESET|1", 1); kirim("POMPA|OFF", 1)
    while n not in tiba:
        if time.perf_counter()-t > BATAS: masalah.append("node tidak menjawab")
        if not cek(): return b
        time.sleep(.05)
    if not tidur(3): return b
    for i in range(ULANG):
        n, t = kirim("POMPA|ON" if i % 2 == 0 else "POMPA|OFF", qos); b.append((qos, i+1, n, t))
        print(f"\r{kondisi} QoS {qos}: {i+1}/{ULANG}", end="", flush=True)
        if not tidur(random.uniform(*JEDA)): return b
    print(" menunggu sisa balasan...", flush=True); tidur(BATAS)
    return b
for qos in (0, 1):
    nama = f"e2_{kondisi}_qos{qos}.csv"
    if (D/nama).exists(): print(f"QoS {qos} sudah selesai sebelumnya, dilewati."); continue
    for coba in range(MAKS_ULANG):
        if tele["sehat"] < 1 or masalah: tunggu_sehat()
        b = blok(qos)
        if not masalah: tulis(nama, b); print("Tersimpan:", nama, flush=True); break
        print(f"\nBlok QoS {qos} dibatalkan: {masalah[0]}. Diulang otomatis.", flush=True)
        tulis(f"e2_batal_{kondisi}_qos{qos}_{int(time.time())}.csv", b)
    else: sys.exit("Simulasi terlalu sering macet. Kirim screenshot ini dan layar Wokwi.")
kirim("POMPA|OFF", 1); kirim("MODE|AUTO", 1); time.sleep(3); c.disconnect(); c.loop_stop()
print(f"SELESAI kondisi {kondisi}")
