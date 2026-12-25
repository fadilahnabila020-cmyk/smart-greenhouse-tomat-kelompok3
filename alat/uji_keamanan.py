"""Tiga uji Tabel 1. Simulasi Wokwi harus menyala. Hasil: data/log_keamanan.txt"""
import json, pathlib, time
from umum import *
LOG = open(pathlib.Path(__file__).resolve().parent.parent/"data"/"log_keamanan.txt", "a", encoding="utf-8")
def log(s):
    s = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {s}"; print(s); LOG.write(s+"\n"); LOG.flush()
def lulus(nama, ok, bukti): log(f"[{'LULUS' if ok else 'GAGAL'}] {nama} | {bukti}")
def coba_publish(akun, nama, topik):
    c = klien(akun, nama); masuk = sambung(c); h = []
    c.on_publish = lambda c, u, mid, rc, p: h.append(str(rc))
    c.publish(topik, "0|POMPA|ON", 1); t = time.time()
    while not h and time.time()-t < 10: time.sleep(.05)
    c.disconnect(); c.loop_stop(); return masuk, (h or ["tidak ada jawaban"])[0]

c = klien((R.NODE1[0], "password-salah"), "penyusup"); rc = sambung(c); c.loop_stop()
lulus("Uji 1 kredensial tidak sah ditolak", rc in ("Not authorized", "Bad user name or password"), f"jawaban broker: {rc}")
for nama, akun, topik in [("Uji 2a node1 publish ke topik node2", R.NODE1, "node2/telemetry"), ("Uji 2b node2 mengirim perintah ke node1", R.NODE2, "node1/cmd")]:
    m, rc = coba_publish(akun, "uji-acl", f"{DASAR}/{topik}")
    lulus(nama+" ditolak", m == "Success" and rc == "Not authorized", f"login: {m}, publish: {rc}")

masuk = []
c = klien(R.OPERATOR, "operator"); sambung(c)
langganan(c, f"{DASAR}/node1/#", lambda m: masuk.append((m.topic.split("/")[-1], m.payload.decode())) if not m.retain else None)
def tunggu(jenis, id, batas=20):
    t = time.time()
    while time.time()-t < batas:
        for j, p in masuk:
            if j == jenis and json.loads(p).get("cmd") == id: return p
        time.sleep(.05)
n = ctr(); pesan = f"{n}|MODE|AUTO"
c.publish(f"{DASAR}/node1/cmd", pesan, 1); asli = tunggu("state", n)
log(f"Pesan asli direkam: {pesan} | balasan: {asli}")
c.publish(f"{DASAR}/node1/cmd", pesan, 1); ulang = tunggu("event", n)
lulus("Uji 3 replay ditolak", bool(asli and ulang and "replay_ditolak" in ulang), f"balasan node: {ulang}")
c.disconnect(); c.loop_stop()
