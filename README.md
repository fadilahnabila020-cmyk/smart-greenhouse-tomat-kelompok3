# Smart Greenhouse Otomatis Berbasis MQTT pada Tanaman Tomat
Kelompok 3: Nabila Fadilah (2411512012), Faiz Anargya (2411513006)

> [!IMPORTANT]
> *Video Presentasi & Demo Kelompok 3:* [Tonton di YouTube](https://youtu.be/vjtQWfjxkDc)

## Menjalankan
1. `pip install -r requirements.txt`
2. Salin `alat/rahasia_contoh.py` ke `alat/rahasia.py`, isi, dan taruh CA EMQX di `alat/emqxsl-ca.crt`
3. Wokwi: pakai isi `wokwi-utama/`, buat `secrets.h` dari `secrets.h.contoh`
4. Dashboard: `python alat/pasang_dashboard.py` (sekali), lalu `python alat/mulai_dashboard.py`, buka http://localhost:8000
5. Keamanan: `python alat/uji_keamanan.py`
6. E1: jalankan `wokwi-e1/`, simpan Serial ke `data/e1_mentah.txt`, lalu `python alat/analisis_e1.py`
7. E2: klik **Uji jaringan normal** di dashboard, geser saklar Gangguan, klik **Uji jaringan terganggu**, lalu `python alat/analisis_e2.py`
8. Daya dan grafik: `python alat/hitung_daya.py` dan `python alat/grafik_laporan.py`

## ACL EMQX (`greenhouse/tomat/`)
- node1: publish `node1/telemetry`, `state`, `event`, `status`; subscribe `node1/cmd`
- node2: publish `node2/telemetry`
- operator: subscribe `#`, publish `+/cmd`
- Semua user: topik `#` (semua topik lainnya) ditolak
