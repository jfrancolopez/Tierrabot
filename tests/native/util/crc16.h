#pragma once
uint16_t _crc_xmodem_update(uint16_t crc, uint8_t b) {
  crc ^= uint16_t(b) << 8;
  for (int i = 0; i < 8; i++)
    crc = (crc & 0x8000) ? (crc << 1) ^ 0x1021 : crc << 1;
  return crc;
}
