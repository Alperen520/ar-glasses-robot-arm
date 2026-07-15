# Kurulum ve Çalıştırma

## Çalışma zinciri

```
AR gözlük (IMU)
   → Rust read_sensors (JSON çıktısı)
   → Python köprü (imu_serial_bridge.py — AHRS + açı eşleme)
   → ESP32 (robot_imu_control.ino)
   → 3 servo (base / shoulder / elbow)
```

---

## Tek seferlik kurulum

### 1) ESP32 firmware yükleme
- Arduino IDE'de `firmware/robot_imu_control/robot_imu_control.ino` dosyasını aç.
- **ESP32Servo** kütüphanesini Arduino Library Manager'dan kur
  (Sketch → Include Library → Manage Libraries → "ESP32Servo").
- Servo bağlantıları:
  | Servo    | Pin |
  |----------|-----|
  | base     | 25  |
  | shoulder | 26  |
  | elbow    | 27  |
- ESP32'ye yükle (Upload).

### 2) Python paketleri
```bash
pip install -r bridge/requirements.txt
```

### 3) Rust tarafını derle
```bash
cd ar-drivers-rs
cargo build --no-default-features --features "nreal rusb" --example read_sensors
```
İlk derleme biraz sürer. "Finished" yazınca tamamdır; uyarı mesajları normaldir.

---

## Her çalıştırmada

### 1) Donanımı bağla
- ESP32'yi USB ile Mac'e bağla.
- AR gözlüğü Mac'e USB-C ile bağla.
- Servolara güç ver.

### 2) ESP32 portunu bul
```bash
ls /dev/cu.*
# örn: /dev/cu.usbserial-0001
```

### 3) Köprüyü başlat (ana komut)
```bash
cd bridge
python3 imu_serial_bridge.py /dev/cu.usbserial-0001
```
Port vermezsen otomatik bulmaya çalışır.

### 4) Kalibrasyon
"Gözlüğü sabit tutun, 3 sn kalibre" yazınca gözlüğü 3 saniye kıpırdatmadan tut.
Kalibrasyon bitince kafanı çevirdikçe kol hareket eder.

---

## Kullanım (köprü çalışırken)

### Hareket eşlemesi
| Kafa hareketi           | Robot eklemi      | Aralık   |
|-------------------------|-------------------|----------|
| Sağa/sola çevir (Yaw)   | taban (base)      | 20–160°  |
| Yukarı/aşağı bak (Pitch)| omuz (shoulder)   | 90–150°  |
| Sağa/sola eğ (Roll)     | dirsek (elbow)    | 60–150°  |

### Tuşlar
| Tuş     | İşlev |
|---------|-------|
| `Z`     | Şu anki kafa pozunu nötr/sıfır kabul et |
| `R`     | AHRS resetle (kayma olursa gözlüğü sabit tut) |
| `Ctrl+C`| Çık (kol otomatik nötr poza döner) |

Ekranda görmen gereken: `Yaw.. Pitch.. Roll.. → B.. S.. E..`

---

## Test / ipuçları

- **ESP32 olmadan test:** Sadece gözlük açılarını ekranda görmek için:
  ```bash
  cd bridge
  python3 imu_orientation.py
  ```
- **Hareket az/çok gelirse:** `bridge/imu_serial_bridge.py` içindeki
  `YAW_RANGE` / `PITCH_RANGE` / `ROLL_RANGE` değerlerini değiştir
  (küçük değer = daha hassas/çok hareket).
- **Ters yönde giderse:** aynı dosyada base/elbow için `scale(-yaw...)` ve
  `scale(-roll...)` satırlarındaki eksi işaretini ekle/çıkar.
- **Kol titrer/sert hareket ederse:** ESP32 firmware'inde `SMOOTH_STEP`
  değerini küçült (daha yumuşak).
- **Güvenlik:** ESP32 her açıyı MIN/MAX sınırına clamp eder; ayrıca 1.5 sn
  komut gelmezse kol otomatik nötr poza döner (failsafe).
