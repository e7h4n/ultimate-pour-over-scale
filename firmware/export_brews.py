"""Read Float 35 R4D records through the rear USB Serial/JTAG port."""
import argparse
import re
import time
import zlib
from pathlib import Path

def receive(port, cup, timeout=120):
    """Filter unrelated status output. Never return a partial CSV."""
    end=time.monotonic()+timeout
    chunks=[]
    total=crc=0
    while time.monotonic()<end:
        line=port.readline()
        if not line:
            continue
        line=line.rstrip(b"\r\n")+b"\n"
        if line.startswith(b"ERR "):
            raise ValueError(line.decode("ascii", "replace").strip())
        if line.startswith(b"END "):
            fields=line.split()
            if (len(fields)!=4 or fields[1]!=cup.encode() or int(fields[2])!=len(chunks)
                    or int(fields[3],16)!=crc):
                raise ValueError("Incomplete response, CRC or row count mismatch")
            if cup!="00000000" and (len(chunks)<3 or not chunks[0].startswith(b"event,")):
                raise ValueError("Missing CSV header")
            return b"".join(chunks)
        if cup=="00000000":
            if not re.fullmatch(rb"CUP [0-9A-F]{8} [0-9]+ [1-8]\n",line):
                continue
        elif not line.startswith((b"event,",b"start,",b"sample,",b"interrupt,",b"abort,",b"lift,",b"manual,",b"tds,")):
            continue
        total+=len(line)
        if total>4*1024*1024:
            raise ValueError("Response exceeds maximum record size")
        crc=zlib.crc32(line,crc)
        chunks.append(line)
    raise TimeoutError("No complete R4D response")

def export(port, cup, out):
    if cup is None:
        port.write(b"LIST\n")
        return receive(port,"00000000").decode("ascii")
    cup=cup.upper()
    if not re.fullmatch("[0-9A-F]{8}",cup) or cup=="00000000":
        raise ValueError("Expected a nonzero eight-digit hexadecimal cup ID")
    dest=Path(out)/(cup+".CSV")
    if dest.exists():
        raise FileExistsError(dest)
    port.write(b"GET "+cup.encode()+b"\n")
    data=receive(port,cup)
    with dest.open("xb") as f:
        f.write(data)
    return f"{dest} ({len(data)} bytes)\n"

if __name__=="__main__":
    import serial
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port")
    parser.add_argument("cup",nargs="?",help="Omit to list, or give one 8-digit hex ID")
    parser.add_argument("--out",default=".",help="Existing folder. Never replaces a CSV.")
    args=parser.parse_args()
    with serial.Serial(port=None,baudrate=115200,timeout=1,write_timeout=1) as dev:
        dev.dtr=dev.rts=False
        dev.port=args.port
        dev.open()
        time.sleep(.6)
        dev.reset_input_buffer()
        print(export(dev,args.cup,args.out),end="")
