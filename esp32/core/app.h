// Application layer: turns gesture events into WLED commands + relay pulses.
// Transport-agnostic (UART / WiFi / test mock) and hardware-agnostic.
#pragma once
#include <stdint.h>
#include "bindings.h"
#include "relay.h"
#include "wled_cmd.h"

namespace lever {

struct Transport {
  virtual ~Transport() {}
  virtual void send(const char* json) = 0;   // one complete WLED JSON command
};

struct AppConfig {
  WledZones zones;
  uint8_t colourStep = 16;       // hue step per ColourStep (0-255 wheel)
  uint8_t brightStep = 8;        // per ramp tick
  uint16_t rampIntervalMs = 60;
  uint8_t presetCount = 8;       // presets 1..N cycle
  uint8_t effectCount = 20;      // effects 0..N-1 cycle
  uint8_t minBrightness = 8;
};

struct Favourite {
  bool used = false;
  uint8_t hue = 0, sat = 255, bri = 128, fx = 0;
};

constexpr int kFavSlots = 6;

struct LightState {
  bool on[2] = {false, false};   // [0] underglow, [1] body
  uint8_t hue = 0, sat = 255, bri = 128, fx = 0, preset = 1;
};

class App {
 public:
  typedef void (*MeshCb)(int msgId, void* user);
  typedef void (*MenuCb)(void* user);

  App(Transport* t, RelayBank* r) : tx_(t), relays_(r) {}

  AppConfig cfg;
  LightState light;
  Favourite fav[kFavSlots];
  bool neutral = false;          // updated by the host from the neutral sense input

  void setMeshCb(MeshCb cb, void* u) { meshCb_ = cb; meshUser_ = u; }
  void setMenuCb(MenuCb cb, void* u) { menuCb_ = cb; menuUser_ = u; }

  void onGesture(const GestureEvent& e, const BindingTable& bt, uint32_t now);
  void tick(uint32_t now);       // ramps etc.

 private:
  void run(const Action& a, bool release, uint32_t now, uint8_t input);
  void sendZoneOn(uint8_t mask, bool on);
  void sendColour();
  void sendRestore();
  uint8_t onMask() const { return (light.on[0] ? 1 : 0) | (light.on[1] ? 2 : 0); }
  void setOn(uint8_t mask, bool on);

  Transport* tx_;
  RelayBank* relays_;
  MeshCb meshCb_ = nullptr; void* meshUser_ = nullptr;
  MenuCb menuCb_ = nullptr; void* menuUser_ = nullptr;

  // momentary bookkeeping (one active momentary per lever slot is plenty)
  uint8_t savedOn_[kMaxInputs] = {0};     // zone on-state before a ZoneMomentary, per input
  bool momentary_[kMaxInputs] = {false};
  uint8_t savedFlash_[kMaxInputs] = {0};  // same for FlashMomentary
  bool flashing_[kMaxInputs] = {false};
  int8_t ramp_ = 0;              // +1/-1 while a BrightnessRamp hold is active
  uint32_t nextRamp_ = 0;
  uint8_t nextFavSave_ = 0;
  uint8_t nextFavRecall_ = 0;
};

}  // namespace lever
