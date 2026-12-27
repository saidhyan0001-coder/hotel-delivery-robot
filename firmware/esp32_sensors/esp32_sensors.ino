// Proposed ESP32 DevKit wiring profile; verify the installed board before enabling acquisition.
// Profile: two trigger/echo ultrasonic modules + MPU6050 at I2C address 0x68.
// Verify module model, level shifting, polarity and sensor mounting first.
#include <Arduino.h>
#include <Wire.h>
#include <math.h>

// Reference pins, NOT a record of measured prototype wiring.
// Input-only GPIO34/35 are used for the level-shifted echo signals.
constexpr bool WIRING_VERIFIED = false;
constexpr int SDA_PIN = 21, SCL_PIN = 22;
constexpr int TRIG_L = 25, ECHO_L = 34, TRIG_R = 26, ECHO_R = 35;
constexpr uint8_t MPU = 0x68;
bool configured = false;

bool writeReg(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU); Wire.write(reg); Wire.write(val);
  return Wire.endTransmission() == 0;
}
bool readImu(float *a, float *g) {
  Wire.beginTransmission(MPU); Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(MPU, (uint8_t)14) != 14) return false;
  int16_t raw[7];
  for (int i=0;i<7;i++) {
    uint16_t hi = Wire.read(), lo = Wire.read();
    raw[i] = (int16_t)((hi << 8) | lo);
  }
  for (int i=0;i<3;i++) {
    a[i] = raw[i] * (9.80665f / 16384.0f); // +/-2g
    g[i] = raw[i+4] * (PI / (180.0f * 131.0f)); // +/-250 deg/s
  }
  return true;
}
float rangeM(int trig, int echo) {
  digitalWrite(trig, LOW); delayMicroseconds(2);
  digitalWrite(trig, HIGH); delayMicroseconds(10); digitalWrite(trig, LOW);
  unsigned long us = pulseIn(echo, HIGH, 12000);
  return us ? us * 0.000343f / 2.0f : NAN;
}
void printRange(float value) {
  if (isfinite(value)) Serial.print(value, 4); else Serial.print("null");
}
void printVector(float *v, bool ok) {
  if (!ok) { Serial.print("null"); return; }
  Serial.printf("[%0.6f,%0.6f,%0.6f]", v[0], v[1], v[2]);
}
void setup() {
  Serial.begin(115200);
  if (!WIRING_VERIFIED) return;
  int pins[] = {SDA_PIN, SCL_PIN, TRIG_L, ECHO_L, TRIG_R, ECHO_R};
  for (int i=0;i<6;i++) {
    if (pins[i] < 0) return;
    for (int j=0;j<i;j++) if (pins[i]==pins[j]) return;
  }
  pinMode(TRIG_L, OUTPUT); pinMode(TRIG_R, OUTPUT);
  digitalWrite(TRIG_L, LOW); digitalWrite(TRIG_R, LOW);
  pinMode(ECHO_L, INPUT); pinMode(ECHO_R, INPUT);
  Wire.begin(SDA_PIN, SCL_PIN);
  configured = writeReg(0x6B, 0) && writeReg(0x1B, 0) && writeReg(0x1C, 0);
}
void loop() {
  if (!configured) { delay(1000); return; }
  float a[3], g[3];
  float left = rangeM(TRIG_L, ECHO_L);
  delay(60); // sequential ultrasound to reduce cross-talk
  float right = rangeM(TRIG_R, ECHO_R);
  delay(60);
  bool imuOK = readImu(a,g);
  Serial.print("{\"v\":1,\"left_m\":"); printRange(left);
  Serial.print(",\"right_m\":"); printRange(right);
  Serial.print(",\"accel_mps2\":"); printVector(a,imuOK);
  Serial.print(",\"gyro_radps\":"); printVector(g,imuOK);
  Serial.println("}");
}
