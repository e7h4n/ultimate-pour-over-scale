"""Through-via dimensions in millimetres. Both boards use one drill."""
DRILL = 0.30
LANDS = {"Main": (0.43, 0.44, 0.45), "Rear": (0.50,)}


def drill(board, land):
    if land not in LANDS[board]:
        raise ValueError(f"{board}: unsupported via land {land} mm")
    return DRILL
