#!/usr/bin/env python3
"""Push a local file to the CircuitPython board over the REPL: push.py LOCAL REMOTE"""
import os,sys,time,select
local,remote=sys.argv[1],sys.argv[2]
data=open(local).read()
fd=os.open("/dev/ttyACM0",os.O_RDWR|os.O_NONBLOCK)
def rd(t=1.0):
    out=b""
    while select.select([fd],[],[],t)[0]:
        out+=os.read(fd,65536); t=0.4
    return out.decode(errors="replace")
os.write(fd,b"\x03"); time.sleep(.5); os.write(fd,b"\x03"); time.sleep(.5); os.write(fd,b"\r\n"); rd(.5)
lines=[f"f=open({remote!r},'w')"]
for i in range(0,len(data),400):
    lines.append(f"f.write({data[i:i+400]!r})")
lines.append("f.close()")
lines.append("print('WROTE'+'OK',len(open(%r).read()))"%remote)
os.write(fd,b"\x05"); rd(.3)
for l in lines:
    os.write(fd,l.encode()+b"\r\n"); time.sleep(0.02)
os.write(fd,b"\x04")
o=rd(3)
print(o[-300:])
print("expected",len(data))
