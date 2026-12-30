"""POSIX host side only: exchange actual A5 parser frames with check_usb.py over a PTY."""
import os, pty, subprocess, sys, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[3]
with tempfile.TemporaryDirectory()as folder:
    exe=Path(folder)/'test'
    src=r'''
#include "a5_console.h"
int main(void) {
    a5_line line={0};
    char buf[A5_REPLY_SIZE]; int c;
    for (int i=0; i<2;) {
        c=getchar();
        if(c==EOF) return 1;
        if(a5_rx(&line,c,301,buf)) {
            printf("%s\r\n",buf);fflush(stdout);i++;
        }
    }
    return 0;
}'''
    subprocess.run(['cc','-Wall','-Werror','-std=c11','-I'+str(root/'firmware/probe/main'),'-x','c','-','-o',str(exe)],input=src,text=True,check=True)
    server,client=pty.openpty()
    proc=subprocess.Popen([exe],stdin=server,stdout=server)
    try:
        v=subprocess.run([sys.executable,str(root/'firmware/check_usb.py'),os.ttyname(client)],check=True,capture_output=True,text=True,timeout=10)
        assert v.stdout.splitlines()==['PONG FLOAT35 A5','ESP32-P4 rev 3.01 USB-Serial-JTAG']
        assert proc.wait(timeout=1)==0
        print('Host PTY only: check_usb.py exchanged PING and ID with the C parser. No physical USB or ESP32-P4 was used.')
    finally:
        if proc.poll() is None:proc.terminate()
        proc.wait()
        os.close(server);os.close(client)
