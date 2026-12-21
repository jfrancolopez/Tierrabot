#include "../../robot/firmware/src/main.cpp"
#include <iostream>
uint32_t now = 0, ping = 0;
int modes[20], pulses = 0;
uint32_t micros() { return now; }
void pinMode(byte p, int mode) { modes[p] = mode; }
void digitalWrite(byte p, int value) {
  if (value) {
    assert(p == trig[pulses % 2] && now - ping >= 65000);
    pulses++;
    ping = now;
  }
}
int digitalRead(byte p) {
  if (p == A0 || p == A1)
    return p == A1;
  // Left echo simulates 30 cm; right never arrives.
  return p == echo[0] && now - ping >= 200 && now - ping < 1940;
}
int main() {
  setup();
  for (byte p : left)
    assert(modes[p] == OUTPUT);
  for (byte p : right)
    assert(modes[p] == OUTPUT);
  for (byte p : bumper)
    assert(modes[p] == INPUT_PULLUP);
  Serial.input = std::string(std::istreambuf_iterator<char>(std::cin), {});
  for (; now < 400000; now += 4)
    loop();
  // Re-enter setup to verify inactive initialization; not a hardware reset.
  setup();
  for (byte p : left)
    assert(modes[p] == OUTPUT);
  for (byte p : right)
    assert(modes[p] == OUTPUT);
  std::cout << Serial.output;
}
