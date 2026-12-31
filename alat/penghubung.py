"""Penghubung: MQTT -> InfluxDB, peringatan dengan debounce, deteksi offline, dan halaman kontrol (localhost:8000)."""
import http.server, json, pathlib, threading, time, urllib.parse, urllib.request
import e2_qos
from umum import *
INFLUX, DB = "http://127.0.0.1:8086", "greenhouse"
BATAS_BAWAH, BATAS_ATAS, DEBOUNCE = 30, 80, 3      # peringatan: 3 data menit berturut-turut
NODE = "node1"
S = {"node": "tidak diketahui", "tanah": None, "suhu": None, "rh": None, "pompa": None, "mode": "?", "bawah": None, "atas": None,
     "terkunci": 0, "peringatan": "", "data_terakhir": None, "log": [], "e2": "", "e2_jalan": False}
terakhir, luar, normal, kunci = {}, 0, 0, threading.RLock()
def influx(jalur, isi, **q):
    r = urllib.request.Request(f"{INFLUX}/{jalur}?{urllib.parse.urlencode(q)}", data=isi.encode())
    with urllib.request.urlopen(r, timeout=5) as f: return f.read().decode()
def siapkan_db():
    for q in (f"CREATE DATABASE {DB}",
              f"CREATE RETENTION POLICY per_menit ON {DB} DURATION 30d REPLICATION 1 DEFAULT",      # data menit: 30 hari
              f"CREATE RETENTION POLICY per_jam ON {DB} DURATION 365d REPLICATION 1",               # ringkasan jam: 1 tahun
              f"CREATE CONTINUOUS QUERY ringkas_jam ON {DB} RESAMPLE EVERY 30m FOR 4h BEGIN SELECT mean(tanah) AS tanah, min(tanah) AS tanah_min, max(tanah) AS tanah_max, mean(suhu) AS suhu, mean(rh) AS rh INTO {DB}.per_jam.telemetry FROM {DB}.per_menit.telemetry GROUP BY time(1h), node END"):
        influx("query", urllib.parse.urlencode({"q": q}))
def simpan(nama, node, isi, ts=None):
    f = ",".join(f'{k}="{v}"' if isinstance(v, str) else f"{k}={float(v)}" for k, v in isi.items())
    try: influx("write", f"{nama},node={node} {f} {int(ts or time.time())}", db=DB, precision="s")
    except Exception as e: catat(f"Gagal menyimpan ke InfluxDB: {e}")
def catat(t):
    with kunci: S["log"] = ([time.strftime("%H:%M:%S ")+t]+S["log"])[:12]
    print(time.strftime("%H:%M:%S"), t, flush=True)
def cek_peringatan(tanah, node, ts):
    """Debounce: aktif setelah 3 data berturut-turut di luar batas, padam setelah 3 data normal."""
    global luar, normal
    if BATAS_BAWAH <= tanah <= BATAS_ATAS: luar, normal = 0, normal+1
    else: luar, normal = luar+1, 0
    if luar == DEBOUNCE and not S["peringatan"]:
        S["peringatan"] = f"Kelembapan tanah {tanah:.1f}%, di luar batas aman {BATAS_BAWAH}-{BATAS_ATAS}%"
        catat("PERINGATAN: "+S["peringatan"]); simpan("peringatan", node, {"aktif": 1, "pesan": S["peringatan"]}, ts)
    elif normal == DEBOUNCE and S["peringatan"]:
        S["peringatan"] = ""; catat("Peringatan selesai, kelembapan kembali normal"); simpan("peringatan", node, {"aktif": 0, "pesan": "normal"}, ts)
def masuk(m):
    _, _, node, jenis = m.topic.split("/")
    if jenis == "cmd": return
    if jenis == "status":
        n, _, s = m.payload.decode().rpartition("|")          # "ctr|online" atau "ctr|offline"
        if n and int(n) <= terakhir.get((node, jenis), 0): return
        if n: terakhir[node, jenis] = int(n)
        simpan("status", node, {"online": int(s == "online")})
        if node == NODE: S["node"] = s
        return catat(f"{node} {s}")
    d = json.loads(m.payload)
    if d.get("event") == "ping": return                       # pencocokan jam E2, tidak disimpan
    if d["ctr"] <= terakhir.get((node, jenis), 0): return catat(f"Pesan {jenis} ganda/lama ditolak (ctr {d['ctr']})")
    terakhir[node, jenis] = d["ctr"]
    with kunci:
        if jenis == "telemetry":
            isi = {k: d[k] for k in ("tanah", "suhu", "rh", "pompa") if d[k] != -99.0}
            simpan("telemetry", node, isi, d["ts"])
            if node == NODE: S.update(isi, data_terakhir=time.strftime("%H:%M:%S", time.localtime(d["ts"]))); cek_peringatan(d["tanah"], node, d["ts"])
        elif jenis == "state":
            S.update({k: d[k] for k in ("pompa", "mode", "bawah", "atas", "terkunci")}); simpan("pompa", node, {"nyala": d["pompa"], "bawah": d["bawah"], "atas": d["atas"]})
            catat(f"Pompa {'NYALA' if d['pompa'] else 'MATI'}, mode {d['mode']}, ambang {d['bawah']:g}-{d['atas']:g}%"+(", TERKUNCI" if d["terkunci"] else ""))
        elif jenis == "event": simpan("event", node, {"pesan": d["event"]}); catat(f"Kejadian dari {node}: {d['event']}")
def aman(m):
    try: masuk(m)
    except Exception as e: catat(f"Pesan tidak terbaca di {m.topic}: {e}")
def lapor_e2(t):
    baru = t.split("(")[0] != S["e2"].split("(")[0]; S["e2"] = t
    if baru: print(time.strftime("%H:%M:%S"), "E2:", t, flush=True)
def jalan_e2(kondisi):
    try: e2_qos.jalankan(kondisi, lapor_e2)
    finally: S["e2_jalan"] = False
HALAMAN = (pathlib.Path(__file__).resolve().parent.parent/"dashboard"/"kontrol.html")
SAH = {("MODE", "AUTO"), ("MODE", "MANUAL"), ("POMPA", "ON"), ("POMPA", "OFF"), ("RESET", "1")}
def main():
    siapkan_db(); c = klien(R.OPERATOR, "dashboard"); siap = threading.Event()
    def nyambung(c, u, f, rc, p):
        if rc == 0: c.subscribe(f"{DASAR}/#", 1); catat("Tersambung ke broker"); siap.set()
        else: catat(f"Broker menolak: {rc}")
    c.on_connect = nyambung; c.on_message = lambda c, u, m: aman(m)
    c.on_disconnect = lambda c, u, f, rc, p: catat("Sambungan dashboard ke broker terputus, mencoba lagi")
    c.connect(R.HOST, R.PORT, 30); c.loop_start()
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def kirim(self, kode, isi, tipe="application/json"):
            b = isi.encode(); self.send_response(kode); self.send_header("Content-Type", tipe+"; charset=utf-8"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        def do_GET(self):
            if self.path == "/": self.kirim(200, HALAMAN.read_text(encoding="utf-8"), "text/html")
            elif self.path == "/data":
                with kunci: self.kirim(200, json.dumps(S))
            else: self.kirim(404, "{}")
        def do_POST(self):
            if self.headers.get("X-Kontrol") != "1": return self.kirim(403, "{}")   # tolak kiriman dari situs lain
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)))); j, n = d.get("jenis"), d.get("nilai")
            with kunci:
                if S["e2_jalan"]: return self.kirim(409, '{"pesan":"Eksperimen 2 sedang berjalan, tunggu sampai selesai"}')
                if self.path == "/e2" and n in ("normal", "gangguan"):
                    S["e2_jalan"] = True; threading.Thread(target=jalan_e2, args=(n,), daemon=True).start()
                    return self.kirim(200, '{"pesan":"Eksperimen 2 dimulai"}')
            if j == "AMBANG":
                try: lo, hi = map(float, n.split(",")); ok = 0 <= lo < hi <= 100
                except ValueError: ok = False
            else: ok = (j, n) in SAH
            if not ok: return self.kirim(400, '{"pesan":"Nilai tidak valid"}')
            c.publish(f"{DASAR}/{NODE}/cmd", f"{ctr()}|{j}|{n}", 1); catat(f"Perintah dikirim: {j} {n}"); self.kirim(200, '{"pesan":"Terkirim"}')
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 8000), H)
    try: s.serve_forever()
    finally: c.disconnect(); c.loop_stop()
if __name__ == "__main__": main()
