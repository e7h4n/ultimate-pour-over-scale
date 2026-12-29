# SPDX-License-Identifier: Apache-2.0
# Synthetic samples only. Test units, interpolation and invalid inputs.
import math
from power import area,measure,load
from tempfile import TemporaryDirectory
from pathlib import Path

def rejects(call):
    try: call()
    except ValueError: return
    raise AssertionError('unexpected acceptance')

with TemporaryDirectory() as d:
    f=Path(d)/'sensor.csv'
    f.write_text('t_s,v_V,i_mA\n'+''.join(f'{n/100},4,90\n' for n in range(11501)))
    trace=load(f)
    result=measure(trace,0.007,106.004)
    assert result[0]==['replay',105.0,90.0,360.0,2.625,10.5]
    assert result[2]==['brew',64.0,90.0,360.0,1.6,6.4]
    assert result[-1]==['panel_stopped',6.0,90.0,360.0,0.15,0.6]
    assert math.isclose(area([0,0.02,0.05],[0,2,5],0.005,0.04),0.07875)
    rejects(lambda:measure(trace,0,101))
    rejects(lambda:measure(trace,11))
    rejects(lambda:area([0,0.1],[1,1],0,0.1))
    for bad in ('0,4,2','1,4,-1','1,nan,1','1,0,1'):
        f.write_text('t_s,v_V,i_mA\n0,4,1\n'+bad+'\n')
        rejects(lambda:load(f))
print('OK  synthetic power integration, units, clipping, invalid inputs and gaps')
