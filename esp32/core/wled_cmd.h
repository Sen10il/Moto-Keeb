// Builds WLED JSON-API command strings. Transport-agnostic: the same string can
// be sent as an HTTP POST body to /json/state, or newline-terminated over UART.
// All builders return the string length, or -1 if the buffer is too small.
#pragma once
#include <stddef.h>
#include <stdint.h>

namespace lever {

struct WledZones {
  uint8_t underglowSeg = 0;  // WLED segment id for the underglow
  uint8_t bodySeg = 1;       // WLED segment id for body lights
};

// zoneMask uses bits from Zone (1 = underglow, 2 = body).
int wledSetZoneOn(char* buf, size_t n, const WledZones& z, uint8_t zoneMask, bool on);
int wledSetZoneColour(char* buf, size_t n, const WledZones& z, uint8_t zoneMask,
                      uint8_t r, uint8_t g, uint8_t b);
int wledSetZoneEffect(char* buf, size_t n, const WledZones& z, uint8_t zoneMask, uint8_t fx);
int wledSetBrightness(char* buf, size_t n, uint8_t bri);
int wledSetPreset(char* buf, size_t n, uint8_t ps);
// Flash-to-pass: zones on, solid white, global brightness 255.
int wledFlashOn(char* buf, size_t n, const WledZones& z, uint8_t zoneMask);
// Ask WLED for its state (response contains state + info).
int wledRequestState(char* buf, size_t n);

// Helpers
void hsvToRgb(uint8_t h, uint8_t s, uint8_t v, uint8_t* r, uint8_t* g, uint8_t* b);

// UART framing: command + '\n'. Returns length or -1.
int wledFrameForUart(char* out, size_t n, const char* cmd);

}  // namespace lever
