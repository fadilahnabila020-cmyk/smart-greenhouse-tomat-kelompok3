"""Unduh InfluxDB dan Grafana versi ekstrak (tanpa instalasi) ke folder iot-server di akar drive."""
import hashlib, os, pathlib, sys, urllib.request, zipfile
TUJUAN = pathlib.Path(pathlib.Path(__file__).resolve().anchor)/"iot-server"
PAKET = [
    ("InfluxDB 1.8.10", "https://dl.influxdata.com/influxdb/releases/influxdb-1.8.10_windows_amd64.zip",
     "cb39cc9505c78c17a96b4250d116772798486b3c86213c757ce09af0ae4f4029", "influxd.exe"),
    ("Grafana 11.6.0", "https://dl.grafana.com/oss/release/grafana-11.6.0.windows-amd64.zip",
     "ee3618432f978a8d4e34a9f4e4750ba0a21abd574eac174beb392d2a5fd9ef58", "grafana.exe"),
]
def cari(nama): return next(iter(TUJUAN.rglob(nama)), None) if TUJUAN.exists() else None
def unduh(url, ke):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    sementara = ke.with_suffix(".part")
    with urllib.request.urlopen(req, timeout=60) as r, open(sementara, "wb") as f:
        total, n = int(r.headers.get("Content-Length") or 0), 0
        while blok := r.read(1 << 20):
            f.write(blok); n += len(blok)
            print(f"\r  {n >> 20} MB" + (f" dari {total >> 20} MB" if total else ""), end="", flush=True)
    print()
    if total and n != total: raise OSError("unduhan terputus")
    sementara.replace(ke)
def main():
    TUJUAN.mkdir(exist_ok=True)
    for nama, url, sha, exe in PAKET:
        if cari(exe): print(nama, "sudah ada."); continue
        z = TUJUAN/url.split("/")[-1]
        try:
            if not z.exists(): print("Mengunduh", nama); unduh(url, z)
            if sha:
                with open(z, "rb") as f:
                    if hashlib.file_digest(f, "sha256").hexdigest() != sha: z.unlink(); raise OSError("isi file tidak cocok, hapus dan ulangi")
            print("Mengekstrak", nama, "(bisa beberapa menit)..."); zipfile.ZipFile(z).extractall(TUJUAN); z.unlink()
        except Exception as e:
            sys.exit(f"\nGAGAL {nama}: {e}\nJalankan lagi perintah yang sama. Kalau tetap gagal, kirim screenshot ini.")
    print("SELESAI. Semua terpasang di", TUJUAN)
if __name__ == "__main__": main()
