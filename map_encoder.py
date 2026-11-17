#!/usr/bin/env python3
"""Record state changes on GP2,GP3,GP6,GP7 (pull-ups, ground = active).
Segments are split by >=4 s of inactivity. Expected: 1) push button x3,
2) turn clockwise 3 detents slowly, 3) turn counter-clockwise 3 detents slowly.
LED on = ready. Writes ~/lever-switch/encoder_raw.json"""
import json, os, select, sys, time, tty
DEV="/dev/ttyACM0"
CODE=r'''
import board, digitalio, time
N=(2,3,6,7)
P=[digitalio.DigitalInOut(getattr(board,"GP%d"%n)) for n in N]
for p in P: p.switch_to_input(pull=digitalio.Pull.UP)
led=digitalio.DigitalInOut(board.LED); led.direction=digitalio.Direction.OUTPUT; led.value=True
def snap():
    lows=tuple(0 if p.value else 1 for p in P)
    pairs=[]
    for i,a in enumerate(P):
        a.switch_to_output(False)
        for j,b in enumerate(P):
            if j!=i and not b.value: pairs.append((N[i],N[j]))
        a.switch_to_input(pull=digitalio.Pull.UP)
    return lows,tuple(pairs)
prev=snap(); print("MAPREADY",prev)
while True:
    s=snap()
    if s!=prev:
        prev=s; print("CH",s)
'''
fd=None
t0=time.time()
while time.time()-t0<300:
    if os.path.exists(DEV):
        try: fd=os.open(DEV,os.O_RDWR|os.O_NONBLOCK); break
        except OSError: pass
    time.sleep(1)
if fd is None: sys.exit("no device")
tty.setraw(fd); time.sleep(1)
os.write(fd,b"\x03"); time.sleep(.4); os.write(fd,b"\x03"); time.sleep(.4); os.write(fd,b"\r\n"); time.sleep(.3)
os.write(fd,b"\x05"); time.sleep(.3)
for l in CODE.splitlines(): os.write(fd,l.encode()+b"\r\n"); time.sleep(.01)
os.write(fd,b"\x04")
events=[]; buf=""; ready=False; last=None; seg=0
start=time.time()
while time.time()-start<240:
    if select.select([fd],[],[],0.2)[0]:
        try: buf+=os.read(fd,4096).decode(errors="replace")
        except OSError: continue
    while "\n" in buf:
        line,buf=buf.split("\n",1); line=line.strip()
        if line.startswith("MAPREADY"): ready=True; print("READY",line,flush=True)
        elif line.startswith("CH") and ready:
            now=time.time(); 
            if last is not None and now-last>=4: seg+=1
            last=now; v=eval(line[2:].strip()); events.append((seg,round(now-start,3),v))
            print(seg,v,flush=True)
    if last and time.time()-last>4 and seg>=2: break
os.write(fd,b"\x03")
json.dump(events,open(os.path.expanduser("~/lever-switch/encoder_raw.json"),"w"))
print("done",len(events),"events, segments",seg+1)
