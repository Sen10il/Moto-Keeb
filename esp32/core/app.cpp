#include "app.h"

namespace lever {

void App::setOn(uint8_t mask, bool on) {
  if (mask & 1) light.on[0] = on;
  if (mask & 2) light.on[1] = on;
}

void App::sendZoneOn(uint8_t mask, bool on) {
  char b[160];
  if (wledSetZoneOn(b, sizeof b, cfg.zones, mask, on) > 0) tx_->send(b);
}

void App::sendColour() {
  uint8_t r, g, bl;
  hsvToRgb(light.hue, light.sat, 255, &r, &g, &bl);
  char b[160];
  if (wledSetZoneColour(b, sizeof b, cfg.zones, ZONE_ALL, r, g, bl) > 0) tx_->send(b);
  if (wledSetBrightness(b, sizeof b, light.bri) > 0) tx_->send(b);
}

// Re-assert everything the flash overrode: colour, brightness, effect, on/off per zone.
void App::sendRestore() {
  char b[160];
  sendColour();
  if (wledSetZoneEffect(b, sizeof b, cfg.zones, ZONE_ALL, light.fx) > 0) tx_->send(b);
  sendZoneOn(ZONE_UNDERGLOW, light.on[0]);
  sendZoneOn(ZONE_BODY, light.on[1]);
}

void App::onGesture(const GestureEvent& e, const BindingTable& bt, uint32_t now) {
  if (e.kind == GestureKind::HoldRelease) {
    // release whichever Hold / LongHold bindings were active for this sequence
    const Binding* h = bt.find(e.input, e.ctx, GestureKind::Hold, e.count);
    const Binding* l = bt.find(e.input, e.ctx, GestureKind::LongHold, e.count);
    if (h) run(h->action, true, now, e.input);
    if (l) run(l->action, true, now, e.input);
    return;
  }
  const Binding* b = bt.find(e.input, e.ctx, e.kind, e.count);
  if (!b) return;
  if ((b->action.flags & BF_NEUTRAL_ONLY) && !neutral) return;
  run(b->action, false, now, e.input);
}

void App::run(const Action& a, bool release, uint32_t now, uint8_t in) {
  char b[160];
  switch (a.type) {
    case ActionType::None:
      break;

    case ActionType::ZoneToggle:
      if (release) break;
      {
        uint8_t m = (uint8_t)a.a;
        bool allOn = (onMask() & m) == m;
        setOn(m, !allOn);
        sendZoneOn(m, !allOn);
      }
      break;

    case ActionType::ZoneMomentary: {
      uint8_t m = (uint8_t)a.a;
      if (!release) {
        savedOn_[in] = onMask();
        momentary_[in] = true;
        setOn(m, true);
        sendZoneOn(m, true);
      } else if (momentary_[in]) {
        momentary_[in] = false;
        uint8_t was = savedOn_[in];
        for (uint8_t z = 1; z <= 2; z <<= 1) {
          if (!(m & z)) continue;
          bool wasOn = was & z;
          setOn(z, wasOn);
          sendZoneOn(z, wasOn);
        }
      }
      break;
    }

    case ActionType::FlashMomentary: {
      uint8_t m = (uint8_t)a.a;
      if (!release) {
        savedFlash_[in] = onMask();
        flashing_[in] = true;
        if (wledFlashOn(b, sizeof b, cfg.zones, m) > 0) tx_->send(b);
      } else if (flashing_[in]) {
        flashing_[in] = false;
        // lights return to whatever state they had before the flash
        light.on[0] = savedFlash_[in] & 1;
        light.on[1] = (savedFlash_[in] >> 1) & 1;
        sendRestore();
      }
      break;
    }

    case ActionType::ColourStep:
      if (release) break;
      light.hue = (uint8_t)(light.hue + a.a * cfg.colourStep);
      sendColour();
      break;

    case ActionType::BrightnessRamp:
      if (!release) { ramp_ = a.a >= 0 ? 1 : -1; nextRamp_ = now; }
      else ramp_ = 0;
      break;

    case ActionType::PresetStep:
      if (release) break;
      {
        int p = (int)light.preset + (a.a >= 0 ? 1 : -1);
        if (p > cfg.presetCount) p = 1;
        if (p < 1) p = cfg.presetCount;
        light.preset = (uint8_t)p;
        if (wledSetPreset(b, sizeof b, light.preset) > 0) tx_->send(b);
      }
      break;

    case ActionType::PresetSet:
      if (release) break;
      light.preset = (uint8_t)a.a;
      if (wledSetPreset(b, sizeof b, light.preset) > 0) tx_->send(b);
      break;

    case ActionType::EffectStep:
      if (release) break;
      {
        int f = (int)light.fx + (a.a >= 0 ? 1 : -1);
        if (f >= cfg.effectCount) f = 0;
        if (f < 0) f = cfg.effectCount - 1;
        light.fx = (uint8_t)f;
        if (wledSetZoneEffect(b, sizeof b, cfg.zones, ZONE_ALL, light.fx) > 0) tx_->send(b);
      }
      break;

    case ActionType::FavouriteSave:
      if (release) break;
      {
        int slot = a.a;
        if (slot < 0) { slot = nextFavSave_; nextFavSave_ = (nextFavSave_ + 1) % kFavSlots; }
        if (slot >= kFavSlots) break;
        fav[slot] = Favourite{true, light.hue, light.sat, light.bri, light.fx};
        // visible confirmation: quick white blink on the zones that are lit
        if (onMask() && wledFlashOn(b, sizeof b, cfg.zones, onMask()) > 0) { tx_->send(b); sendRestore(); }
      }
      break;

    case ActionType::FavouriteRecall:
      if (release) break;
      {
        int slot = a.a;
        if (slot < 0) {
          for (int i = 0; i < kFavSlots; i++) {
            int c = (nextFavRecall_ + i) % kFavSlots;
            if (fav[c].used) { slot = c; nextFavRecall_ = (c + 1) % kFavSlots; break; }
          }
        }
        if (slot < 0 || slot >= kFavSlots || !fav[slot].used) break;
        light.hue = fav[slot].hue; light.sat = fav[slot].sat;
        light.bri = fav[slot].bri; light.fx = fav[slot].fx;
        sendRestore();
      }
      break;

    case ActionType::RelayPulse:
      if (release) break;
      relays_->pulse((uint8_t)a.a, now);
      break;

    case ActionType::MenuEnter:
      if (!release && menuCb_) menuCb_(menuUser_);
      break;

    case ActionType::MeshStatus:
      if (!release && meshCb_) meshCb_(a.a, meshUser_);
      break;
  }
}

void App::tick(uint32_t now) {
  if (ramp_ != 0 && (int32_t)(now - nextRamp_) >= 0) {
    nextRamp_ = now + cfg.rampIntervalMs;
    int v = (int)light.bri + ramp_ * cfg.brightStep;
    if (v > 255) v = 255;
    if (v < cfg.minBrightness) v = cfg.minBrightness;
    light.bri = (uint8_t)v;
    char b[160];
    if (wledSetBrightness(b, sizeof b, light.bri) > 0) tx_->send(b);
  }
}

}  // namespace lever
