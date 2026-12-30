"""Run on a PC with pyserial after programming and booting an A5 P4 image.
Sends two read-only application commands. Does not initiate flashing or request a reset.
"""
import argparse, re, time
def check(port):
    for cmd, expected in [(b'PING', rb'PONG FLOAT35 A5'), (b'ID', rb'ESP32-P4 rev [0-9]+\.[0-9]{2} USB-Serial-JTAG')]:
        port.write(cmd+b'\n')
        until = time.monotonic()+3
        while time.monotonic()<until:
            data=port.readline().strip()
            if re.fullmatch(expected,data):
                print(data.decode('ascii'))
                break
        else: raise TimeoutError('No matching response to '+cmd.decode('ascii'))
if __name__=='__main__':
    import serial
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('port')
    with serial.Serial(port=None, baudrate=115200, timeout=.2, write_timeout=1) as port:
        port.dtr=port.rts=False
        port.port=args.parse_args().port
        port.open()
        time.sleep(.6)
        port.reset_input_buffer()
        check(port)
