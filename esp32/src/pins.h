// PROVISIONAL pin map for the ESP32-S3 bench build. The final map is decided
// when the PCB is designed. All inputs are active-low with internal pull-ups
// (lever switches / opto outputs pull to GND).
#pragma once
#include <Arduino.h>

// gesture inputs, indexed by lever::InputId
static const uint8_t kInputPins[6] = {
  4,   // IN_LEFT   left lever push-forward
  5,   // IN_RIGHT  right lever push-forward
  6,   // IN_BRAKE  brake-light sense (via opto)
  7,   // IN_AUX1   spare hidden button
  15,  // IN_AUX2   spare hidden button
  16,  // IN_AUX3   spare hidden button
};
static const uint8_t kPinNeutral = 17;     // neutral-light sense (active low = in neutral)

// settings encoder (under the seat, not used while riding)
static const uint8_t kPinEncA = 18, kPinEncB = 8, kPinEncBtn = 3;

// relay drivers (active high; hardware must default them OFF at reset)
static const uint8_t kPinRelayGarage = 9;
static const uint8_t kPinRelayDashcam = 10;

// wired link to the WLED ESP32-C3
static const uint8_t kPinWledTx = 11;      // -> WLED RX
static const uint8_t kPinWledRx = 12;      // <- WLED TX (optional)
static const uint32_t kWledBaud = 115200;

static const uint8_t kPinStatusLed = 48;   // onboard RGB on many S3 dev boards; adjust
