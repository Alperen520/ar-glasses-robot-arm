# AR Gözlük ile Robot Kol Kontrolü · AR-Glasses Robot Arm Control

> AR gözlüğün dahili IMU sensöründen okunan kafa hareketleriyle 3 eklemli bir robot kolunu gerçek zamanlı kontrol eden proje.
> A project that controls a 3-joint robot arm in real time using head motion read from an AR glasses' built-in IMU sensor.

<p>
  <img alt="Platform" src="https://img.shields.io/badge/platform-ESP32-blue">
  <img alt="Rust" src="https://img.shields.io/badge/driver-Rust-orange">
  <img alt="Python" src="https://img.shields.io/badge/bridge-Python%203-green">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-lightgrey">
</p>

---

<a name="türkçe"></a>

# 🇹🇷 Türkçe

## İçindekiler
- [Proje nedir?](#proje-nedir)
- [Nasıl çalışır?](#nasıl-çalışır)
- [Dizin yapısı](#dizin-yapısı)
- [Donanım gereksinimleri](#donanım-gereksinimleri)
- [Kurulum](#kurulum-tr)
- [Çalıştırma](#çalıştırma-tr)
- [Hareket eşlemesi ve tuşlar](#hareket-eşlemesi-ve-tuşlar)
- [Sorun giderme / ipuçları](#sorun-giderme)
- [Güvenlik](#güvenlik-tr)

<a name="proje-nedir"></a>
## Proje nedir?

Bu proje, bir **AR gözlüğün** (Rokid Air / Nreal / Xreal gibi) içindeki **IMU**
(ivmeölçer + jiroskop) sensörünü kullanarak kullanıcının kafa hareketlerini
okur ve bu hareketleri bir **robot kola** aktarır. Kafanı sağa-sola çevirdiğinde,
yukarı-aşağı baktığında veya sağa-sola eğdiğinde robot kolun ilgili eklemi
gerçek zamanlı olarak hareket eder.

Sistem üç ana katmandan oluşur:
1. **Rust sürücüsü** — gözlüğün USB üzerinden gönderdiği ham sensör verisini okur ve JSON olarak yayınlar.
2. **Python köprü** — bu veriyi alır, AHRS (yönelim kestirimi) ile Roll/Pitch/Yaw açılarına çevirir, güvenli servo aralıklarına ölçekler ve ESP32'ye seri porttan gönderir.
3. **ESP32 firmware** — gelen açı komutlarını alıp servolara uygular; hareketi yumuşatır ve güvenlik sınırlarını uygular.

<a name="nasıl-çalışır"></a>
## Nasıl çalışır?

```
┌─────────────┐   USB-C    ┌──────────────────┐   JSON     ┌──────────────────┐
│  AR Gözlük  │ ─────────► │  Rust sürücü     │ ─────────► │  Python köprü    │
│   (IMU)     │            │  read_sensors    │  (stdout)  │  AHRS + eşleme   │
└─────────────┘            └──────────────────┘            └────────┬─────────┘
                                                                     │ USB Seri
                                                                     │ "B90 S120 E70\n"
                                                                     ▼
                                                          ┌──────────────────┐
                                                          │   ESP32 firmware │
                                                          │  clamp + smooth  │
                                                          └────────┬─────────┘
                                                                   │ PWM
                                            ┌──────────────────────┼──────────────────────┐
                                            ▼                       ▼                       ▼
                                      base servo (25)       shoulder servo (26)      elbow servo (27)
```

Köprünün ESP32'ye gönderdiği komut formatı: `B<açı> S<açı> E<açı>` (her satır `\n` ile biter).
`B` = base (taban), `S` = shoulder (omuz), `E` = elbow (dirsek).

<a name="dizin-yapısı"></a>
## Dizin yapısı

```
.
├── ar-drivers-rs/            # AR gözlük IMU sürücüsü (Rust)
│   └── examples/read_sensors.rs   → JSON çıktı için özelleştirildi
├── bridge/                   # Python köprü katmanı
│   ├── imu_serial_bridge.py       → ANA: gözlük açılarını ESP32'ye gönderir
│   ├── imu_orientation.py         → ESP32'siz test: açıları ekrana yazar
│   ├── imu_bridge.py              → ham IMU akışını gösterir
│   ├── imu_axis_check.py          → eksen teşhisi (kalibrasyon yardımcısı)
│   └── requirements.txt
├── firmware/                 # ESP32 Arduino kodları
│   ├── robot_imu_control/         → robot kol denetleyici firmware'i
│   └── camera_web_server/         → (opsiyonel) ESP32-CAM canlı görüntü
└── docs/
    └── kurulum-ve-calistirma.md   → detaylı kurulum ve kullanım adımları
```

<a name="donanım-gereksinimleri"></a>
## Donanım gereksinimleri

| Bileşen | Açıklama |
|---------|----------|
| AR gözlük | Rokid Air / Nreal / Xreal — IMU'lu, USB-C |
| ESP32 | Herhangi bir ESP32 geliştirme kartı |
| Servo × 3 | MG996R (base / shoulder / elbow) |
| Güç kaynağı | Servolar için harici 5–6 V güç |
| Kablolar | ESP32 ↔ servo bağlantıları + USB kabloları |

Servo pin bağlantıları: **base → 25**, **shoulder → 26**, **elbow → 27**.

<a name="kurulum-tr"></a>
## Kurulum

**1) Rust sürücüsünü derle**
```bash
cd ar-drivers-rs
cargo build --no-default-features --features "nreal rusb" --example read_sensors
```
İlk derleme biraz sürer. "Finished" yazınca tamamdır; uyarılar normaldir.

**2) Python bağımlılıklarını kur**
```bash
pip install -r bridge/requirements.txt
```

**3) ESP32 firmware'ini yükle**
- Arduino IDE'de `firmware/robot_imu_control/robot_imu_control.ino` dosyasını aç.
- **ESP32Servo** kütüphanesini Arduino Library Manager'dan kur.
- Kartı seç, portu seç ve **Upload**.

<a name="çalıştırma-tr"></a>
## Çalıştırma

```bash
# 1) Donanımı bağla: ESP32 + gözlük USB'ye, servolara güç ver
# 2) ESP32 portunu bul:
ls /dev/cu.*        # örn: /dev/cu.usbserial-0001

# 3) Köprüyü başlat:
cd bridge
python3 imu_serial_bridge.py /dev/cu.usbserial-0001
```
Port vermezsen script otomatik bulmaya çalışır. Başlangıçta *"Gözlüğü sabit tutun,
3 sn kalibre"* uyarısı gelince gözlüğü 3 saniye kıpırdatmadan tut. Kalibrasyon
bitince kafanı hareket ettirdikçe kol tepki verir.

**ESP32 olmadan test** (sadece açıları ekranda görmek için):
```bash
cd bridge && python3 imu_orientation.py
```

<a name="hareket-eşlemesi-ve-tuşlar"></a>
## Hareket eşlemesi ve tuşlar

| Kafa hareketi            | Robot eklemi     | Aralık   |
|--------------------------|------------------|----------|
| Sağa/sola çevir (Yaw)    | taban (base)     | 20–160°  |
| Yukarı/aşağı bak (Pitch) | omuz (shoulder)  | 90–150°  |
| Sağa/sola eğ (Roll)      | dirsek (elbow)   | 60–150°  |

| Tuş      | İşlev |
|----------|-------|
| `Z`      | Şu anki kafa pozunu nötr/sıfır kabul et |
| `R`      | AHRS'yi resetle (kayma olursa gözlüğü sabit tut) |
| `Ctrl+C` | Çıkış (kol otomatik nötr poza döner) |

<a name="sorun-giderme"></a>
## Sorun giderme / ipuçları

- **Hareket az/çok geliyor:** `bridge/imu_serial_bridge.py` içindeki
  `YAW_RANGE` / `PITCH_RANGE` / `ROLL_RANGE` değerlerini ayarla (küçük değer = daha çok hareket).
- **Kol ters yönde gidiyor:** aynı dosyada `scale(-yaw...)` / `scale(-roll...)`
  satırlarındaki eksi işaretini ekle/çıkar.
- **Kol titriyor / sert hareket ediyor:** firmware'deki `SMOOTH_STEP` değerini küçült.
- **Port bulunamıyor:** `ls /dev/cu.*` ile doğru portu bul ve komuta parametre olarak ver.

<a name="güvenlik-tr"></a>
## Güvenlik

ESP32 firmware'i gelen her açıyı mekanik **MIN/MAX** sınırlarına clamp eder;
ayrıca **1.5 saniye** komut gelmezse kol otomatik olarak nötr poza döner (failsafe).
Böylece Python tarafı hata yapsa bile kol mekanik sınırı aşmaz.

Detaylı adımlar: [docs/kurulum-ve-calistirma.md](docs/kurulum-ve-calistirma.md)

---
---

<a name="english"></a>

# 🇬🇧 English

## Table of Contents
- [What is this?](#what-is-this)
- [How it works](#how-it-works)
- [Repository layout](#repository-layout)
- [Hardware requirements](#hardware-requirements)
- [Setup](#setup-en)
- [Running](#running-en)
- [Motion mapping & keys](#motion-mapping)
- [Troubleshooting](#troubleshooting)
- [Safety](#safety-en)

<a name="what-is-this"></a>
## What is this?

This project uses the **IMU** (accelerometer + gyroscope) inside a pair of
**AR glasses** (such as Rokid Air / Nreal / Xreal) to read the user's head
motion and drive a **robot arm** with it. When you turn your head left/right,
look up/down, or tilt sideways, the matching joint of the robot arm moves in
real time.

The system has three layers:
1. **Rust driver** — reads the raw sensor data the glasses stream over USB and prints it as JSON.
2. **Python bridge** — consumes that data, runs AHRS (orientation estimation) to obtain Roll/Pitch/Yaw, scales the angles into safe servo ranges, and sends them to the ESP32 over serial.
3. **ESP32 firmware** — receives the angle commands and applies them to the servos, smoothing the motion and enforcing safety limits.

<a name="how-it-works"></a>
## How it works

```
┌─────────────┐   USB-C    ┌──────────────────┐   JSON     ┌──────────────────┐
│ AR Glasses  │ ─────────► │  Rust driver     │ ─────────► │  Python bridge   │
│   (IMU)     │            │  read_sensors    │  (stdout)  │  AHRS + mapping  │
└─────────────┘            └──────────────────┘            └────────┬─────────┘
                                                                     │ USB Serial
                                                                     │ "B90 S120 E70\n"
                                                                     ▼
                                                          ┌──────────────────┐
                                                          │  ESP32 firmware  │
                                                          │  clamp + smooth  │
                                                          └────────┬─────────┘
                                                                   │ PWM
                                            ┌──────────────────────┼──────────────────────┐
                                            ▼                       ▼                       ▼
                                      base servo (25)       shoulder servo (26)      elbow servo (27)
```

Command format sent to the ESP32: `B<angle> S<angle> E<angle>` (each line ends with `\n`).
`B` = base, `S` = shoulder, `E` = elbow.

<a name="repository-layout"></a>
## Repository layout

```
.
├── ar-drivers-rs/            # AR glasses IMU driver (Rust)
│   └── examples/read_sensors.rs   → customized to emit JSON
├── bridge/                   # Python bridge layer
│   ├── imu_serial_bridge.py       → MAIN: sends glasses angles to the ESP32
│   ├── imu_orientation.py         → test without ESP32: prints angles to screen
│   ├── imu_bridge.py              → shows the raw IMU stream
│   ├── imu_axis_check.py          → axis diagnostics (calibration helper)
│   └── requirements.txt
├── firmware/                 # ESP32 Arduino sketches
│   ├── robot_imu_control/         → robot arm controller firmware
│   └── camera_web_server/         → (optional) ESP32-CAM live video
└── docs/
    └── kurulum-ve-calistirma.md   → detailed setup & usage (Turkish)
```

<a name="hardware-requirements"></a>
## Hardware requirements

| Component | Notes |
|-----------|-------|
| AR glasses | Rokid Air / Nreal / Xreal — with IMU, USB-C |
| ESP32 | Any ESP32 dev board |
| Servo × 3 | MG996R (base / shoulder / elbow) |
| Power supply | External 5–6 V for the servos |
| Wiring | ESP32 ↔ servo connections + USB cables |

Servo pins: **base → 25**, **shoulder → 26**, **elbow → 27**.

<a name="setup-en"></a>
## Setup

**1) Build the Rust driver**
```bash
cd ar-drivers-rs
cargo build --no-default-features --features "nreal rusb" --example read_sensors
```
The first build takes a while. "Finished" means it's done; warnings are normal.

**2) Install Python dependencies**
```bash
pip install -r bridge/requirements.txt
```

**3) Flash the ESP32 firmware**
- Open `firmware/robot_imu_control/robot_imu_control.ino` in the Arduino IDE.
- Install the **ESP32Servo** library via the Arduino Library Manager.
- Select the board and port, then **Upload**.

<a name="running-en"></a>
## Running

```bash
# 1) Connect hardware: ESP32 + glasses over USB, power the servos
# 2) Find the ESP32 port:
ls /dev/cu.*        # e.g. /dev/cu.usbserial-0001

# 3) Start the bridge:
cd bridge
python3 imu_serial_bridge.py /dev/cu.usbserial-0001
```
If you omit the port the script tries to auto-detect it. When you see
*"hold the glasses still, calibrating 3 s"*, keep the glasses motionless for
3 seconds. After calibration, moving your head moves the arm.

**Test without an ESP32** (just print the angles):
```bash
cd bridge && python3 imu_orientation.py
```

<a name="motion-mapping"></a>
## Motion mapping & keys

| Head motion            | Robot joint      | Range    |
|------------------------|------------------|----------|
| Turn left/right (Yaw)  | base             | 20–160°  |
| Look up/down (Pitch)   | shoulder         | 90–150°  |
| Tilt left/right (Roll) | elbow            | 60–150°  |

| Key      | Action |
|----------|--------|
| `Z`      | Treat the current head pose as neutral/zero |
| `R`      | Reset AHRS (hold the glasses still if it drifts) |
| `Ctrl+C` | Quit (the arm returns to neutral automatically) |

<a name="troubleshooting"></a>
## Troubleshooting

- **Too little / too much motion:** tune `YAW_RANGE` / `PITCH_RANGE` /
  `ROLL_RANGE` in `bridge/imu_serial_bridge.py` (smaller value = more motion).
- **Arm moves the wrong way:** add/remove the minus sign on the
  `scale(-yaw...)` / `scale(-roll...)` lines in the same file.
- **Arm jitters / moves harshly:** lower `SMOOTH_STEP` in the firmware.
- **Port not found:** find the correct port with `ls /dev/cu.*` and pass it as an argument.

<a name="safety-en"></a>
## Safety

The ESP32 firmware clamps every incoming angle to mechanical **MIN/MAX** limits,
and if no command arrives for **1.5 seconds** the arm automatically returns to a
neutral pose (failsafe). So even if the Python side misbehaves, the arm never
exceeds its mechanical limits.

---

## Third-party / license

`ar-drivers-rs` is a derivative — adapted for JSON output — of
[ar-drivers-rs](https://github.com/badicsalex/ar-drivers-rs) and keeps its own
`LICENSE` file. The `ESP32Servo` library is installed separately via the Arduino
Library Manager and is not bundled in this repository.
