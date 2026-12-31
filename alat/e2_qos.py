"""Eksperimen 2: QoS 0 dan QoS 1. Dijalankan dari dashboard (http://localhost:8000), bagian "Eksperimen 2".

Yang diukur: latensi dari perintah dikirim oleh dashboard sampai relay bergerak.
ESP32 mencatat waktu relay bergerak dengan jamnya sendiri (millis). Jam ESP32 dan jam laptop dicocokkan
dengan PING tiap detik: titik tengah pergi-pulang PING = waktu ESP32 menjawab (cara yang sama dengan NTP).

Kriteria blok sah (ditetapkan sebelum pengambilan data, sama untuk QoS 0 dan QoS 1):
telemetry node tidak boleh terlambat lebih dari BATAS_TELAT. Pada kondisi normal node juga tidak boleh offline.
Blok yang melanggar disimpan sebagai e2_batal_*.csv lalu diulang penuh. Blok yang sah tidak pernah diulang.
"""
import csv, json, os, pathlib, random, threading, time
import numpy as np
from umum import *
ULANG, TUNGGU, JEDA, MAKS_ULANG = 30, 60, (5, 10), 6
D = pathlib.Path(__file__).resolve().parent.parent/"data"
KOLOM = ["kondisi", "qos", "percobaan", "id", "relay_bergerak", "latensi_ms", "pulang_pergi_ms"]
class Batal(Exception): pass

def waktu_relay(ping, ms):
    """Ubah waktu ESP32 (ms) ke jam laptop memakai PING yang cepat di sekitarnya."""
    rtt = np.array([c-a for a, _, c in ping]); cepat = rtt <= 1.5*np.median(np.sort(rtt)[:max(1, len(rtt)//2)])
    x = np.array([b/1000 for _, b, _ in ping])[cepat]; y = np.array([(a+c)/2 for a, _, c in ping])[cepat]
    i = np.argsort(x); x, y = x[i], y[i]; m = ms/1000
    if m <= x[0]: return y[0]-(x[0]-m)
    if m >= x[-1]: return y[-1]+(m-x[-1])
    return float(np.interp(m, x, y))

def pindah_lama():
    """Data versi pertama (latensi pulang-pergi, dikirim dari skrip) dipindah ke data/e2_lama, tidak dihapus."""
    for f in D.glob("e2_*_qos?.csv"):
        if "pulang_pergi_ms" not in f.read_text().splitlines()[0]:
            (D/"e2_lama").mkdir(exist_ok=True); f.replace(D/"e2_lama"/f.name)

def lengkap(f): return f.exists() and len(f.read_text().splitlines()) == ULANG+1

class Uji:
    def __init__(self, kondisi, lapor):
        self.k, self.lapor, self.telat = kondisi, lapor, 15 if kondisi == "normal" else 45
        self.balas, self.kirim_ping, self.ping = {}, {}, []
        self.tele, self.tele_ts, self.sehat, self.masalah, self.jalan = None, None, 0, [], True
    def masuk(self, m):
        t = time.perf_counter(); jenis = m.topic.split("/")[-1]
        if jenis == "state":
            d = json.loads(m.payload); self.balas.setdefault(d["cmd"], (t, d))
        elif jenis == "event":
            d = json.loads(m.payload); a = self.kirim_ping.pop(d["cmd"], None)
            if d["event"] == "ping" and a: self.ping.append((a, d["ms"], t))
        elif jenis == "status" and m.payload.endswith(b"offline") and self.k == "normal" and not m.retain:
            self.masalah.append("node offline"); self.sehat = 0
        elif jenis == "telemetry":
            ts = json.loads(m.payload)["ts"]
            if self.tele is not None:
                telat = (t-self.tele)-(ts-self.tele_ts)
                if telat > self.telat: self.masalah.append(f"telemetry terlambat {telat:.0f} detik"); self.sehat = 0
                else: self.sehat += 1
            self.tele, self.tele_ts = t, ts
    def perintah(self, isi, qos):
        n = ctr(); t = time.perf_counter()
        self.c.publish(f"{DASAR}/node1/cmd", f"{n}|{isi}", qos); return n, t
    def ping_terus(self):
        while self.jalan:
            n = ctr(); self.kirim_ping[n] = time.perf_counter()
            self.c.publish(f"{DASAR}/node1/cmd", f"{n}|PING|1", 0); time.sleep(1)
    def cek(self):
        if self.tele is not None and time.perf_counter()-self.tele > 65+self.telat: self.masalah.append("telemetry berhenti"); self.sehat = 0
        if self.masalah: raise Batal(self.masalah[0])
    def tidur(self, d):
        akhir = time.perf_counter()+d
        while time.perf_counter() < akhir: self.cek(); time.sleep(.05)
    def tunggu_sehat(self):
        self.tele, self.sehat, mulai = None, 0, time.perf_counter()
        while self.sehat < 1 or not self.ping:
            lama = time.perf_counter()-mulai
            if self.tele is not None and time.perf_counter()-self.tele > 65+self.telat: self.tele = None
            if lama > 180 and not self.ping: self.lapor("ESP32 tidak menjawab PING. Pastikan sketch.ino di Wokwi sudah diganti versi baru dan simulasinya jalan.")
            elif lama > 240: self.lapor("Simulasi belum stabil. Pastikan jendela Wokwi tidak tertutup.")
            else: self.lapor(f"Menunggu simulasi stabil, sekitar 2 menit ({lama:.0f} detik)")
            time.sleep(1)
        self.masalah.clear()
    def blok(self, qos, b):
        n, t = self.perintah("MODE|MANUAL", 1); self.perintah("RESET|1", 1); self.perintah("POMPA|OFF", 1)
        while n not in self.balas:
            if time.perf_counter()-t > TUNGGU: raise Batal("node tidak menjawab")
            self.cek(); time.sleep(.05)
        self.tidur(5)
        for i in range(ULANG):
            n, t = self.perintah("POMPA|ON" if i % 2 == 0 else "POMPA|OFF", qos); b.append((qos, i+1, n, t))
            self.lapor(f"{self.k.capitalize()}, QoS {qos}: perintah {i+1} dari {ULANG}")
            self.tidur(random.uniform(*JEDA))
        self.lapor(f"{self.k.capitalize()}, QoS {qos}: menunggu sisa balasan, 1 menit"); self.tidur(TUNGGU)
    def tulis(self, nama, b):
        ping, balas = list(self.ping), dict(self.balas)      # salinan: PING terus bertambah dari thread lain
        (D/"e2_mentah").mkdir(exist_ok=True)                 # catatan waktu mentah disimpan dulu sebelum dihitung
        (D/"e2_mentah"/nama.replace(".csv", ".json")).write_text(json.dumps({"perintah": b, "balasan": [[n, *balas[n]] for _, _, n, _ in b if n in balas], "ping": ping}))
        sementara = D/(nama+".tmp")
        with open(sementara, "w", newline="") as f:
            w = csv.writer(f); w.writerow(KOLOM)
            for q, i, n, t in b:
                if n not in balas: w.writerow([self.k, q, i, n, "", "", ""]); continue      # hilang
                t4, d = balas[n]; lat = ""
                if d["gerak"] and ping: lat = round((min(max(waktu_relay(ping, d["ms"]), t), t4)-t)*1000, 1)
                w.writerow([self.k, q, i, n, d["gerak"], lat, round((t4-t)*1000, 1)])
        sementara.replace(D/nama)                            # file jadi hanya kalau semua baris tertulis
    def mulai(self):
        pindah_lama()
        self.c = klien(R.OPERATOR, "dashboard-e2"); h = sambung(self.c)
        if h != "Success": raise RuntimeError(f"Broker menolak: {h}")
        langganan(self.c, f"{DASAR}/node1/#", self.masuk); threading.Thread(target=self.ping_terus, daemon=True).start()
        try:
            for qos in (0, 1):
                nama = f"e2_{self.k}_qos{qos}.csv"
                if lengkap(D/nama): self.lapor(f"QoS {qos} sudah lengkap, dilewati"); continue
                for _ in range(MAKS_ULANG):
                    if self.sehat < 1 or self.masalah: self.tunggu_sehat()
                    b = []
                    try: self.blok(qos, b); self.tulis(nama, b); break
                    except Batal as e:
                        self.lapor(f"Blok QoS {qos} dibatalkan ({e}), diulang otomatis"); self.tulis(f"e2_batal_{self.k}_qos{qos}_{int(time.time())}.csv", b)
                else: raise RuntimeError("Simulasi terlalu sering macet")
            self.perintah("POMPA|OFF", 1); self.perintah("MODE|AUTO", 1); time.sleep(3)
        finally: self.jalan = False; self.c.disconnect(); self.c.loop_stop()

def jalankan(kondisi, lapor):
    if os.name == "nt":                                  # cegah laptop tidur selama uji
        import ctypes; ctypes.windll.kernel32.SetThreadExecutionState(0x80000003)
    try: Uji(kondisi, lapor).mulai(); lapor(f"SELESAI: kondisi {kondisi} tersimpan di folder data")
    except Exception as e: lapor(f"GAGAL: {e}")
if __name__ == "__main__": print(__doc__)
