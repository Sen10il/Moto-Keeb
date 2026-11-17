#include "bindings.h"

namespace lever {

bool BindingTable::add(uint8_t input, uint8_t ctx, GestureKind kind, uint8_t count, const Action& a) {
  // replace an existing binding with the same key
  for (int i = 0; i < n_; i++) {
    if (b_[i].input == input && b_[i].ctx == ctx && b_[i].kind == kind && b_[i].count == count) {
      b_[i].action = a;
      return true;
    }
  }
  if (n_ >= kMaxBindings) return false;
  b_[n_++] = Binding{input, ctx, kind, count, a};
  return true;
}

const Binding* BindingTable::find(uint8_t input, uint8_t ctx, GestureKind kind, uint8_t count) const {
  if (kind == GestureKind::HoldRelease) {
    const Binding* h = find(input, ctx, GestureKind::Hold, count);
    return h ? h : find(input, ctx, GestureKind::LongHold, count);
  }
  for (int i = 0; i < n_; i++)
    if (b_[i].input == input && b_[i].ctx == ctx && b_[i].kind == kind && b_[i].count == count)
      return &b_[i];
  return nullptr;
}

uint8_t BindingTable::maxTapsFor(uint8_t input) const {
  uint8_t m = 1;
  for (int i = 0; i < n_; i++) {
    if (b_[i].input != input) continue;
    uint8_t need = (b_[i].kind == GestureKind::Tap) ? b_[i].count : (uint8_t)(b_[i].count + 1);
    if (need > m) m = need;
  }
  return m;
}

bool BindingTable::usesLongHold(uint8_t input) const {
  for (int i = 0; i < n_; i++)
    if (b_[i].input == input && b_[i].kind == GestureKind::LongHold) return true;
  return false;
}

void applyDerivedTimings(const BindingTable& bt, GestureEngine& eng) {
  for (uint8_t i = 0; i < kMaxInputs; i++) {
    InputTiming t = eng.timing(i);
    t.maxTaps = bt.maxTapsFor(i);
    if (!bt.usesLongHold(i)) t.longHoldMs = 0;
    eng.setTiming(i, t);
  }
}

void applyDefaultTimings(GestureEngine& eng) {
  InputTiming lever;
  lever.holdMs = 350; lever.longHoldMs = 1500; lever.gapMs = 250;
  eng.setTiming(IN_LEFT, lever);
  eng.setTiming(IN_RIGHT, lever);

  InputTiming brake;                 // brake lever: pulses, not gestures
  brake.holdMs = 2000;               // hard sustained braking is not a gesture
  brake.gapMs = 600;                 // max gap between pulses
  brake.windowMs = 1500;             // all pulses inside this window
  brake.fireOnPressAtMax = true;     // trigger on the 3rd pull itself
  brake.useContext = false;
  brake.canBeModifier = false;
  eng.setTiming(IN_BRAKE, brake);

  InputTiming aux = lever;           // spare buttons behave like levers
  aux.canBeModifier = false;
  eng.setTiming(IN_AUX1, aux);
  eng.setTiming(IN_AUX2, aux);
  eng.setTiming(IN_AUX3, aux);
}

static Action act(ActionType t, int16_t a = 0, int16_t b = 0, uint8_t f = 0) {
  Action x;
  x.type = t; x.a = a; x.b = b; x.flags = f;
  return x;
}

void BindingTable::loadDefaults() {
  clear();
  const uint8_t L = 1u << IN_LEFT, R = 1u << IN_RIGHT;
  const uint8_t N = BF_NEUTRAL_ONLY;

  // Right lever: all lights; tap-hold = garage door
  add(IN_RIGHT, 0, GestureKind::Tap, 1, act(ActionType::ZoneToggle, ZONE_ALL));
  add(IN_RIGHT, 0, GestureKind::Hold, 0, act(ActionType::ZoneMomentary, ZONE_ALL));
  add(IN_RIGHT, 0, GestureKind::Hold, 1, act(ActionType::RelayPulse, RELAY_GARAGE));

  // Left lever: underglow; tap-hold = flash-to-pass (all lights, white)
  add(IN_LEFT, 0, GestureKind::Tap, 1, act(ActionType::ZoneToggle, ZONE_UNDERGLOW));
  add(IN_LEFT, 0, GestureKind::Hold, 0, act(ActionType::ZoneMomentary, ZONE_UNDERGLOW));
  add(IN_LEFT, 0, GestureKind::Tap, 2, act(ActionType::PresetStep, +1));
  add(IN_LEFT, 0, GestureKind::Hold, 1, act(ActionType::FlashMomentary, ZONE_ALL));

  // Left held + right gestures: colour / favourites / brightness / menu
  add(IN_RIGHT, L, GestureKind::Tap, 1, act(ActionType::ColourStep, +1));
  add(IN_RIGHT, L, GestureKind::Tap, 2, act(ActionType::ColourStep, -1));
  add(IN_RIGHT, L, GestureKind::Tap, 3, act(ActionType::FavouriteSave, -1, 0, N));
  add(IN_RIGHT, L, GestureKind::Hold, 1, act(ActionType::BrightnessRamp, +1));
  add(IN_RIGHT, L, GestureKind::LongHold, 0, act(ActionType::MenuEnter, 0, 0, N));

  // Right held + left gestures: presets / effects / favourites
  add(IN_LEFT, R, GestureKind::Tap, 1, act(ActionType::PresetStep, +1));
  add(IN_LEFT, R, GestureKind::Tap, 2, act(ActionType::PresetStep, -1));
  add(IN_LEFT, R, GestureKind::Tap, 3, act(ActionType::EffectStep, +1));
  add(IN_LEFT, R, GestureKind::Hold, 1, act(ActionType::BrightnessRamp, -1));

  // Brake lever: three quick pulls -> dashcam emergency recording
  add(IN_BRAKE, 0, GestureKind::Tap, 3, act(ActionType::RelayPulse, RELAY_DASHCAM));
}

}  // namespace lever
