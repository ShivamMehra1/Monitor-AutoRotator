/*
  Auto Rotate - Monitor orientation via Arduino Uno + MPU-6050
  Detects physical rotation and sends orientation over USB Serial.
  PC runs pc_listener.py (or AutoRotateListener.exe) to apply Windows display rotation.
  Uses raw I2C for MPU6050 so it works with clones (WHO_AM_I 0x68 or 0x70).
*/

#include <Wire.h>

#define PWR_MGMT_1    0x6B
#define ACCEL_XOUT_H  0x3B   // 6 bytes: XH,XL, YH,YL, ZH,ZL

uint8_t mpuAddr = 0x68;  // set in setup after detection

// Arduino Uno I2C: SDA = A4, SCL = A5 (default for Wire)

// Orientation: 0 = Landscape, 1 = Portrait 90°, 2 = Landscape 180°, 3 = Portrait 270°
#define ORIENT_DEBOUNCE_MS 600
#define POLL_INTERVAL_MS   50

int lastSentOrientation = -1;
int currentStableOrientation = -1;
unsigned long stableSince = 0;
unsigned long lastPoll = 0;

bool mpu6050Begin(uint8_t addr) {
  Wire.beginTransmission(addr);
  if (Wire.endTransmission() != 0)
    return false;
  Wire.beginTransmission(addr);
  Wire.write(PWR_MGMT_1);
  Wire.write(0);
  if (Wire.endTransmission() != 0)
    return false;
  delay(50);
  return true;
}

bool mpu6050ReadAccel(float &ax, float &ay, float &az) {
  Wire.beginTransmission(mpuAddr);
  Wire.write(ACCEL_XOUT_H);
  if (Wire.endTransmission(false) != 0)
    return false;
  if (Wire.requestFrom((uint8_t)mpuAddr, (uint8_t)6) != 6)
    return false;
  int16_t x = (Wire.read() << 8) | Wire.read();
  int16_t y = (Wire.read() << 8) | Wire.read();
  int16_t z = (Wire.read() << 8) | Wire.read();
  const float scale = 1.0f / 16384.0f;  // ±2g
  ax = x * scale;
  ay = y * scale;
  az = z * scale;
  return true;
}

// Scan I2C bus (for debugging)
void i2cScan() {
  for (byte addr = 1; addr < 127; addr++) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) {
      Serial.print("  Found at 0x");
      if (addr < 16) Serial.print("0");
      Serial.println(addr, HEX);
    }
  }
}

/*
 * Orientation index 0..3 from accelerometer.
 * Mount sensor: X = right, Y = up, Z = toward you in normal landscape.
 */
int getOrientationFromAccel(float ax, float ay, float az) {
  float upX = -ax;
  float upY = -ay;
  float angleDeg = atan2(upY, upX) * 180.0f / (float)PI;
  if (angleDeg < 0) angleDeg += 360.0f;
  int quarter = (int)(angleDeg / 90.0f + 0.5f) % 4;
  return quarter;
}

void setup() {
  Serial.begin(115200);
  delay(500);

  Wire.begin();
  Wire.setClock(100000);

  if (!mpu6050Begin(0x68)) {
    if (!mpu6050Begin(0x69)) {
      Serial.println("ERR:MPU6050 not found");
      Serial.println("I2C scan:");
      i2cScan();
      while (1) delay(1000);
    } else {
      mpuAddr = 0x69;
    }
  }

  Serial.println("READY");
}

void loop() {
  unsigned long now = millis();
  if (now - lastPoll < POLL_INTERVAL_MS) {
    delay(5);
    return;
  }
  lastPoll = now;

  float ax, ay, az;
  if (!mpu6050ReadAccel(ax, ay, az)) {
    return;
  }

  int orient = getOrientationFromAccel(ax, ay, az);

  if (orient != currentStableOrientation) {
    currentStableOrientation = orient;
    stableSince = now;
  } else if ((now - stableSince) >= ORIENT_DEBOUNCE_MS && orient != lastSentOrientation) {
    lastSentOrientation = orient;
    Serial.print("ORIENT:");
    Serial.println(orient);
  }

  delay(5);
}
