#include <stdio.h>
#include <string.h>
#include <vector>
#include "../core/gesture.h"
#include "../core/bindings.h"
#include "../core/relay.h"
#include "../core/wled_cmd.h"
#include "../core/app.h"
#include <string>

using namespace lever;

static int g_fail = 0, g_checks = 0;
#define CHECK(c) do { g_checks++; if (!(c)) { g_fail++; printf("  FAIL %s:%d  %s\n", __FILE__, __LINE__, #c); } } while (0)
#define CHECK_EQ(a, b) do { g_checks++; long _a=(long)(a), _b=(long)(b); if (_a!=_b) { g_fail++; printf("  FAIL %s:%d  %s == %s  (%ld vs %ld)\n", __FILE__, __LINE__, #a, #b, _a, _b); } } while (0)

struct Rig {
  std::vector<GestureEvent> ev;
  GestureEngine eng;
  BindingTable bt;
  static void sink(const GestureEvent& e, void* u) { ((Rig*)u)->ev.push_back(e); }
  Rig() : eng(sink, this) {
    bt.loadDefaults();
    applyDefaultTimings(eng);
    applyDerivedTimings(bt, eng);
  }
  void p(uint8_t in, uint32_t t) { eng.onInput(in, true, t); }
  void r(uint8_t in, uint32_t t) { eng.onInput(in, false, t); }
  void adv(uint32_t t) { eng.tick(t); }
  void clear() { ev.clear(); }
};

static const uint8_t L = 1u << IN_LEFT;

static void test_single_tap() {
  printf("single tap (right lever)\n");
  Rig g;
  g.p(IN_RIGHT, 0); g.r(IN_RIGHT, 80);
  g.adv(200);
  CHECK_EQ(g.ev.size(), 0);           // still inside the multi-tap gap
  g.adv(330);
  CHECK_EQ(g.ev.size(), 1);
  CHECK(g.ev[0].kind == GestureKind::Tap);
  CHECK_EQ(g.ev[0].count, 1);
  CHECK_EQ(g.ev[0].ctx, 0);
  CHECK_EQ(g.ev[0].t, 330);           // 80 release + 250 gap
}

static void test_double_triple() {
  printf("double / triple tap (left lever)\n");
  Rig g;
  g.p(IN_LEFT, 0); g.r(IN_LEFT, 60); g.p(IN_LEFT, 150); g.r(IN_LEFT, 210);
  g.adv(500);
  CHECK_EQ(g.ev.size(), 1);
  CHECK(g.ev[0].kind == GestureKind::Tap);
  CHECK_EQ(g.ev[0].count, 2);
  g.clear();
  g.p(IN_RIGHT, 1000); g.r(IN_RIGHT, 1050);
  g.p(IN_RIGHT, 1120); g.r(IN_RIGHT, 1170);
  g.p(IN_RIGHT, 1240); g.r(IN_RIGHT, 1290);   // 3rd release fires immediately
  CHECK_EQ(g.ev.size(), 1);
  CHECK_EQ(g.ev[0].count, 3);
  CHECK_EQ(g.ev[0].t, 1290);
}

static void test_hold_and_release() {
  printf("hold + momentary release\n");
  Rig g;
  g.p(IN_RIGHT, 0);
  g.adv(349);
  CHECK_EQ(g.ev.size(), 0);
  g.adv(350);
  CHECK_EQ(g.ev.size(), 1);
  CHECK(g.ev[0].kind == GestureKind::Hold);
  CHECK_EQ(g.ev[0].count, 0);
  g.r(IN_RIGHT, 900);
  CHECK_EQ(g.ev.size(), 2);
  CHECK(g.ev[1].kind == GestureKind::HoldRelease);
  CHECK_EQ(g.ev[1].count, 0);
  g.adv(5000);
  CHECK_EQ(g.ev.size(), 2);           // nothing lingering
}

static void test_tap_hold_garage() {
  printf("tap-hold (garage gesture)\n");
  Rig g;
  g.p(IN_RIGHT, 0); g.r(IN_RIGHT, 80);
  g.p(IN_RIGHT, 200);
  g.adv(549);
  CHECK_EQ(g.ev.size(), 0);
  g.adv(550);
  CHECK_EQ(g.ev.size(), 1);
  CHECK(g.ev[0].kind == GestureKind::Hold);
  CHECK_EQ(g.ev[0].count, 1);          // one tap before the hold
  const Binding* b = g.bt.find(g.ev[0].input, g.ev[0].ctx, g.ev[0].kind, g.ev[0].count);
  CHECK(b && b->action.type == ActionType::RelayPulse && b->action.a == RELAY_GARAGE);
  g.r(IN_RIGHT, 800);
  CHECK(g.ev.back().kind == GestureKind::HoldRelease);
  CHECK_EQ(g.ev.back().count, 1);
  // a plain hold must NOT be the garage gesture
  Rig h;
  h.p(IN_RIGHT, 0); h.adv(400);
  const Binding* c = h.bt.find(h.ev[0].input, h.ev[0].ctx, h.ev[0].kind, h.ev[0].count);
  CHECK(c && c->action.type == ActionType::ZoneMomentary);
}

static void test_modifier_cancels_pending() {
  printf("modifier: left held, right tapped (before left's hold fires)\n");
  Rig g;
  g.p(IN_LEFT, 0);
  g.p(IN_RIGHT, 100); g.r(IN_RIGHT, 160);
  g.adv(500);
  g.r(IN_LEFT, 600);
  g.adv(2000);
  int taps = 0, lefts = 0;
  for (auto& e : g.ev) {
    if (e.input == IN_LEFT) lefts++;
    if (e.input == IN_RIGHT && e.kind == GestureKind::Tap) { taps++; CHECK_EQ(e.ctx, L); CHECK_EQ(e.count, 1); }
  }
  CHECK_EQ(taps, 1);
  CHECK_EQ(lefts, 0);                  // left lever's own tap/hold was consumed
}

static void test_modifier_after_hold_fired() {
  printf("modifier: left hold already fired, then right tap\n");
  Rig g;
  g.p(IN_LEFT, 0);
  g.adv(400);                          // left Hold fires (underglow on)
  g.p(IN_RIGHT, 500); g.r(IN_RIGHT, 560);
  g.adv(900);
  g.r(IN_LEFT, 1000);
  CHECK(g.ev.size() == 3);
  CHECK(g.ev[0].input == IN_LEFT && g.ev[0].kind == GestureKind::Hold);
  CHECK(g.ev[1].input == IN_RIGHT && g.ev[1].kind == GestureKind::Tap && g.ev[1].ctx == L);
  CHECK(g.ev[2].input == IN_LEFT && g.ev[2].kind == GestureKind::HoldRelease);
}

static void test_chord_tap_hold_and_menu() {
  printf("chord: left held + right tap-hold, and right long-hold -> menu\n");
  Rig g;
  g.p(IN_LEFT, 0);
  g.p(IN_RIGHT, 100); g.r(IN_RIGHT, 150);
  g.p(IN_RIGHT, 220);
  g.adv(600);
  CHECK(g.ev.size() == 1 && g.ev[0].kind == GestureKind::Hold && g.ev[0].count == 1 && g.ev[0].ctx == L);
  const Binding* b = g.bt.find(g.ev[0].input, g.ev[0].ctx, g.ev[0].kind, g.ev[0].count);
  CHECK(b && b->action.type == ActionType::BrightnessRamp);
  g.r(IN_RIGHT, 700); g.r(IN_LEFT, 750);

  Rig m;                               // menu entry: hold both
  m.p(IN_LEFT, 0); m.p(IN_RIGHT, 100);
  m.adv(450);
  CHECK(m.ev.size() == 1 && m.ev[0].kind == GestureKind::Hold && m.ev[0].count == 0);
  m.adv(1599);
  CHECK_EQ(m.ev.size(), 1);
  m.adv(1600);
  CHECK(m.ev.size() == 2 && m.ev[1].kind == GestureKind::LongHold && m.ev[1].ctx == L);
  const Binding* mb = m.bt.find(IN_RIGHT, L, GestureKind::LongHold, 0);
  CHECK(mb && mb->action.type == ActionType::MenuEnter && (mb->action.flags & BF_NEUTRAL_ONLY));
  m.r(IN_RIGHT, 2000);
  CHECK(m.ev.back().kind == GestureKind::HoldRelease);
}

static void test_brake_three_pulls() {
  printf("brake: three quick pulls -> dashcam\n");
  Rig g;
  g.p(IN_BRAKE, 0); g.r(IN_BRAKE, 80);
  g.p(IN_BRAKE, 250); g.r(IN_BRAKE, 330);
  g.p(IN_BRAKE, 500);                  // fires on the third pull itself
  CHECK_EQ(g.ev.size(), 1);
  CHECK(g.ev[0].kind == GestureKind::Tap && g.ev[0].count == 3 && g.ev[0].input == IN_BRAKE);
  const Binding* b = g.bt.find(IN_BRAKE, 0, GestureKind::Tap, 3);
  CHECK(b && b->action.type == ActionType::RelayPulse && b->action.a == RELAY_DASHCAM);
  g.r(IN_BRAKE, 560);
  g.adv(5000);
  CHECK_EQ(g.ev.size(), 1);            // release and timeout add nothing

  Rig two;                             // only two pulls: no trigger
  two.p(IN_BRAKE, 0); two.r(IN_BRAKE, 80); two.p(IN_BRAKE, 250); two.r(IN_BRAKE, 330);
  two.adv(2000);
  CHECK_EQ(two.ev.size(), 1);
  CHECK_EQ(two.ev[0].count, 2);
  CHECK(two.bt.find(IN_BRAKE, 0, GestureKind::Tap, 2) == nullptr);

  Rig slow;                            // gaps ok but sequence exceeds the 1.5 s window
  slow.p(IN_BRAKE, 0); slow.r(IN_BRAKE, 400);
  slow.p(IN_BRAKE, 990); slow.r(IN_BRAKE, 1390);
  slow.p(IN_BRAKE, 1980);              // gaps ok (590 < 600) but 1980 ms > 1500 ms window
  CHECK_EQ(slow.ev.size(), 0);
  slow.r(IN_BRAKE, 2030); slow.adv(5000);
  for (auto& e : slow.ev) CHECK(!(e.kind == GestureKind::Tap && e.count == 3));
}

static void test_brake_ignores_levers() {
  printf("brake: unaffected by held levers, doesn't cancel them\n");
  Rig g;
  g.p(IN_LEFT, 0);
  g.p(IN_BRAKE, 50); g.r(IN_BRAKE, 90);
  g.p(IN_BRAKE, 150); g.r(IN_BRAKE, 190);
  g.p(IN_BRAKE, 250);
  CHECK(g.ev.size() == 1 && g.ev[0].input == IN_BRAKE && g.ev[0].ctx == 0);
  g.adv(400);                          // left hold still fires
  CHECK(g.ev.back().input == IN_LEFT && g.ev.back().kind == GestureKind::Hold);
}

static void test_hard_braking_no_gesture() {
  printf("brake: sustained pull is not a gesture\n");
  Rig g;
  g.p(IN_BRAKE, 0); g.adv(1900);
  CHECK_EQ(g.ev.size(), 0);
  g.r(IN_BRAKE, 1950);
  g.adv(5000);
  CHECK(g.ev.size() <= 1);             // a single tap(1) at most; never a 3-pull
  for (auto& e : g.ev) CHECK(e.count != 3);
}

static void test_relay() {
  printf("relay: pulse, lockout, max-on, disabled\n");
  RelayBank rb;
  RelayConfig c; c.pulseMs = 400; c.lockoutMs = 2000; c.maxOnMs = 3000;
  rb.configure(RELAY_GARAGE, c);
  CHECK(rb.pulse(RELAY_GARAGE, 1000));
  CHECK(rb.level(RELAY_GARAGE));
  CHECK(!rb.pulse(RELAY_GARAGE, 1100));       // already on
  rb.tick(1399); CHECK(rb.level(RELAY_GARAGE));
  rb.tick(1400); CHECK(!rb.level(RELAY_GARAGE));
  CHECK(!rb.pulse(RELAY_GARAGE, 2000));       // lockout
  CHECK(!rb.pulse(RELAY_GARAGE, 3399));
  CHECK(rb.pulse(RELAY_GARAGE, 3400));
  rb.tick(3800); CHECK(!rb.level(RELAY_GARAGE));
  RelayConfig big; big.pulseMs = 60000; big.maxOnMs = 3000; big.lockoutMs = 0;
  rb.configure(RELAY_DASHCAM, big);
  CHECK(rb.pulse(RELAY_DASHCAM, 10000));
  rb.tick(12999); CHECK(rb.level(RELAY_DASHCAM));
  rb.tick(13000); CHECK(!rb.level(RELAY_DASHCAM));  // clamped to maxOnMs
  RelayConfig off; off.enabled = false;
  rb.configure(RELAY_GARAGE, off);
  CHECK(!rb.pulse(RELAY_GARAGE, 99999));
  // millisecond counter wrap
  RelayBank w; w.configure(0, c);
  CHECK(w.pulse(0, 0xFFFFFF00u));
  w.tick(0xFFFFFF00u + 399); CHECK(w.level(0));
  w.tick(0xFFFFFF00u + 400); CHECK(!w.level(0));
}

static void test_bindings() {
  printf("bindings: lookup, derived timings\n");
  BindingTable bt; bt.loadDefaults();
  CHECK(bt.size() > 10);
  CHECK_EQ(bt.maxTapsFor(IN_BRAKE), 3);
  CHECK_EQ(bt.maxTapsFor(IN_AUX1), 1);       // no bindings -> immediate taps
  CHECK(bt.usesLongHold(IN_RIGHT));
  CHECK(!bt.usesLongHold(IN_LEFT));
  const Binding* h = bt.find(IN_RIGHT, 0, GestureKind::HoldRelease, 0);
  CHECK(h && h->action.type == ActionType::ZoneMomentary);
  CHECK(bt.find(IN_RIGHT, 0, GestureKind::Tap, 2) == nullptr);
  Action a; a.type = ActionType::PresetSet; a.a = 5;
  CHECK(bt.add(IN_AUX1, 0, GestureKind::Tap, 1, a));
  int n = bt.size();
  a.a = 7;
  CHECK(bt.add(IN_AUX1, 0, GestureKind::Tap, 1, a));   // replaces
  CHECK_EQ(bt.size(), n);
  CHECK_EQ(bt.find(IN_AUX1, 0, GestureKind::Tap, 1)->action.a, 7);
}

static void test_wled() {
  printf("wled command strings\n");
  char b[160];
  WledZones z; z.underglowSeg = 0; z.bodySeg = 1;
  CHECK(wledSetZoneOn(b, sizeof b, z, 3, true) > 0);
  CHECK(strcmp(b, "{\"on\":true,\"tt\":0,\"seg\":[{\"id\":0,\"on\":true},{\"id\":1,\"on\":true}]}") == 0);
  CHECK(wledSetZoneOn(b, sizeof b, z, 1, false) > 0);
  CHECK(strcmp(b, "{\"tt\":0,\"seg\":[{\"id\":0,\"on\":false}]}") == 0);
  CHECK(wledSetZoneColour(b, sizeof b, z, 2, 255, 128, 0) > 0);
  CHECK(strcmp(b, "{\"tt\":0,\"seg\":[{\"id\":1,\"col\":[[255,128,0]]}]}") == 0);
  CHECK(wledSetBrightness(b, sizeof b, 96) > 0 && strcmp(b, "{\"bri\":96,\"tt\":0}") == 0);
  CHECK(wledSetPreset(b, sizeof b, 4) > 0 && strcmp(b, "{\"ps\":4}") == 0);
  CHECK(wledRequestState(b, sizeof b) > 0 && strcmp(b, "{\"v\":true}") == 0);
  CHECK(wledFlashOn(b, sizeof b, z, 3) > 0 && strstr(b, "255,255,255"));
  char tiny[10];
  CHECK_EQ(wledSetZoneOn(tiny, sizeof tiny, z, 3, true), -1);   // overflow detected
  char f[64];
  CHECK_EQ(wledFrameForUart(f, sizeof f, "{\"ps\":4}"), 9);
  CHECK(f[8] == '\n');
  uint8_t r, g, bl;
  hsvToRgb(0, 255, 255, &r, &g, &bl);   CHECK(r == 255 && g < 8 && bl == 0);
  hsvToRgb(85, 255, 255, &r, &g, &bl);  CHECK(g > 240 && r < 10);
  hsvToRgb(0, 0, 200, &r, &g, &bl);     CHECK(r == 200 && g == 200 && bl == 200);
}


// ---- application layer -------------------------------------------------
struct MockTx : Transport {
  std::vector<std::string> out;
  void send(const char* j) override { out.push_back(j); }
  bool has(const char* s) const { for (auto& o : out) if (o.find(s) != std::string::npos) return true; return false; }
};

struct AppRig {
  MockTx tx; RelayBank relays; App app; Rig rig;
  int meshMsgs = 0, menus = 0;
  static void sink(const GestureEvent& e, void* u) { AppRig* s = (AppRig*)u; s->app.onGesture(e, s->rig.bt, e.t); }
  static void mesh(int, void* u) { ((AppRig*)u)->meshMsgs++; }
  static void menu(void* u) { ((AppRig*)u)->menus++; }
  GestureEngine eng;
  AppRig() : app(&tx, &relays), eng(sink, this) {
    applyDefaultTimings(eng);
    applyDerivedTimings(rig.bt, eng);
    app.setMeshCb(mesh, this); app.setMenuCb(menu, this);
    RelayConfig c; relays.configure(RELAY_GARAGE, c); relays.configure(RELAY_DASHCAM, c);
  }
  void p(uint8_t i, uint32_t t) { eng.onInput(i, true, t); app.tick(t); relays.tick(t); }
  void r(uint8_t i, uint32_t t) { eng.onInput(i, false, t); app.tick(t); relays.tick(t); }
  void adv(uint32_t t) { eng.tick(t); app.tick(t); relays.tick(t); }
};

static void test_app_lights() {
  printf("app: tap toggles, hold is momentary, previous state restored\n");
  AppRig a;
  a.p(IN_RIGHT, 0); a.r(IN_RIGHT, 60); a.adv(400);        // tap -> all on
  CHECK(a.app.light.on[0] && a.app.light.on[1]);
  CHECK(a.tx.has("\"on\":true"));
  a.p(IN_RIGHT, 1000); a.r(IN_RIGHT, 1060); a.adv(1400);  // tap -> all off
  CHECK(!a.app.light.on[0] && !a.app.light.on[1]);
  a.tx.out.clear();
  a.p(IN_RIGHT, 2000); a.adv(2400);                        // hold -> on while held
  CHECK(a.app.light.on[0] && a.app.light.on[1]);
  a.r(IN_RIGHT, 3000);                                     // release -> off again
  CHECK(!a.app.light.on[0] && !a.app.light.on[1]);
  CHECK_EQ(a.tx.out.size(), 3);                            // on(all) + off(under) + off(body)
  // if lights were already on, a hold + release leaves them on
  a.p(IN_RIGHT, 4000); a.r(IN_RIGHT, 4060); a.adv(4400);
  CHECK(a.app.light.on[0]);
  a.p(IN_RIGHT, 5000); a.adv(5400); a.r(IN_RIGHT, 6000);
  CHECK(a.app.light.on[0] && a.app.light.on[1]);
  // left lever controls only the underglow
  AppRig b;
  b.p(IN_LEFT, 0); b.r(IN_LEFT, 60); b.adv(400);
  CHECK(b.app.light.on[0] && !b.app.light.on[1]);
}

static void test_app_garage() {
  printf("app: garage = right tap-hold only\n");
  AppRig a;
  a.p(IN_RIGHT, 0); a.adv(500); a.r(IN_RIGHT, 900);        // plain hold: no relay
  CHECK(!a.relays.level(RELAY_GARAGE));
  a.adv(10000);
  a.p(IN_RIGHT, 20000); a.r(IN_RIGHT, 20060);
  a.p(IN_RIGHT, 20150); a.adv(20500);                      // tap-hold
  CHECK(a.relays.level(RELAY_GARAGE));
  a.adv(20600);
  CHECK(a.relays.level(RELAY_GARAGE));
  a.r(IN_RIGHT, 20700);                                    // releasing does not shorten/extend it
  a.adv(20950 + 1);
  CHECK(!a.relays.level(RELAY_GARAGE));
  // a second attempt inside the lockout is ignored
  a.p(IN_RIGHT, 21000); a.r(IN_RIGHT, 21060);
  a.p(IN_RIGHT, 21150); a.adv(21500);
  CHECK(!a.relays.level(RELAY_GARAGE));
}

static void test_app_brake_dashcam() {
  printf("app: brake x3 -> dashcam relay\n");
  AppRig a;
  a.p(IN_BRAKE, 0); a.r(IN_BRAKE, 70); a.p(IN_BRAKE, 200); a.r(IN_BRAKE, 270);
  CHECK(!a.relays.level(RELAY_DASHCAM));
  a.p(IN_BRAKE, 400);
  CHECK(a.relays.level(RELAY_DASHCAM));
  CHECK(!a.relays.level(RELAY_GARAGE));
  a.r(IN_BRAKE, 470);
  a.adv(900);
  CHECK(!a.relays.level(RELAY_DASHCAM));
}

static void test_app_colour_favourites() {
  printf("app: chords change colour, favourites save/recall, neutral gating\n");
  AppRig a;
  a.app.light.on[0] = a.app.light.on[1] = true;
  a.p(IN_LEFT, 0); a.p(IN_RIGHT, 100); a.r(IN_RIGHT, 150); a.adv(500);   // L held + R tap -> colour +
  a.r(IN_LEFT, 600);
  CHECK_EQ(a.app.light.hue, 16);
  CHECK(a.tx.has("\"col\""));
  // triple tap while L held -> save favourite, but only in neutral
  a.tx.out.clear();
  uint32_t t = 2000;
  auto triple = [&]() {
    a.p(IN_LEFT, t);
    for (int i = 0; i < 3; i++) { a.p(IN_RIGHT, t + 50 + i * 100); a.r(IN_RIGHT, t + 90 + i * 100); }
    a.r(IN_LEFT, t + 500); t += 3000;
  };
  a.app.neutral = false; triple();
  CHECK(!a.app.fav[0].used);                               // refused while riding
  a.app.neutral = true; triple();
  CHECK(a.app.fav[0].used && a.app.fav[0].hue == 16);
  CHECK(a.tx.has("255,255,255"));                          // confirmation blink
  // change colour then recall
  a.app.light.hue = 99;
  Action rec; rec.type = ActionType::FavouriteRecall; rec.a = 0;
  a.rig.bt.add(IN_AUX1, 0, GestureKind::Tap, 1, rec);
  applyDerivedTimings(a.rig.bt, a.eng);
  a.p(IN_AUX1, t); a.r(IN_AUX1, t + 50);
  CHECK_EQ(a.app.light.hue, 16);
}

static void test_app_flash_restore() {
  printf("app: left tap-hold flash, then state restored\n");
  AppRig a;
  a.app.light.on[0] = true; a.app.light.on[1] = false; a.app.light.hue = 40; a.app.light.bri = 77;
  a.p(IN_LEFT, 0); a.r(IN_LEFT, 60); a.p(IN_LEFT, 150); a.adv(550);   // tap-hold
  CHECK(a.tx.has("255,255,255") && a.tx.has("\"bri\":255"));
  a.tx.out.clear();
  a.r(IN_LEFT, 900);
  CHECK(a.tx.has("\"bri\":77"));                         // brightness restored
  CHECK(a.app.light.on[0] && !a.app.light.on[1]);
}

static void test_app_menu_and_ramp() {
  printf("app: menu entry only in neutral; brightness ramp while held\n");
  AppRig a;
  a.p(IN_LEFT, 0); a.p(IN_RIGHT, 100); a.adv(1700);
  CHECK_EQ(a.menus, 0);                                    // not in neutral
  a.r(IN_RIGHT, 1800); a.r(IN_LEFT, 1850);
  AppRig b; b.app.neutral = true;
  b.p(IN_LEFT, 0); b.p(IN_RIGHT, 100); b.adv(1700);
  CHECK_EQ(b.menus, 1);
  b.r(IN_RIGHT, 1800); b.r(IN_LEFT, 1850);
  // ramp: L held, R tap-hold
  AppRig c; c.app.light.bri = 100;
  c.p(IN_LEFT, 0); c.p(IN_RIGHT, 100); c.r(IN_RIGHT, 150); c.p(IN_RIGHT, 220);
  for (uint32_t t = 220; t < 1000; t += 20) c.adv(t);
  CHECK(c.app.light.bri > 100);
  c.r(IN_RIGHT, 1000);
  uint8_t held = c.app.light.bri;
  for (uint32_t t = 1000; t < 1500; t += 20) c.adv(t);
  CHECK_EQ(c.app.light.bri, held);                         // ramp stopped on release
}

// Randomised stress: arbitrary press/release streams must never wedge the engine:
// every Hold gets exactly one HoldRelease, and once all buttons are up and time
// advances nothing is left pending.
static void test_fuzz() {
  printf("fuzz: random event streams\n");
  uint32_t seed = 12345;
  auto rnd = [&]() { seed = seed * 1664525u + 1013904223u; return seed >> 8; };
  for (int run = 0; run < 3000; run++) {
    Rig g;
    uint32_t t = 0;
    bool down[kMaxInputs] = {false};
    int steps = 5 + rnd() % 40;
    for (int s = 0; s < steps; s++) {
      t += rnd() % 600;
      uint8_t in = rnd() % 6;
      if (rnd() % 5 == 0) { g.adv(t); continue; }
      down[in] = !down[in];
      g.eng.onInput(in, down[in], t);
    }
    for (int i = 0; i < 6; i++) if (down[i]) { t += rnd() % 300; g.eng.onInput(i, false, t); down[i] = false; }
    size_t before = g.ev.size();
    g.adv(t + 100000);
    int holds[kMaxInputs] = {0}, rels[kMaxInputs] = {0};
    for (auto& e : g.ev) {
      if (e.kind == GestureKind::Hold) holds[e.input]++;
      if (e.kind == GestureKind::HoldRelease) rels[e.input]++;
      CHECK(e.count <= 3 || e.kind != GestureKind::Tap);
    }
    for (int i = 0; i < 6; i++) CHECK_EQ(holds[i], rels[i]);
    size_t after = g.ev.size();
    (void)before; (void)after;
    g.adv(t + 400000);
    CHECK_EQ(g.ev.size(), after);      // quiescent
    for (int i = 0; i < 6; i++) CHECK(!g.eng.isDown(i));
  }
}

int main() {
  test_single_tap();
  test_double_triple();
  test_hold_and_release();
  test_tap_hold_garage();
  test_modifier_cancels_pending();
  test_modifier_after_hold_fired();
  test_chord_tap_hold_and_menu();
  test_brake_three_pulls();
  test_brake_ignores_levers();
  test_hard_braking_no_gesture();
  test_relay();
  test_bindings();
  test_wled();
  test_app_lights();
  test_app_garage();
  test_app_brake_dashcam();
  test_app_colour_favourites();
  test_app_flash_restore();
  test_app_menu_and_ramp();
  test_fuzz();
  printf("\n%d checks, %d failed\n", g_checks, g_fail);
  return g_fail ? 1 : 0;
}
