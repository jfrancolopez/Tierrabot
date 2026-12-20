#include <Arduino.h>
#include <util/crc16.h>

#if !defined(TIERRA_DIAGNOSTIC) || !defined(ARDUINO_AVR_UNO)
#error Diagnostic Uno builds only
#endif

constexpr byte trig[] = {5, 8};
constexpr byte echo[] = {6, 12};
constexpr byte bumper[] = {A0, A1};
constexpr byte left[] = {9, 10, 4};
constexpr byte right[] = {3, 11, 7};

enum Phase { Idle, Guard, Pulse, Rise, Fall };
Phase phase = Idle;
uint32_t lastPing, riseAt;
byte channel;
int cm[2];
char ticket[9];

uint16_t checksum(const char *p) {
  uint16_t crc = 0xffff;
  while (*p)
    crc = _crc_xmodem_update(crc, *p++);
  return crc;
}

// Exactly R1,xxxxxxxx*HHHH\n. Overflow discards the entire line.
void receive() {
  static char line[17];
  static byte n;
  if (!Serial.available())
    return;
  char c = Serial.read();
  if (c != '\n') {
    if (n < sizeof line)
      line[n++] = c;
    return;
  }
  byte length = n;
  n = 0;
  if (phase != Idle || length != 16 || memcmp(line, "R1,", 3) ||
      line[11] != '*')
    return;
  for (byte i = 3; i < 11; i++)
    if (!isxdigit(line[i]))
      return;
  line[11] = 0;
  char hex[5];
  snprintf(hex, sizeof hex, "%04X", checksum(line));
  if (memcmp(hex, line + 12, 4))
    return;
  memcpy(ticket, line + 3, 8);
  channel = 0;
  phase = Guard;
}

void finish(int value) {
  cm[channel] = value;
  if (!channel) {
    channel = 1;
    phase = Guard;
    return;
  }
  char out[54];
  int n =
      snprintf(out, sizeof out, "T1,%s,uno-r3-d1,%d,%d,%d,%d", ticket, cm[0],
               cm[1], digitalRead(bumper[0]), digitalRead(bumper[1]));
  uint16_t crc = checksum(out);
  snprintf(out + n, sizeof out - n, "*%04X\n", crc);
  Serial.print(out);
  phase = Idle;
}

void setup() {
  for (byte pin : left) {
    digitalWrite(pin, LOW);
    pinMode(pin, OUTPUT);
  }
  for (byte pin : right) {
    digitalWrite(pin, LOW);
    pinMode(pin, OUTPUT);
  }
  for (byte pin : trig)
    pinMode(pin, OUTPUT);
  for (byte pin : echo)
    pinMode(pin, INPUT);
  for (byte pin : bumper)
    pinMode(pin, INPUT_PULLUP);
  Serial.begin(115200);
}

void loop() {
  receive();
  uint32_t now = micros(), age = now - lastPing;
  switch (phase) {
  case Idle:
    break;
  case Guard:
    if (age >= 66000UL) {
      lastPing = now;
      if (digitalRead(echo[channel])) {
        finish(-1);
        break;
      }
      digitalWrite(trig[channel], HIGH);
      lastPing = micros();
      phase = Pulse;
    }
    break;
  case Pulse:
    if (age >= 12) {
      digitalWrite(trig[channel], LOW);
      phase = Rise;
    }
    break;
  case Rise:
    if (age >= 30000UL)
      finish(-1);
    else if (digitalRead(echo[channel])) {
      riseAt = now;
      phase = Fall;
    }
    break;
  case Fall:
    if (age >= 30000UL)
      finish(-1);
    else if (!digitalRead(echo[channel])) {
      int d = (now - riseAt + 29) / 58;
      finish(d >= 2 && d <= 400 ? d : -1);
    }
    break;
  }
}
