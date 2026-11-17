#include "gesture.h"

namespace lever {

void GestureEngine::setTiming(uint8_t input, const InputTiming& t) {
  if (input < kMaxInputs) timing_[input] = t;
}

uint8_t GestureEngine::downMask() const {
  uint8_t m = 0;
  for (int i = 0; i < kMaxInputs; i++)
    if (s_[i].down) m |= (1u << i);
  return m;
}

void GestureEngine::emit(uint8_t input, GestureKind k, uint8_t count, uint8_t ctx, uint32_t t) {
  GestureEvent e{input, k, count, ctx, t};
  if (sink_) sink_(e, user_);
}

void GestureEngine::onInput(uint8_t i, bool pressed, uint32_t now) {
  if (i >= kMaxInputs) return;
  tick(now);  // flush any timeouts that elapsed before this edge
  S& s = s_[i];
  const InputTiming& tm = timing_[i];

  if (pressed) {
    if (s.down) return;  // duplicate edge
    s.down = true;

    if (s.st == St::Gap) {
      bool inWindow = (tm.windowMs == 0) || (now - s.tStart <= tm.windowMs);
      if (!inWindow) reset(s);  // too slow: restart the sequence from this press
    }

    if (s.st == St::Gap) {
      // continue the sequence
      s.st = St::Down;
      s.tDown = now;
    } else {
      // new sequence: classify by modifiers currently held
      reset(s);
      uint8_t ctx = 0;
      if (tm.useContext) {
        for (int j = 0; j < kMaxInputs; j++) {
          if (j == i || !s_[j].down || !timing_[j].canBeModifier) continue;
          ctx |= (1u << j);
          // the modifier's own pending tap/hold sequence is consumed
          if (s_[j].st == St::Down || s_[j].st == St::Gap) {
            s_[j].st = St::Dead;
            s_[j].taps = 0;
          }
        }
      }
      s.ctx = ctx;
      s.st = St::Down;
      s.tStart = now;
      s.tDown = now;
    }

    if (tm.fireOnPressAtMax && s.taps + 1 >= tm.maxTaps) {
      emit(i, GestureKind::Tap, s.taps + 1, s.ctx, now);
      s.st = St::Dead;  // swallow the rest of this press
      s.taps = 0;
    }
    return;
  }

  // release
  if (!s.down) return;
  s.down = false;
  switch (s.st) {
    case St::Down:
      s.taps++;
      s.tUp = now;
      if (s.taps >= tm.maxTaps) {
        emit(i, GestureKind::Tap, s.taps, s.ctx, now);
        reset(s);
      } else {
        s.st = St::Gap;
      }
      break;
    case St::Held:
      emit(i, GestureKind::HoldRelease, s.taps, s.ctx, now);
      reset(s);
      break;
    case St::Dead:
    case St::Idle:
    case St::Gap:
    default:
      reset(s);
      break;
  }
}

void GestureEngine::tick(uint32_t now) {
  for (uint8_t i = 0; i < kMaxInputs; i++) {
    S& s = s_[i];
    const InputTiming& tm = timing_[i];
    if (s.st == St::Down && s.down) {
      if (now - s.tDown >= tm.holdMs) {
        emit(i, GestureKind::Hold, s.taps, s.ctx, now);
        s.st = St::Held;
      }
    }
    if (s.st == St::Held && s.down && tm.longHoldMs && !s.longFired) {
      if (now - s.tDown >= tm.longHoldMs) {
        emit(i, GestureKind::LongHold, s.taps, s.ctx, now);
        s.longFired = true;
      }
    }
    if (s.st == St::Gap) {
      if (now - s.tUp >= tm.gapMs) {
        emit(i, GestureKind::Tap, s.taps, s.ctx, now);
        reset(s);
      }
    }
  }
}

}  // namespace lever
