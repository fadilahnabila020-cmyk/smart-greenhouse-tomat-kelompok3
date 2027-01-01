# Smart Greenhouse Otomatis Berbasis MQTT pada Tanaman Tomat

ESP32 (Wokwi) -> MQTT/TLS -> EMQX Cloud Serverless -> InfluxDB + Grafana

![Arsitektur tiga lapis](gambar/arsitektur.png)

Rangkaian di Wokwi:

![Rangkaian](gambar/rangkaian.png)

## Isi
| Folder | Fungsi |
|---|---|
| `wokwi-utama/` | Firmware node: moving average, on/off dua threshold, failsafe, store-and-forward, proteksi replay |
| `wokwi-e1/` | Eksperimen E1 (profil sintetis 2 jam, 5 ulangan, 4 varian) |
| `alat/` | Perintah jarak jauh, uji keamanan, E2, analisis |
| `dashboard/` | Halaman kontrol dan pengaturan Grafana |
| `data/` | Data mentah, hasil, dan bukti uji keamanan |
| `gambar/` | Diagram arsitektur, rangkaian, dan grafik laporan |

## Topik MQTT (`greenhouse/tomat/<node>/...`)
| Topik | Arah | QoS | Alasan |
|---|---|---|---|
| `telemetry` | node -> cloud | 0 | Rata-rata per menit, rutin |
| `cmd` | cloud -> node | 1 | Perintah tidak boleh hilang; format `counter\|JENIS\|NILAI` |
| `state` | node -> cloud | 0 | Balasan status aktual dan waktu relay bergerak |
| `event` | node -> cloud | 0 | Failsafe, replay ditolak |
| `status` | node -> cloud | LWT, 1, retained | Deteksi offline, format `counter\|online` atau `counter\|offline` |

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
7. E2: nyalakan dashboard (langkah 11), buka http://localhost:8000, klik **Uji jaringan normal**. Setelah selesai, geser saklar Gangguan di Wokwi, lalu klik **Uji jaringan terganggu**
8. Analisis E2: `python alat/analisis_e2.py`
9. Perkiraan daya dan air pompa (model matematis): `python alat/hitung_daya.py`, hasilnya di `data/daya_air.csv`
10. Grafik di laporan (Gambar 9, 10, dan 11): `python alat/grafik_laporan.py`, hasilnya di `gambar/`
11. Dashboard (Windows): `python alat/pasang_dashboard.py` sekali saja, lalu `python alat/mulai_dashboard.py`. Kontrol di http://localhost:8000, grafik di http://localhost:3000/d/greenhouse

## Hasil
| E1 | Switching per jam (rata-rata 5 ulangan) |
|---|---|
| Ambang tunggal | 124,8 |
| Ambang + filter | 14,2 |
| Hysteresis | 7,6 |
| Hysteresis + filter | 2,0 |

| E2 (30 percobaan per kondisi) | Median | Persentil 95 | Hilang |
|---|---|---|---|
| Normal, QoS 0 | 0,24 s | 0,30 s | 0 |
| Normal, QoS 1 | 0,24 s | 0,29 s | 0 |
| Gangguan, QoS 0 | 1,08 s | 11,47 s | 1 |
| Gangguan, QoS 1 | 2,87 s | 14,41 s | 0 |

Latensi E2 dihitung dari perintah dikirim dashboard sampai relay bergerak. Folder `data/e2_lama/` berisi data versi pertama, yang latensinya masih diukur sampai balasan diterima dan perintahnya dikirim dari skrip. Data itu tidak dipakai di laporan.

## Bukti uji keamanan
| Kontrol | Bukti |
|---|---|
| Kredensial dan TLS | `data/log_keamanan.txt` (Uji 1), `data/wireshark_tls.png` |
| ACL per topik | `data/log_keamanan.txt` (Uji 2a dan 2b) |
| Proteksi replay | `data/log_keamanan.txt` (Uji 3) |

## Keterbatasan
Semua pengujian memakai simulator Wokwi. Kelembapan tanah diganti potensiometer dengan derau sintetis. Arus dan debit pompa tidak diukur, hanya diperkirakan dengan model matematis di `alat/hitung_daya.py`.

## Dashboard
Peringatan aktif kalau kelembapan tanah di luar 30-80% selama 3 data menit berturut-turut. Data per menit disimpan 30 hari, ringkasan per jam 1 tahun (InfluxDB 1.8).

## Kelompok 3
Nabila Fadilah (2411512012), Faiz Anargya (2411513006), M Teguh Al Ihsan (2411513026)
