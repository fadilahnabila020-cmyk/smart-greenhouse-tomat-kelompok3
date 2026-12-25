"""Contoh: python perintah.py pantau | MODE MANUAL | POMPA ON | AMBANG 40,60 | RESET 1"""
import sys, time
from umum import *
c = klien(R.OPERATOR, "operator"); print("Koneksi:", sambung(c))
print("Langganan:", langganan(c, f"{DASAR}/node1/#", lambda m: print(time.strftime("%H:%M:%S"), m.topic.split("/")[-1], m.payload.decode())))
if len(sys.argv) == 3:
    c.publish(f"{DASAR}/node1/cmd", f"{ctr()}|{sys.argv[1].upper()}|{sys.argv[2].upper()}", 1); time.sleep(5)
else:
    print("Memantau. Ctrl+C untuk berhenti.")
    try:
        while True: time.sleep(1)
    except KeyboardInterrupt: pass
