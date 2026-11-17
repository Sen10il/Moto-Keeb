// Binding table: (input, modifier context, gesture) -> action.
#pragma once
#include <stdint.h>
#include "gesture.h"

namespace lever {

enum Zone : uint8_t { ZONE_UNDERGLOW = 1, ZONE_BODY = 2, ZONE_ALL = 3 };

enum class ActionType : uint8_t {
  None = 0,
  ZoneToggle,       // a = zone mask
  ZoneMomentary,    // a = zone mask: on at Hold, off at HoldRelease
  FlashMomentary,   // a = zone mask: white full-bright while held, then restore
  ColourStep,       // a = +1/-1 (hue step)
  BrightnessRamp,   // a = +1/-1: ramps while held (needs a Hold binding)
  PresetStep,       // a = +1/-1
  PresetSet,        // a = preset id
  EffectStep,       // a = +1/-1
  FavouriteRecall,  // a = slot (0-based), -1 = next
  FavouriteSave,    // a = slot (0-based), -1 = next free/rotating
  RelayPulse,       // a = relay id (RELAY_GARAGE / RELAY_DASHCAM)
  MenuEnter,
  MeshStatus,       // a = message id (e.g. 0 = "on my way home")
};

enum RelayId : uint8_t { RELAY_GARAGE = 0, RELAY_DASHCAM = 1, kRelayCount = 2 };

enum BindingFlags : uint8_t {
  BF_NEUTRAL_ONLY = 1,  // only fires while the bike is in neutral
};

struct Action {
  ActionType type = ActionType::None;
  int16_t a = 0;
  int16_t b = 0;
  uint8_t flags = 0;
};

struct Binding {
  uint8_t input;
  uint8_t ctx;        // exact modifier mask
  GestureKind kind;   // Tap / Hold / LongHold (HoldRelease uses the Hold binding)
  uint8_t count;
  Action action;
};

constexpr int kMaxBindings = 96;

class BindingTable {
 public:
  void clear() { n_ = 0; }
  bool add(uint8_t input, uint8_t ctx, GestureKind kind, uint8_t count, const Action& a);
  // HoldRelease is looked up as the matching Hold (or LongHold if no Hold binding).
  const Binding* find(uint8_t input, uint8_t ctx, GestureKind kind, uint8_t count) const;
  int size() const { return n_; }
  const Binding& at(int i) const { return b_[i]; }

  // Highest Tap count / hold-after-taps used per input -> engine maxTaps.
  uint8_t maxTapsFor(uint8_t input) const;
  bool usesLongHold(uint8_t input) const;

  void loadDefaults();

 private:
  Binding b_[kMaxBindings];
  int n_ = 0;
};

// Default per-input timing profiles (levers, brake, aux buttons).
void applyDefaultTimings(GestureEngine& eng);

// Push derived maxTaps into an engine, leaving other timing fields as given.
void applyDerivedTimings(const BindingTable& bt, GestureEngine& eng);

}  // namespace lever
