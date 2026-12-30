import pcbnew as p,sys
for path in sys.argv[1:]:
 b=p.LoadBoard(path)
 f=p.ZONE_FILLER(b);f.Fill(b.Zones())
 p.SaveBoard(path,b)
