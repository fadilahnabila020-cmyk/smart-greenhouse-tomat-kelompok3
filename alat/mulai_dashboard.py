"""Menyalakan InfluxDB, Grafana, dan penghubung MQTT. Tutup dengan Ctrl+C."""
import os, pathlib, subprocess, sys, time, urllib.request
from pasang_dashboard import TUJUAN, cari
PROYEK = pathlib.Path(__file__).resolve().parent.parent
def siap(url, batas):
    t = time.time()
    while time.time()-t < batas:
        try: urllib.request.urlopen(url, timeout=2); return True
        except Exception: time.sleep(1)
    return False
def main():
    influx, grafana = cari("influxd.exe"), cari("grafana.exe")
    if not (influx and grafana): sys.exit("Belum terpasang. Jalankan dulu: python alat\\pasang_dashboard.py")
    log = TUJUAN/"log"; log.mkdir(exist_ok=True); (TUJUAN/"data-grafana").mkdir(exist_ok=True); p = []
    db = (TUJUAN/"data-influx").as_posix(); conf = TUJUAN/"influx.conf"
    conf.write_text(f'reporting-disabled = true\nbind-address = "127.0.0.1:8088"\n[meta]\n  dir = "{db}/meta"\n[data]\n  dir = "{db}/data"\n  wal-dir = "{db}/wal"\n[http]\n  bind-address = "127.0.0.1:8086"\n  log-enabled = false\n[continuous_queries]\n  log-enabled = false\n', encoding="utf-8")
    env = dict(os.environ, GF_SERVER_HTTP_ADDR="127.0.0.1", GF_AUTH_ANONYMOUS_ENABLED="true", GF_AUTH_ANONYMOUS_ORG_ROLE="Viewer",
               GF_ANALYTICS_REPORTING_ENABLED="false", GF_ANALYTICS_CHECK_FOR_UPDATES="false", GF_PLUGINS_PREINSTALL_DISABLED="true",
               GF_PATHS_PROVISIONING=str(PROYEK/"dashboard"/"provisioning"), GF_PATHS_DATA=str(TUJUAN/"data-grafana"), FOLDER_DASHBOARD=str(PROYEK/"dashboard"))
    try:
        print("Menyalakan InfluxDB..."); p.append(subprocess.Popen([str(influx), "-config", str(conf)], stdout=open(log/"influx.log", "w"), stderr=subprocess.STDOUT))
        if not siap("http://127.0.0.1:8086/ping", 60): sys.exit(f"InfluxDB gagal menyala. Lihat {log/'influx.log'}")
        print("Menyalakan Grafana (pertama kali bisa 1-3 menit)...")
        home = grafana.parent.parent
        p.append(subprocess.Popen([str(grafana), "server", "--homepath", str(home)], cwd=home, env=env, stdout=open(log/"grafana.log", "w"), stderr=subprocess.STDOUT))
        print("Grafana siap." if siap("http://127.0.0.1:3000/api/health", 240) else f"Grafana belum merespons. Lihat {log/'grafana.log'}")
        print("\n  Grafik : http://localhost:3000/d/greenhouse\n  Kontrol: http://localhost:8000\n  Jendela ini jangan ditutup. Ctrl+C untuk mematikan semuanya.\n", flush=True)
        import penghubung; penghubung.main()
    except KeyboardInterrupt: print("Mematikan...")
    finally:
        for x in reversed(p): x.terminate()
if __name__ == "__main__": main()
