import os,sys,time,select,tty
fd=os.open("/dev/ttyACM0",os.O_RDWR|os.O_NONBLOCK); tty.setraw(fd)
t0=time.time(); dur=float(sys.argv[1]) if len(sys.argv)>1 else 30
while time.time()-t0<dur:
    if select.select([fd],[],[],0.5)[0]:
        sys.stdout.write(os.read(fd,4096).decode(errors="replace")); sys.stdout.flush()
