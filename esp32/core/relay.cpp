#include "relay.h"

namespace lever {

// wrap-safe "a is before b" for uint32 ms timestamps
static inline bool before(uint32_t a, uint32_t b) { return (int32_t)(a - b) < 0; }

RelayBank::RelayBank() {
  for (int i = 0; i < kRelayCount; i++) {
    on_[i] = false; offAt_[i] = 0; lockUntil_[i] = 0; everPulsed_[i] = false;
  }
}

void RelayBank::configure(uint8_t id, const RelayConfig& c) {
  if (id < kRelayCount) cfg_[id] = c;
}

bool RelayBank::pulse(uint8_t id, uint32_t now) {
  if (id >= kRelayCount) return false;
  const RelayConfig& c = cfg_[id];
  if (!c.enabled || on_[id]) return false;
  if (everPulsed_[id] && before(now, lockUntil_[id])) return false;
  uint32_t dur = c.pulseMs;
  if (dur > c.maxOnMs) dur = c.maxOnMs;
  if (dur == 0) return false;
  on_[id] = true;
  everPulsed_[id] = true;
  offAt_[id] = now + dur;
  lockUntil_[id] = now + dur + c.lockoutMs;
  return true;
}

void RelayBank::tick(uint32_t now) {
  for (int i = 0; i < kRelayCount; i++)
    if (on_[i] && !before(now, offAt_[i])) on_[i] = false;
}

void RelayBank::allOff() {
  for (int i = 0; i < kRelayCount; i++) on_[i] = false;
}

}  // namespace lever
