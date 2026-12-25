// Eksperimen E1: profil sintetis kelembapan tanah 2 jam (dipercepat), tanpa Wi-Fi.
// Profil yang sama diputar ke 4 varian. Salin semua baris Serial ke data/e1_mentah.txt
#include <Arduino.h>
const int N = 3600;            // 2 jam x 1 sampel per 2 detik
const int N_FILTER = 10;       // sama dengan firmware utama
const int BAWAH = 400, ATAS = 600;   // 40 % dan 60 %, satuan 0,1 %
const uint32_t SEED[5] = {11, 22, 33, 44, 55};   // 5 ulangan

uint32_t s;
float acak01() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return ((s >> 8) + 1) / 16777217.0f; }
float gauss() { float a = acak01(), b = acak01(); return sqrtf(-2 * logf(a)) * cosf(6.2831853f * b); }

// Dua siklus 1 jam: 50 menit mengering 65->36 %, 10 menit disiram 36->65 %
float profil(int i) {
  int k = i % 1800;
  return k < 1500 ? 65 - 29.0f * k / 1500 : 36 + 29.0f * (k - 1500) / 300;
}
float sampel(int i) {
  float x = profil(i) + 1.5f * gauss();                       // derau Gaussian SD 1,5
  if (acak01() < 0.02f) x += acak01() < 0.5f ? 15 : -15;      // lonjakan 2 %
  return x < 0 ? 0 : (x > 100 ? 100 : x);
}
void setup() {
  Serial.begin(115200); delay(500);
  for (int u = 0; u < 5; u++) {
    s = SEED[u] * 2654435761u;
    int w[N_FILTER]; int n = 0, p = 0;
    bool on[4] = {0, 0, 0, 0}; int sw[4] = {0, 0, 0, 0};
    uint32_t cek = 0;
    for (int i = 0; i < N; i++) {
      int xi = (int)(sampel(i) * 10 + 0.5f);
      cek = cek * 31 + xi;
      if (i % 40 == 0) Serial.printf("%sD,%d,%d", i ? "\n" : "", u + 1, i);
      Serial.printf(",%d", xi);
      w[p] = xi; p = (p + 1) % N_FILTER; if (n < N_FILTER) n++;
      int f = 0; for (int j = 0; j < n; j++) f += w[j];   // jumlah jendela; rata-rata = f/n
      bool b[4] = { xi < BAWAH, f < BAWAH * n,
                    xi < BAWAH ? true : (xi > ATAS ? false : on[2]),
                    f < BAWAH * n ? true : (f > ATAS * n ? false : on[3]) };
      for (int v = 0; v < 4; v++) { if (b[v] != on[v]) sw[v]++; on[v] = b[v]; }
    }
    Serial.printf("\nC,%d,%lu\nS,%d,%d,%d,%d,%d\n", u + 1, (unsigned long)cek, u + 1, sw[0], sw[1], sw[2], sw[3]);
  }
  Serial.println("SELESAI");
}
void loop() { delay(1000); }
