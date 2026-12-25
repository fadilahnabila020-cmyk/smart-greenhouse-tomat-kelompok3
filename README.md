# Smart Greenhouse Otomatis Berbasis MQTT pada Tanaman Tomat

ESP32 (Wokwi) -> MQTT/TLS -> EMQX Cloud Serverless -> InfluxDB + Grafana

## Isi
| Folder | Fungsi |
|---|---|
| `wokwi-utama/` | Firmware node: moving average, on/off dua threshold, failsafe, store-and-forward, proteksi replay |
| `wokwi-e1/` | Eksperimen E1 (profil sintetis 2 jam, 5 ulangan, 4 varian) |
| `alat/` | Perintah jarak jauh, uji keamanan, E2, analisis |
| `dashboard/` | Halaman kontrol dan pengaturan Grafana |
| `data/` | Data mentah dan hasil |

## Topik MQTT (`greenhouse/tomat/<node>/...`)
| Topik | Arah | QoS | Alasan |
|---|---|---|---|
| `telemetry` | node -> cloud | 0 | Rata-rata per menit, rutin |
| `cmd` | cloud -> node | 1 | Perintah tidak boleh hilang; format `counter\|JENIS\|NILAI` |
| `state` | node -> cloud | 0 | Balasan status aktual |
| `event` | node -> cloud | 0 | Failsafe, replay ditolak |
| `status` | node -> cloud | LWT, 1, retained | Deteksi offline |

## ACL di EMQX
| Username | Topik | Aksi | Izin |
|---|---|---|---|
| node1 | `greenhouse/tomat/node1/telemetry` | Publish | Allow |
| node1 | `greenhouse/tomat/node1/state` | Publish | Allow |
| node1 | `greenhouse/tomat/node1/event` | Publish | Allow |
| node1 | `greenhouse/tomat/node1/status` | Publish | Allow |
| node1 | `greenhouse/tomat/node1/cmd` | Subscribe | Allow |
| node2 | `greenhouse/tomat/node2/telemetry` | Publish | Allow |
| operator | `greenhouse/tomat/#` | Subscribe | Allow |
| operator | `greenhouse/tomat/+/cmd` | Publish | Allow |
| All Users | `#` | Publish & Subscribe | Deny |

## Menjalankan
1. `pip install -r requirements.txt`
2. Salin `alat/rahasia_contoh.py` menjadi `alat/rahasia.py`, isi, dan taruh file CA EMQX di `alat/emqxsl-ca.crt`.
3. Buat project ESP32 di Wokwi dari isi `wokwi-utama/`; `secrets.h` dibuat dari `secrets.h.contoh`.
4. `python alat/perintah.py pantau`
5. `python alat/uji_keamanan.py`
6. E1: jalankan `wokwi-e1/`, salin Serial ke `data/e1_mentah.txt`, lalu `python alat/analisis_e1.py`
7. E2: `python alat/e2_qos.py normal`, geser saklar Gangguan, `python alat/e2_qos.py gangguan`
8. Analisis E2: `python alat/analisis_e2.py`
9. Dashboard (Windows): `python alat/pasang_dashboard.py` sekali saja, lalu `python alat/mulai_dashboard.py`. Kontrol di http://localhost:8000, grafik di http://localhost:3000/d/greenhouse

## Dashboard
Peringatan aktif kalau kelembapan tanah di luar 30-80% selama 3 data menit berturut-turut. Data per menit disimpan 30 hari, ringkasan per jam 1 tahun (InfluxDB 1.8).

## Kelompok 3
Nabila Fadilah (2411512012), Faiz Anargya (2411513006), M Teguh Al Ihsan (2411513026)
