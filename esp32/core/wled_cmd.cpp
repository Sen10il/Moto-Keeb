#include "wled_cmd.h"
#include <stdio.h>
#include <string.h>

namespace lever {

namespace {

// Appends formatted text; keeps track of remaining space. ok_ turns false on overflow.
struct Out {
  char* p; size_t n; size_t len; bool ok;
  Out(char* b, size_t cap) : p(b), n(cap), len(0), ok(cap > 0) { if (ok) p[0] = 0; }
  void put(const char* fmt, int a = 0, int b = 0, int c = 0) {
    if (!ok) return;
    int w = snprintf(p + len, n - len, fmt, a, b, c);
    if (w < 0 || (size_t)w >= n - len) { ok = false; return; }
    len += (size_t)w;
  }
  int result() const { return ok ? (int)len : -1; }
};

// "seg":[{"id":0,<body>},{"id":1,<body>}] for the zones in the mask
template <typename F>
void segList(Out& o, const WledZones& z, uint8_t mask, F body) {
  o.put("\"seg\":[");
  bool first = true;
  const uint8_t ids[2] = {z.underglowSeg, z.bodySeg};
  for (int i = 0; i < 2; i++) {
    if (!(mask & (1u << i))) continue;
    if (!first) o.put(",");
    first = false;
    o.put("{\"id\":%d,", ids[i]);
    body(o);
    o.put("}");
  }
  o.put("]");
}

}  // namespace

int wledSetZoneOn(char* buf, size_t n, const WledZones& z, uint8_t mask, bool on) {
  Out o(buf, n);
  o.put("{");
  if (on) o.put("\"on\":true,");  // make sure the master is on too
  o.put("\"tt\":0,");
  segList(o, z, mask, [&](Out& x) { x.put(on ? "\"on\":true" : "\"on\":false"); });
  o.put("}");
  return o.result();
}

int wledSetZoneColour(char* buf, size_t n, const WledZones& z, uint8_t mask,
                      uint8_t r, uint8_t g, uint8_t b) {
  Out o(buf, n);
  o.put("{\"tt\":0,");
  segList(o, z, mask, [&](Out& x) { x.put("\"col\":[[%d,%d,%d]]", r, g, b); });
  o.put("}");
  return o.result();
}

int wledSetZoneEffect(char* buf, size_t n, const WledZones& z, uint8_t mask, uint8_t fx) {
  Out o(buf, n);
  o.put("{");
  segList(o, z, mask, [&](Out& x) { x.put("\"fx\":%d", fx); });
  o.put("}");
  return o.result();
}

int wledSetBrightness(char* buf, size_t n, uint8_t bri) {
  Out o(buf, n);
  o.put("{\"bri\":%d,\"tt\":0}", bri);
  return o.result();
}

int wledSetPreset(char* buf, size_t n, uint8_t ps) {
  Out o(buf, n);
  o.put("{\"ps\":%d}", ps);
  return o.result();
}

int wledFlashOn(char* buf, size_t n, const WledZones& z, uint8_t mask) {
  Out o(buf, n);
  o.put("{\"on\":true,\"bri\":255,\"tt\":0,");
  segList(o, z, mask, [&](Out& x) { x.put("\"on\":true,\"fx\":0,\"col\":[[255,255,255]]"); });
  o.put("}");
  return o.result();
}

int wledRequestState(char* buf, size_t n) {
  Out o(buf, n);
  o.put("{\"v\":true}");
  return o.result();
}

void hsvToRgb(uint8_t h, uint8_t s, uint8_t v, uint8_t* r, uint8_t* g, uint8_t* b) {
  if (s == 0) { *r = *g = *b = v; return; }
  uint8_t region = h / 43;
  uint8_t rem = (h - region * 43) * 6;
  uint8_t p = (v * (255 - s)) >> 8;
  uint8_t q = (v * (255 - ((s * rem) >> 8))) >> 8;
  uint8_t t = (v * (255 - ((s * (255 - rem)) >> 8))) >> 8;
  switch (region) {
    case 0: *r = v; *g = t; *b = p; break;
    case 1: *r = q; *g = v; *b = p; break;
    case 2: *r = p; *g = v; *b = t; break;
    case 3: *r = p; *g = q; *b = v; break;
    case 4: *r = t; *g = p; *b = v; break;
    default: *r = v; *g = p; *b = q; break;
  }
}

int wledFrameForUart(char* out, size_t n, const char* cmd) {
  size_t l = strlen(cmd);
  if (l + 2 > n) return -1;
  memcpy(out, cmd, l);
  out[l] = '\n';
  out[l + 1] = 0;
  return (int)(l + 1);
}

}  // namespace lever
