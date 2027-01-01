"""Parse responses from the host-built R4D NOR model, including CRLF and a damaged row."""
from pathlib import Path
import io,sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from export_brews import export,receive
class Port(io.BytesIO):
    def __init__(self,data):
        super().__init__(data)
        self.queries=[]
    def write(self,q): self.queries.append(q)
def test(p):
    raw=(p/'usb.txt').read_bytes()
    wire=Port(b'Startup info\r\n'+raw.replace(b'\n',b'\r\n'))
    listing=export(wire,None,None)
    assert listing.startswith('CUP 0000002B 2411 1\n') and len(listing.splitlines())==5
    with tempfile.TemporaryDirectory() as temp:
        export(wire,'0000002b',temp)
        assert wire.queries==[b'LIST\n',b'GET 0000002B\n']
        assert (Path(temp)/'0000002B.CSV').read_bytes()==(p/'0000002B.CSV').read_bytes()
        try: export(wire,'0000002b',temp)
        except FileExistsError: pass
        else: raise AssertionError('overwritten file')
        csv=raw[raw.index(b'event,'):]
        for data in [csv.replace(b'40101',b'40100',1),csv.split(b'\n',1)[1],b'ERR BUSY\n',b'ERR ARCHIVE\n']:
            try: export(Port(data),'0000002B',Path(temp)/'unused')
            except ValueError: pass
            else: raise AssertionError('corrupt or incomplete transfer accepted')
        try: receive(Port(csv[:-40]),"0000002B",timeout=.1)
        except TimeoutError: pass
        else: raise AssertionError('missing footer accepted')
    print('PASS  USB LIST, GET, row count, CSV CRC, busy, truncated or altered output, overwrite refused')
if __name__=='__main__':
    test(Path(sys.argv[1]))
