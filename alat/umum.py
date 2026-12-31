import pathlib, threading, time, uuid
import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion
import rahasia as R
DASAR = "greenhouse/tomat"
_akhir, _kunci = 0, threading.Lock()
def ctr():
    """Counter perintah: waktu ms, selalu naik."""
    global _akhir
    with _kunci: _akhir = max(_akhir + 1, int(time.time() * 1000)); return _akhir
def klien(akun, nama):
    c = mqtt.Client(CallbackAPIVersion.VERSION2, client_id=f"{nama}-{uuid.uuid4().hex[:6]}", protocol=mqtt.MQTTv5)
    c.username_pw_set(*akun)
    c.tls_set(ca_certs=str(pathlib.Path(__file__).parent / R.CA))
    return c
def sambung(c, batas=15):
    """Kembalikan alasan dari broker, misalnya 'Success' atau 'Not authorized'."""
    h = {}
    c.on_connect = lambda c, u, f, rc, p: h.setdefault("rc", rc)
    c.connect(R.HOST, R.PORT, 30); c.loop_start()
    t = time.time()
    while "rc" not in h and time.time() - t < batas: time.sleep(.05)
    return str(h.get("rc", "tidak ada jawaban"))
def langganan(c, topik, fungsi):
    siap = []
    c.on_subscribe = lambda c, u, m, rc, p: siap.append(str(rc[0]))
    c.on_message = lambda c, u, m: fungsi(m)
    c.subscribe(topik, 1)
    while not siap: time.sleep(.05)
    return siap[0]
