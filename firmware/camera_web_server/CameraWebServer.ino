#include <Servo.h>

Servo myServo;

const int SERVO_PIN = 9;
const int DELAY_MS  = 15;

void setup() {
  myServo.attach(SERVO_PIN);
  myServo.write(90);
  delay(500);
}

void loop() {
  for (int pos = 0; pos <= 90; pos++) {
    myServo.write(pos);
    delay(DELAY_MS);
  }
  delay(300);

  for (int pos = 90; pos <= 180; pos++) {
    myServo.write(pos);
    delay(DELAY_MS);
  }
  delay(300);

  for (int pos = 180; pos >= 0; pos--) {
    myServo.write(pos);
    delay(DELAY_MS);
  }
  delay(300);
}