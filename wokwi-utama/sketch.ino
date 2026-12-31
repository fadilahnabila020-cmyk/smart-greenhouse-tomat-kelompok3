// Smart Greenhouse Otomatis Berbasis MQTT pada Tanaman Tomat - node ESP32
#include <Arduino.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <PubSubClient.h>
#include <DHT.h>
#include <time.h>
#include "secrets.h"

// ---------- Pin ----------
#define PIN_TANAH    34   // ADC : potensiometer = sensor kelembapan tanah
#define PIN_DHT      15   // GPIO digital : DHT22
#define PIN_RELAY    26   // relay pompa
#define PIN_INTERNET 27   // saklar 1: digeser ke kanan = internet diputus
#define PIN_GANGGUAN 14   // saklar 2: digeser ke kanan = jaringan terganggu (E2)

// ---------- Parameter ----------
const unsigned long SAMPEL_MS    = 2000;     // baca sensor tiap 2 detik
const unsigned long TELEMETRI_MS = 60000;    // kirim rata-rata tiap 1 menit
const unsigned long FAILSAFE_MS  = 180000;   // pompa maksimum menyala 3 menit
const int   N_FILTER   = 10;                 // jendela moving average
const float DERAU_SD   = 1.5;                // derau Gaussian (%)
const float LONJAKAN   = 15.0;               // besar lonjakan acak (%)
const int   LONJAKAN_PERSEN = 2;             // peluang lonjakan (%)
const int   ADC_KERING = 0, ADC_BASAH = 4095;// titik kalibrasi
const int   N_BUFFER   = 180;                // simpanan offline = 3 jam

#define DASAR "greenhouse/tomat/" NODE_ID
const char* T_TELEMETRI = DASAR "/telemetry";
const char* T_STATUS    = DASAR "/status";
const char* T_STATE     = DASAR "/state";
const char* T_EVENT     = DASAR "/event";
const char* T_CMD       = DASAR "/cmd";

struct Rekaman { uint32_t ctr; uint32_t ts; float tanah, suhu, rh; bool pompa; };

WiFiClientSecure net;
PubSubClient mqtt(net);
DHT dht(PIN_DHT, DHT22);

// ---------- Keadaan ----------
float ambangBawah = 40, ambangAtas = 60;
bool modeAuto = true, pompa = false, terkunci = false;
unsigned long pompaSejak = 0;
unsigned long relayMs = 0;         // waktu relay terakhir bergerak (untuk latensi E2)
bool gerak = false;                // relay bergerak karena perintah ini?
float jendela[N_FILTER]; int nJendela = 0, iJendela = 0;
float tanahFilter = 0;
float jmlTanah = 0, jmlSuhu = 0, jmlRh = 0; int nTanah = 0, nDht = 0;
Rekaman antrean[N_BUFFER]; int kepala = 0, isi = 0;
uint32_t ctrKirim = 0;             // counter pesan keluar (mulai dari waktu boot)
unsigned long long ctrCmd = 0;     // counter perintah terakhir yang diterima
unsigned long long ctrPing = 0;    // counter PING terakhir yang diterima
unsigned long tSampel = 0, tTelemetri = 0, tCoba = 0, tGanggu = 0;
bool putusBuatan = false;

// ---------- Sensor + derau sintetis (Bagian 6 panduan) ----------
float acak01() { return (random(1, 1000000)) / 1000000.0; }
float gaussian() { return sqrt(-2.0 * log(acak01())) * cos(6.2831853 * acak01()); }

float bacaTanah() {
  float p = 100.0 * (analogRead(PIN_TANAH) - ADC_KERING) / (ADC_BASAH - ADC_KERING);
  p += DERAU_SD * gaussian();
  if (random(100) < LONJAKAN_PERSEN) p += random(2) ? LONJAKAN : -LONJAKAN;
  return constrain(p, 0.0f, 100.0f);
}

float movingAverage(float x) {
  jendela[iJendela] = x;
  iJendela = (iJendela + 1) % N_FILTER;
  if (nJendela < N_FILTER) nJendela++;
  float s = 0;
  for (int i = 0; i < nJendela; i++) s += jendela[i];
  return s / nJendela;
}

// ---------- Pesan keluar ----------
void kirimState(unsigned long long idCmd) {
  char b[260];
  snprintf(b, sizeof b,
    "{\"ctr\":%lu,\"cmd\":%llu,\"pompa\":%d,\"mode\":\"%s\",\"bawah\":%.1f,\"atas\":%.1f,\"terkunci\":%d,\"gerak\":%d,\"ms\":%lu}",
    (unsigned long)++ctrKirim, idCmd, pompa, modeAuto ? "auto" : "manual",
    ambangBawah, ambangAtas, terkunci, gerak, gerak ? relayMs : millis());
  mqtt.publish(T_STATE, b);
}

void kirimEvent(const char* jenis, unsigned long long idCmd) {
  char b[140];
  snprintf(b, sizeof b, "{\"ctr\":%lu,\"event\":\"%s\",\"cmd\":%llu}",
           (unsigned long)++ctrKirim, jenis, idCmd);
  Serial.printf("[EVENT] %s cmd=%llu\n", jenis, idCmd);
  mqtt.publish(T_EVENT, b);
}

// ---------- Aktuator ----------
void setPompa(bool nyala) {
  if (nyala == pompa) return;
  pompa = nyala;
  digitalWrite(PIN_RELAY, pompa ? HIGH : LOW);
  relayMs = millis(); gerak = true;
  if (pompa) pompaSejak = millis();
  Serial.printf("[POMPA] %s (tanah %.1f%%)\n", pompa ? "NYALA" : "MATI", tanahFilter);
}

void logikaPompa() {
  if (pompa && millis() - pompaSejak >= FAILSAFE_MS) {   // failsafe, semua mode
    setPompa(false);
    terkunci = true;                                     // dibuka dengan RESET
    kirimEvent("failsafe", 0);
    kirimState(0);
    return;
  }
  if (!modeAuto || terkunci) return;
  bool sebelum = pompa;
  if (tanahFilter < ambangBawah) setPompa(true);         // on/off dua threshold
  else if (tanahFilter > ambangAtas) setPompa(false);    // = hysteresis
  if (pompa != sebelum) kirimState(0);
}

// ---------- Perintah: "ctr|JENIS|NILAI" ----------
void terimaPerintah(char* topik, byte* isiPesan, unsigned int pjg) {
  char s[80];
  if (pjg >= sizeof s) return;
  memcpy(s, isiPesan, pjg); s[pjg] = 0;
  char *sisa, jenis[12], nilai[24];
  unsigned long long ctr = strtoull(s, &sisa, 10);
  if (sscanf(sisa, "|%11[^|]|%23s", jenis, nilai) != 2) { kirimEvent("format_salah", 0); return; }
  if (!strcmp(jenis, "PING")) {                          // mencocokkan jam untuk E2, tidak mengubah apa pun
    if (ctr <= ctrPing) { kirimEvent("replay_ditolak", ctr); return; }
    ctrPing = ctr;
    char b[120];
    snprintf(b, sizeof b, "{\"ctr\":%lu,\"event\":\"ping\",\"cmd\":%llu,\"ms\":%lu}",
             (unsigned long)++ctrKirim, ctr, millis());
    mqtt.publish(T_EVENT, b);
    return;
  }
  if (ctr <= ctrCmd) { kirimEvent("replay_ditolak", ctr); return; }
  ctrCmd = ctr;
  gerak = false;

  bool sah = true; float lo, hi;
  if (!strcmp(jenis, "MODE") && !strcmp(nilai, "AUTO")) modeAuto = true;
  else if (!strcmp(jenis, "MODE") && !strcmp(nilai, "MANUAL")) modeAuto = false;
  else if (!strcmp(jenis, "POMPA") && !modeAuto && !strcmp(nilai, "ON") && !terkunci) setPompa(true);
  else if (!strcmp(jenis, "POMPA") && !modeAuto && !strcmp(nilai, "OFF")) setPompa(false);
  else if (!strcmp(jenis, "RESET")) terkunci = false;
  else if (!strcmp(jenis, "AMBANG") && sscanf(nilai, "%f,%f", &lo, &hi) == 2
           && lo >= 0 && hi <= 100 && lo < hi) { ambangBawah = lo; ambangAtas = hi; }
  else sah = false;

  Serial.printf("[CMD] %s %s -> %s\n", jenis, nilai, sah ? "OK" : "DITOLAK");
  if (sah) kirimState(ctr); else kirimEvent("perintah_ditolak", ctr);
}

// ---------- Store-and-forward ----------
void simpanRekaman() {
  if (nTanah == 0) return;
  Rekaman r;
  r.ctr = ++ctrKirim; r.ts = time(nullptr);
  r.tanah = jmlTanah / nTanah;
  r.suhu = nDht ? jmlSuhu / nDht : -99; r.rh = nDht ? jmlRh / nDht : -99;
  r.pompa = pompa;
  jmlTanah = jmlSuhu = jmlRh = 0; nTanah = nDht = 0;
  if (isi == N_BUFFER) { kepala = (kepala + 1) % N_BUFFER; isi--; }  // penuh: buang tertua
  antrean[(kepala + isi) % N_BUFFER] = r; isi++;
  if (!mqtt.connected()) Serial.printf("[SIMPAN] offline, antrean=%d\n", isi);
}

void kirimAntrean() {
  while (isi > 0 && mqtt.connected()) {
    Rekaman &r = antrean[kepala];
    char b[200];
    snprintf(b, sizeof b,
      "{\"ctr\":%lu,\"ts\":%lu,\"tanah\":%.1f,\"suhu\":%.1f,\"rh\":%.1f,\"pompa\":%d}",
      (unsigned long)r.ctr, (unsigned long)r.ts, r.tanah, r.suhu, r.rh, r.pompa);
    if (!mqtt.publish(T_TELEMETRI, b)) return;           // gagal: coba lagi nanti
    Serial.printf("[KIRIM] %s\n", b);
    kepala = (kepala + 1) % N_BUFFER; isi--;
  }
}

// ---------- Jaringan ----------
void urusJaringan() {
  bool internetPutus = digitalRead(PIN_INTERNET) == LOW;
  bool gangguan      = digitalRead(PIN_GANGGUAN) == LOW;

  if (gangguan) {                                        // putus-sambung acak
    if (millis() >= tGanggu) {
      putusBuatan = !putusBuatan;
      tGanggu = millis() + (putusBuatan ? random(6000, 12000) : random(10000, 20000));
      Serial.printf("[GANGGUAN] %s\n", putusBuatan ? "putus" : "pulih");
    }
  } else putusBuatan = false;

  if (internetPutus || putusBuatan) {
    if (net.connected()) { net.stop(); Serial.println("[JARINGAN] terputus"); }
    return;
  }
  if (WiFi.status() != WL_CONNECTED) {
    if (millis() - tCoba > 10000) { tCoba = millis(); WiFi.begin("Wokwi-GUEST", "", 6); }
    return;
  }
  if (!mqtt.connected() && millis() - tCoba > 3000) {
    tCoba = millis();
    Serial.print("[MQTT] menyambung (TLS)... ");
    // status juga membawa counter: "ctr|online" dan pesan last will "ctr|offline"
    char hidup[24], wasiat[24];
    snprintf(hidup, sizeof hidup, "%lu|online", (unsigned long)++ctrKirim);
    snprintf(wasiat, sizeof wasiat, "%lu|offline", (unsigned long)++ctrKirim);
    // sesi persisten (cleanSession=false): perintah QoS 1 ditahan broker saat node offline
    if (mqtt.connect(NODE_ID, MQTT_USER, MQTT_PASS, T_STATUS, 1, true, wasiat, false)) {
      Serial.println("OK");
      mqtt.publish(T_STATUS, hidup, true);
      mqtt.subscribe(T_CMD, 1);
    } else Serial.printf("gagal, rc=%d\n", mqtt.state());
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_RELAY, OUTPUT); digitalWrite(PIN_RELAY, LOW);
  pinMode(PIN_INTERNET, INPUT_PULLUP);
  pinMode(PIN_GANGGUAN, INPUT_PULLUP);
  dht.begin();
  randomSeed(micros());

  WiFi.mode(WIFI_STA);
  WiFi.begin("Wokwi-GUEST", "", 6);
  Serial.print("[WIFI] ");
  while (WiFi.status() != WL_CONNECTED) { delay(250); Serial.print("."); }
  Serial.println(" tersambung");

  configTime(0, 0, "pool.ntp.org", "time.google.com");
  Serial.print("[NTP] ");
  while (time(nullptr) < 1700000000) { delay(250); Serial.print("."); }
  ctrKirim = time(nullptr);                              // selalu > sesi sebelumnya
  ctrCmd   = (unsigned long long)time(nullptr) * 1000ULL;// tolak perintah sebelum boot
  ctrPing  = ctrCmd;
  Serial.printf(" epoch=%lu\n", (unsigned long)ctrKirim);

  net.setCACert(CA_CERT);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setBufferSize(512);
  mqtt.setKeepAlive(30);
  mqtt.setCallback(terimaPerintah);
  tTelemetri = millis();
}

void loop() {
  urusJaringan();
  mqtt.loop();

  if (millis() - tSampel >= SAMPEL_MS) {
    tSampel = millis();
    float mentah = bacaTanah();
    tanahFilter = movingAverage(mentah);
    jmlTanah += tanahFilter; nTanah++;
    float t = dht.readTemperature(), h = dht.readHumidity();
    if (!isnan(t) && !isnan(h)) { jmlSuhu += t; jmlRh += h; nDht++; }
    Serial.printf("tanah mentah=%.1f filter=%.1f pompa=%d %s\n",
                  mentah, tanahFilter, pompa, mqtt.connected() ? "online" : "OFFLINE");
    if (nJendela == N_FILTER) logikaPompa();             // tunggu filter penuh
  }
  if (millis() - tTelemetri >= TELEMETRI_MS) { tTelemetri = millis(); simpanRekaman(); }
  kirimAntrean();
  delay(10);
}
