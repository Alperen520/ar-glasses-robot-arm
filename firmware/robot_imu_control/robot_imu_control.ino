/*
 * robot_imu_control.ino
 * ---------------------------------------------------------------
 * 3x MG996R servoyu ESP32 ile, USB seri porttan gelen komutlarla sürer.
 * Komutları Mac'teki imu_serial_bridge.py gönderir (gözlük açılarından).
 *
 * Komut formatı (her satır bir komut, \n ile biter):
 *     B<aci> S<aci> E<aci>
 * Örnek:
 *     B90 S120 E70
 *   B = base (taban), S = shoulder (omuz), E = elbow (dirsek)
 *
 * Eksik harf gönderebilirsin; sadece "B45" da geçerlidir (diğerleri sabit kalır).
 *
 * GÜVENLİK: Gelen açı ne olursa olsun aşağıdaki MIN/MAX sınırlarına
 * clamp edilir. Yani Python tarafı hata yapsa bile kol mekanik sınırı aşmaz.
 * Bu sınırlar senin orijinal kodundaki güvenli değerlerle aynıdır.
 */

#include <ESP32Servo.h>

Servo baseServo;
Servo shoulderServo;
Servo elbowServo;

#define BASE_PIN      25
#define SHOULDER_PIN  26
#define ELBOW_PIN     27

// --- Güvenli açı sınırları (orijinal kodunla aynı) ---
#define BASE_MIN      20
#define BASE_START    90
#define BASE_MAX      160

#define SHOULDER_MIN  90
#define SHOULDER_START 90
#define SHOULDER_MAX  150

#define ELBOW_MIN     60
#define ELBOW_START   90
#define ELBOW_MAX     150

// Hedef açılar (komutla güncellenir) ve gerçek (yumuşatılmış) açılar
float baseTarget     = BASE_START,     baseCur     = BASE_START;
float shoulderTarget = SHOULDER_START, shoulderCur = SHOULDER_START;
float elbowTarget    = ELBOW_START,    elbowCur    = ELBOW_START;

// Yumuşatma: her döngüde hedefe doğru en fazla bu kadar derece yaklaş.
// Küçük = daha yumuşak/yavaş, büyük = daha hızlı/sert. 1.5 iyi başlangıç.
const float SMOOTH_STEP = 3.0;
const int   UPDATE_MS   = 15;   // servo güncelleme periyodu (~66 Hz)

// Komut gelmezse güvenlik için ne kadar sonra "bağlantı koptu" sayılsın (ms)
const unsigned long FAILSAFE_MS = 1500;
unsigned long lastCmdMs = 0;

String inBuf = "";

int clampi(int v, int lo, int hi) {
  if (v < lo) return lo;
  if (v > hi) return hi;
  return v;
}

float approach(float cur, float target, float step) {
  if (cur < target) { cur += step; if (cur > target) cur = target; }
  else if (cur > target) { cur -= step; if (cur < target) cur = target; }
  return cur;
}

void parseCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  // Boşlukla ayrılmış token'ları gez: B90 S120 E70
  int start = 0;
  while (start < cmd.length()) {
    int sp = cmd.indexOf(' ', start);
    String tok = (sp == -1) ? cmd.substring(start) : cmd.substring(start, sp);
    tok.trim();
    if (tok.length() >= 2) {
      char c = tok.charAt(0);
      int val = tok.substring(1).toInt();
      switch (c) {
        case 'B': case 'b':
          baseTarget = clampi(val, BASE_MIN, BASE_MAX); break;
        case 'S': case 's':
          shoulderTarget = clampi(val, SHOULDER_MIN, SHOULDER_MAX); break;
        case 'E': case 'e':
          elbowTarget = clampi(val, ELBOW_MIN, ELBOW_MAX); break;
      }
    }
    if (sp == -1) break;
    start = sp + 1;
  }
  lastCmdMs = millis();
}

void setup() {
  Serial.begin(115200);

  baseServo.setPeriodHertz(50);
  shoulderServo.setPeriodHertz(50);
  elbowServo.setPeriodHertz(50);

  baseServo.attach(BASE_PIN, 500, 2500);
  shoulderServo.attach(SHOULDER_PIN, 500, 2500);
  elbowServo.attach(ELBOW_PIN, 500, 2500);

  // Başlangıçta nötr poz
  baseServo.write((int)baseCur);
  shoulderServo.write((int)shoulderCur);
  elbowServo.write((int)elbowCur);

  lastCmdMs = millis();
  delay(1000);
  Serial.println("READY");  // Python köprü bunu bekleyebilir
}

void loop() {
  // 1) Seri porttan gelen satırları oku
  while (Serial.available() > 0) {
    char ch = (char)Serial.read();
    if (ch == '\n') {
      parseCommand(inBuf);
      inBuf = "";
    } else if (ch != '\r') {
      inBuf += ch;
      if (inBuf.length() > 64) inBuf = "";  // taşma koruması
    }
  }

  // 2) Failsafe: uzun süre komut gelmediyse nötr poza dön (kontrolsüz kalmasın)
  if (millis() - lastCmdMs > FAILSAFE_MS) {
    baseTarget     = BASE_START;
    shoulderTarget = SHOULDER_START;
    elbowTarget    = ELBOW_START;
  }

  // 3) Servoları hedefe doğru yumuşakça yürüt
  static unsigned long lastUpdate = 0;
  if (millis() - lastUpdate >= UPDATE_MS) {
    lastUpdate = millis();
    baseCur     = approach(baseCur,     baseTarget,     SMOOTH_STEP);
    shoulderCur = approach(shoulderCur, shoulderTarget, SMOOTH_STEP);
    elbowCur    = approach(elbowCur,    elbowTarget,    SMOOTH_STEP);

    baseServo.write((int)baseCur);
    shoulderServo.write((int)shoulderCur);
    elbowServo.write((int)elbowCur);
  }
}
