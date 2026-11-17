// Relay output safety logic: timed pulses, lockout, hard max-on, enable flag.
// Pure state machine: feed it time, read back the desired output level.
#pragma once
#include <stdint.h>
#include "bindings.h"

namespace lever {

struct RelayConfig {
  bool enabled = true;
  uint16_t pulseMs = 400;       // contact closure time
  uint16_t lockoutMs = 2000;    // min time after a pulse ends before another is accepted
  uint16_t maxOnMs = 3000;      // absolute ceiling regardless of pulseMs
};

class RelayBank {
 public:
  RelayBank();
  void configure(uint8_t id, const RelayConfig& c);
  const RelayConfig& config(uint8_t id) const { return cfg_[id]; }

  // true if a pulse was started
  bool pulse(uint8_t id, uint32_t now);
  void tick(uint32_t now);
  bool level(uint8_t id) const { return on_[id]; }
  void allOff();

 private:
  RelayConfig cfg_[kRelayCount];
  bool on_[kRelayCount];
  uint32_t offAt_[kRelayCount];
  uint32_t lockUntil_[kRelayCount];
  bool everPulsed_[kRelayCount];
};

}  // namespace lever
