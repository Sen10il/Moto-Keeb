// Lever controller - ESP32-S3 glue around the tested portable core in ../core.
// Bench build: logs gestures to USB serial, drives WLED over UART, pulses relays.
// (Web UI, config storage, menu feedback and mesh hook are added on top of this.)
#include <Arduino.h>
#include "pins.h"
#include "app.h"
#include "bindings.h"
#include "gesture.h"
#include "relay.h"

using namespace lever;

// ---- WLED over UART (newline-terminated JSON) -------------------------------
struct UartTransport : Transport {
  void send(const char* json) override {
    Serial1.print(json);
    Serial1.print('\n');
    Serial.printf("[wled<-] %s\n", json);
  }
};

static UartTransport uartTx;
static RelayBank relays;
static App app(&uartTx, &relays);
static BindingTable bindings;

static void onGesture(const GestureEvent& e, void*) {
  static const char* kinds[] = {"tap", "hold", "longhold", "release"};
  Serial.printf("[gesture] in=%u %s x%u ctx=0x%02x t=%lu\n", e.input, kinds[(int)e.kind],
                e.count, e.ctx, (unsigned long)e.t);
  app.onGesture(e, bindings, e.t);
}
static GestureEngine engine(onGesture, nullptr);

// ---- debounced inputs ----------------------------------------------------------
static const uint16_t kDebounceMs = 15;
struct Deb { bool stable = false; bool raw = false; uint32_t since = 0; };
static Deb deb[6];
static Deb neutralDeb;

static bool readDebounced(Deb& d, bool rawPressed, uint32_t now) {
  if (rawPressed != d.raw) { d.raw = rawPressed; d.since = now; }
  if (d.raw != d.stable && now - d.since >= kDebounceMs) { d.stable = d.raw; return true; }
  return false;
}

void setup() {
  Serial.begin(115200);
  Serial1.begin(kWledBaud, SERIAL_8N1, kPinWledRx, kPinWledTx);

  // relays first, and forced off
  pinMode(kPinRelayGarage, OUTPUT);  digitalWrite(kPinRelayGarage, LOW);
  pinMode(kPinRelayDashcam, OUTPUT); digitalWrite(kPinRelayDashcam, LOW);

  for (uint8_t p : kInputPins) pinMode(p, INPUT_PULLUP);
  pinMode(kPinNeutral, INPUT_PULLUP);

  bindings.loadDefaults();
  applyDefaultTimings(engine);
  applyDerivedTimings(bindings, engine);
  RelayConfig rc;
  relays.configure(RELAY_GARAGE, rc);
  relays.configure(RELAY_DASHCAM, rc);
  Serial.println("lever controller up");
}

void loop() {
  uint32_t now = millis();

  for (uint8_t i = 0; i < 6; i++) {
    if (readDebounced(deb[i], digitalRead(kInputPins[i]) == LOW, now))
      engine.onInput(i, deb[i].stable, now);
  }
  readDebounced(neutralDeb, digitalRead(kPinNeutral) == LOW, now);
  app.neutral = neutralDeb.stable;

  engine.tick(now);
  app.tick(now);
  relays.tick(now);
  digitalWrite(kPinRelayGarage, relays.level(RELAY_GARAGE) ? HIGH : LOW);
  digitalWrite(kPinRelayDashcam, relays.level(RELAY_DASHCAM) ? HIGH : LOW);

  delay(1);
}
