"""Generate KiCad from the R3 placement/netlist and routed copper in mm."""
import csv
from eda import Board


def build(name):
    board = Board(name)
    with (board.dir / 'Copper.csv').open(encoding='utf-8-sig') as f:
        rows = csv.reader(f)
        assert next(rows) == ['Net', 'LayerIndex', 'X', 'Y', 'X2', 'Y2', 'Width']
        routes = [[net, int(layer), *map(float, coords)] for net, layer, *coords in rows]
    board.save(routes)


if __name__ == '__main__':
    for board_name in ('Main', 'Rear'):
        build(board_name)
