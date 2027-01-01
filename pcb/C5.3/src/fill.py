import pcbnew as p, sys
for path in sys.argv[1:]:
    b = p.LoadBoard(path)
    for z in b.Zones():
        if z.GetFirstLayer() in (p.F_Cu, p.B_Cu, p.In1_Cu, p.In2_Cu):
            z.SetIslandRemovalMode(p.ISLAND_REMOVAL_MODE_ALWAYS)
    f = p.ZONE_FILLER(b)
    f.Fill(b.Zones())
    p.SaveBoard(path, b)
