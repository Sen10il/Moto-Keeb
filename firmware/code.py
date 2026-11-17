# Motorcycle lever-switch controller - CircuitPython 9.x, RP2040 Pico
# No external libraries needed (rotaryio, neopixel_write are built in).
#
# Pins (change at the top of the config section; GP numbers):
#   MATRIX  2x3 with diodes, verified with map_buttons.py:
#             rows    GP17 (top), GP16 (bottom)  - driven low one at a time
#             columns GP18, GP19, GP20 (left..right) - read with pull-ups
#   RELAY   GP10  garage-door relay/optocoupler drive, active HIGH
#   LEDS    GP11  WS2812 underglow data (via level shifter on the PCB)
#   BODY    GP12  body-light MOSFET gate, active HIGH
#   ENCODER A=GP2, B=GP3, common to GND (verified, 1 count per click)
#   ENC PUSH isolated switch between GP6 and GP7 (verified): GP6 driven low, GP7 read
#
# Button layout (top row / bottom row):
#   [ GARAGE ] [ GLOW ON/OFF ] [ BODY ON/OFF ]
#   [ EFFECT ] [ NEXT COLOUR ] [ BRIGHTNESS  ]
#   GARAGE needs a 0.6 s hold, then pulses the relay (2 s lockout).
#   EFFECT cycles solid / breathe / rainbow. BRIGHTNESS cycles 4 levels.
#   Encoder: turn = hue; push = switch turn between hue and brightness.

import time
import board
import digitalio
import rotaryio
import neopixel_write

# ---- configuration ---------------------------------------------------------
NUM_PIXELS = 30
RELAY_PULSE_S = 0.4
RELAY_HOLD_S = 0.6
RELAY_LOCKOUT_S = 2.0
HUE_STEP = 6            # per encoder detent (0-255 wheel)
ROW_PINS = (board.GP17, board.GP16)                 # top, bottom
COL_PINS = (board.GP18, board.GP19, board.GP20)     # left, middle, right
ENCODER_PINS = (board.GP3, board.GP2)               # A, B swapped so clockwise = +
ENC_PUSH_DRIVE = board.GP6                          # held low
ENC_PUSH_SENSE = board.GP7                          # pull-up; low = pushed
BRIGHT_STEP = 12                                    # per click in brightness mode
COLOUR_STEP = 32                                    # hue jump per NEXT COLOUR press
BRIGHT_LEVELS = (32, 96, 176, 255)
DEBOUNCE_S = 0.03
# ----------------------------------------------------------------------------

relay = digitalio.DigitalInOut(board.GP10)
relay.direction = digitalio.Direction.OUTPUT
relay.value = False

body = digitalio.DigitalInOut(board.GP12)
body.direction = digitalio.Direction.OUTPUT
body.value = False

led = digitalio.DigitalInOut(board.LED)
led.direction = digitalio.Direction.OUTPUT

pixel_pin = digitalio.DigitalInOut(board.GP11)
pixel_pin.direction = digitalio.Direction.OUTPUT

rows = []
for p in ROW_PINS:
    r = digitalio.DigitalInOut(p)
    r.direction = digitalio.Direction.OUTPUT
    r.value = True
    rows.append(r)
cols = []
for p in COL_PINS:
    c = digitalio.DigitalInOut(p)
    c.switch_to_input(pull=digitalio.Pull.UP)
    cols.append(c)

enc = rotaryio.IncrementalEncoder(*ENCODER_PINS) if ENCODER_PINS else None

push_drive = digitalio.DigitalInOut(ENC_PUSH_DRIVE)
push_drive.direction = digitalio.Direction.OUTPUT
push_drive.value = False
push_sense = digitalio.DigitalInOut(ENC_PUSH_SENSE)
push_sense.switch_to_input(pull=digitalio.Pull.UP)
push_prev = False
push_cand = False
push_since = 0.0


def scan_matrix():
    """Return set of pressed key numbers 0..5 (row-major, top-left = 0)."""
    down = set()
    for ri, r in enumerate(rows):
        r.value = False
        for ci, c in enumerate(cols):
            if not c.value:
                down.add(ri * len(cols) + ci)
        r.value = True
    return down


K_GARAGE, K_GLOW, K_BODY, K_EFFECT, K_COLOUR, K_BRIGHT = range(6)

state = {
    "glow": False,
    "body": False,
    "hue": 0,
    "bright": BRIGHT_LEVELS[1],
    "effect": 0,          # 0 solid, 1 breathe, 2 rainbow
    "enc_bright": False,  # encoder mode
    "bi": 1,
}
EFFECTS = ("solid", "breathe", "rainbow")


def wheel(pos):
    """0-255 colour wheel -> (r, g, b)."""
    pos &= 255
    if pos < 85:
        return (255 - pos * 3, pos * 3, 0)
    if pos < 170:
        pos -= 85
        return (0, 255 - pos * 3, pos * 3)
    pos -= 170
    return (pos * 3, 0, 255 - pos * 3)


def scale(rgb, level):
    return tuple(c * level // 255 for c in rgb)


def show(frame):
    # WS2812 expects GRB order
    buf = bytearray(NUM_PIXELS * 3)
    for i, (r, g, b) in enumerate(frame):
        buf[i * 3:i * 3 + 3] = bytes((g, r, b))
    neopixel_write.neopixel_write(pixel_pin, buf)


def render(now):
    if not state["glow"]:
        show([(0, 0, 0)] * NUM_PIXELS)
        return
    e = state["effect"]
    if e == 0:
        show([scale(wheel(state["hue"]), state["bright"])] * NUM_PIXELS)
    elif e == 1:
        # triangle wave breathing, 4 s period
        t = (now % 4.0) / 4.0
        k = int((t * 2 if t < 0.5 else (1 - t) * 2) * 255)
        lvl = state["bright"] * k // 255
        show([scale(wheel(state["hue"]), lvl)] * NUM_PIXELS)
    else:
        base = int(now * 40)
        show([scale(wheel(base + i * 256 // NUM_PIXELS + state["hue"]), state["bright"])
              for i in range(NUM_PIXELS)])


# garage state machine (non-blocking so the lights keep animating)
garage_pressed_at = None
garage_fired = False
relay_off_at = None
lockout_until = 0.0

last_enc = enc.position if enc else 0
down_prev = set()
cand = set()
cand_since = 0.0
render(time.monotonic())
print("lever controller up; effects:", EFFECTS)

while True:
    now = time.monotonic()

    cur = scan_matrix()
    if cur != cand:
        cand, cand_since = cur, now
    if cand != down_prev and now - cand_since >= DEBOUNCE_S:
        pressed = cand - down_prev
        released = down_prev - cand
        down_prev = set(cand)
        for k in pressed:
            if k == K_GARAGE:
                garage_pressed_at, garage_fired = now, False
            elif k == K_GLOW:
                state["glow"] = not state["glow"]
            elif k == K_BODY:
                state["body"] = not state["body"]
                body.value = state["body"]
            elif k == K_EFFECT:
                state["effect"] = (state["effect"] + 1) % len(EFFECTS)
                state["glow"] = True
            elif k == K_COLOUR:
                state["hue"] = (state["hue"] + COLOUR_STEP) & 255
                state["glow"] = True
            elif k == K_BRIGHT:
                state["bi"] = (state["bi"] + 1) % len(BRIGHT_LEVELS)
                state["bright"] = BRIGHT_LEVELS[state["bi"]]
            print("press", k, state)
        for k in released:
            if k == K_GARAGE:
                garage_pressed_at = None

    # garage: fire once after a deliberate hold, honour lockout
    if (garage_pressed_at is not None and not garage_fired
            and now - garage_pressed_at >= RELAY_HOLD_S and now >= lockout_until):
        relay.value = True
        relay_off_at = now + RELAY_PULSE_S
        lockout_until = now + RELAY_LOCKOUT_S
        garage_fired = True
        print("garage pulse")
    if relay_off_at is not None and now >= relay_off_at:
        relay.value = False
        relay_off_at = None

    # encoder push: toggles encoder between hue and brightness
    pushed = not push_sense.value
    if pushed != push_cand:
        push_cand, push_since = pushed, now
    if push_cand != push_prev and now - push_since >= DEBOUNCE_S:
        push_prev = push_cand
        if push_prev:
            state["enc_bright"] = not state["enc_bright"]
            print("enc push; mode:", "brightness" if state["enc_bright"] else "hue")

    # encoder (optional)
    if enc is not None:
        pos = enc.position
        if pos != last_enc:
            d = pos - last_enc
            last_enc = pos
            if state["enc_bright"]:
                state["bright"] = max(8, min(255, state["bright"] + d * BRIGHT_STEP))
            else:
                state["hue"] = (state["hue"] + d * HUE_STEP) & 255
            state["glow"] = True
            print("enc", d, state)

    led.value = state["glow"] or state["body"]
    render(now)
    time.sleep(0.02)
