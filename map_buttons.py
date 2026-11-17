#!/usr/bin/env python3
"""Discover which (drive_pin, sense_pin) pair each button closes.

Pins GP16..GP20 are scanned as an ordered-pair (diode) matrix. Press the six
buttons in order: top-left, top-middle, top-right, bottom-left, bottom-middle,
bottom-right. Hold each ~1 s, release fully before the next.

Board LED: ON = ready. Brief OFF flicker = a press was registered.
Writes results to ~/lever-switch/button_map.json
"""
import json, os, select, sys, termios, time, tty

DEV = "/dev/ttyACM0"
LABELS = ["top-left", "top-middle", "top-right",
          "bottom-left", "bottom-middle", "bottom-right"]
WAIT_DEVICE_S = 900
WAIT_PRESS_S = 240

BOARD_CODE = r'''
import board, digitalio, time
N = (16, 17, 18, 19, 20)
led = digitalio.DigitalInOut(board.LED); led.direction = digitalio.Direction.OUTPUT
led.value = True
def scan():
    res = []
    for a in N:
        o = digitalio.DigitalInOut(getattr(board, "GP%d" % a))
        o.direction = digitalio.Direction.OUTPUT; o.value = False
        for b in N:
            if b == a: continue
            i = digitalio.DigitalInOut(getattr(board, "GP%d" % b))
            i.switch_to_input(pull=digitalio.Pull.UP)
            time.sleep(0.0005)
            if not i.value: res.append((a, b))
            i.deinit()
        o.deinit()
    return res
prev = []; cnt = 0; cand = []
print("MAPREADY")
while True:
    s = scan(); cnt = cnt + 1 if s == cand else 1; cand = s
    if cnt == 3 and cand != prev:
        if cand:
            led.value = False
            print("PRESS", cand)
        else:
            led.value = True
            print("RELEASE")
        prev = cand
    time.sleep(0.01)
'''

def wait_device():
    t0 = time.time()
    while time.time() - t0 < WAIT_DEVICE_S:
        if os.path.exists(DEV):
            try:
                return os.open(DEV, os.O_RDWR | os.O_NONBLOCK)
            except OSError:
                pass
        time.sleep(1)
    sys.exit("device never appeared")

def main():
    fd = wait_device()
    tty.setraw(fd)
    time.sleep(1.5)  # let it finish enumerating
    os.write(fd, b"\x03"); time.sleep(0.4); os.write(fd, b"\x03"); time.sleep(0.4)
    os.write(fd, b"\r\n"); time.sleep(0.3)
    os.write(fd, b"\x05"); time.sleep(0.3)
    for line in BOARD_CODE.splitlines():
        os.write(fd, line.encode() + b"\r\n"); time.sleep(0.01)
    os.write(fd, b"\x04")
    print("sent scanner, waiting for presses", flush=True)

    buf = ""; presses = []; t0 = time.time(); ready = False
    while len(presses) < len(LABELS) and time.time() - t0 < WAIT_PRESS_S + 30:
        if select.select([fd], [], [], 0.5)[0]:
            try:
                buf += os.read(fd, 4096).decode(errors="replace")
            except OSError:
                continue
        while "\n" in buf:
            line, buf = buf.split("\n", 1)
            line = line.strip()
            if line.startswith("MAPREADY") and not ready:
                ready = True; t0 = time.time()
                print("READY - LED on; start pressing", flush=True)
            elif line.startswith("PRESS") and ready:
                pairs = eval(line[5:].strip())
                presses.append(pairs)
                print(f"{len(presses)} ({LABELS[len(presses)-1]}): {pairs}", flush=True)
    os.write(fd, b"\x03")
    result = {}
    for lab, p in zip(LABELS, presses):
        result[lab] = p
    out = os.path.expanduser("~/lever-switch/button_map.json")
    json.dump(result, open(out, "w"), indent=2)
    print("saved", out, "captured", len(presses), "of", len(LABELS))
    print(json.dumps(result, indent=1))

main()
