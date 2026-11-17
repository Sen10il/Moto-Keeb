// QMK-inspired gesture engine: tap / multi-tap / hold / tap-hold / long-hold,
// with "modifier" context (another input held when a sequence starts).
// Portable C++ (no Arduino deps) so it can be unit-tested on a PC.
#pragma once
#include <stdint.h>

namespace lever {

constexpr int kMaxInputs = 8;

// Logical inputs. Bit (1 << id) is used in context masks.
enum InputId : uint8_t {
  IN_LEFT = 0,
  IN_RIGHT = 1,
  IN_BRAKE = 2,
  IN_AUX1 = 3,
  IN_AUX2 = 4,
  IN_AUX3 = 5,
};

enum class GestureKind : uint8_t {
  Tap,          // count = number of taps (1..maxTaps)
  Hold,         // count = taps before the hold (0 = plain hold, 1 = tap-hold, ...)
  LongHold,     // fires after longHoldMs, same count semantics as Hold
  HoldRelease,  // released after a Hold/LongHold fired; count as for Hold
};

struct GestureEvent {
  uint8_t input;
  GestureKind kind;
  uint8_t count;
  uint8_t ctx;  // mask of OTHER inputs that were held when the sequence began
  uint32_t t;   // ms timestamp the event was generated
};

struct InputTiming {
  uint16_t holdMs = 350;      // press longer than this is a Hold
  uint16_t longHoldMs = 0;    // 0 = no LongHold event
  uint16_t gapMs = 250;       // max release->next press gap inside one sequence
  uint8_t maxTaps = 1;        // Tap fires immediately at this count (derived from bindings)
  bool fireOnPressAtMax = false;  // fire the final Tap on the press, not the release
  uint16_t windowMs = 0;      // 0 = unlimited; else sequence must finish within this of its first press
  bool useContext = true;     // false: ctx always 0 and never cancels a modifier
  bool canBeModifier = true;  // may act as a modifier for other inputs
};

class GestureEngine {
 public:
  typedef void (*Sink)(const GestureEvent&, void*);
  GestureEngine(Sink sink, void* user) : sink_(sink), user_(user) {}

  void setTiming(uint8_t input, const InputTiming& t);
  const InputTiming& timing(uint8_t input) const { return timing_[input]; }

  // Feed debounced edges. Timestamps in ms; must be non-decreasing.
  void onInput(uint8_t input, bool pressed, uint32_t now);
  // Call regularly (every few ms) so timeouts fire.
  void tick(uint32_t now);

  bool isDown(uint8_t input) const { return s_[input].down; }
  uint8_t downMask() const;

 private:
  enum class St : uint8_t { Idle, Down, Gap, Held, Dead };
  struct S {
    St st = St::Idle;
    bool down = false;
    bool longFired = false;
    uint8_t taps = 0;
    uint8_t ctx = 0;
    uint32_t tDown = 0, tUp = 0, tStart = 0;
  };
  void emit(uint8_t input, GestureKind k, uint8_t count, uint8_t ctx, uint32_t t);
  void reset(S& s) { s.st = St::Idle; s.taps = 0; s.longFired = false; s.ctx = 0; }

  Sink sink_;
  void* user_;
  InputTiming timing_[kMaxInputs];
  S s_[kMaxInputs];
};

}  // namespace lever
