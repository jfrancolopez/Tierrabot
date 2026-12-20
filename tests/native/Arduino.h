#pragma once
#include <cassert>
#include <cctype>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
using byte = uint8_t;
constexpr int HIGH = 1, LOW = 0, OUTPUT = 1, INPUT = 0, INPUT_PULLUP = 2,
              A0 = 14, A1 = 15;
struct Port {
  std::string input, output;
  void begin(int baud) { assert(baud == 115200); }
  bool available() { return !input.empty(); }
  char read() {
    char c = input[0];
    input.erase(0, 1);
    return c;
  }
  void print(char *s) { output += s; }
} Serial;
uint32_t micros();
void pinMode(byte, int);
void digitalWrite(byte, int);
int digitalRead(byte);
