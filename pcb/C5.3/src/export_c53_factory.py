#!/usr/bin/env python3
"""Export Float 35 C5.3 100% Single-Sided (Bottom-Only) Economic SMT + Option C CNC Mechanical Packages:
- Strict ERC=0, DRC=0, Unconnected=0, Parity=0
- Normalized + Absolute Gerbers & Drills (87.0 x 31.5 mm + 1.2 mm front-open slide-in flex slot on Edge.Cuts!)
- 100% Bottom-only CPL (0 Top rows; 181 Bottom SMT parts INCLUDING J1 BM23 C5597563; ONLY TH J3 excluded as HAND!)
- 37-line SMT BOM with JLCPCB Basic passives, unified U4/U5 RT9193-30GB, and J1 C5597563
- CNC Mechanical ZIP (Frame-C5.3.step/.stl, Base-C5.3.step, Frame-Nylon-C5.3.step/.stl, REF_Feet-C5.3.step + README)
- Orientation audit, Exclusions table, Schematic PDF, Front & Back visual renders
- Zipped factory bundles (Float35-C5.3-JLC-FullSingleSide-SMT.zip, Float35-C5.3-KiCad.zip, Float35-C5.3-CNC-Mechanical.zip)
"""
import collections, csv, json, math, os, shutil, subprocess, zipfile
from pathlib import Path

ROOT = Path("/home/user/workspace/float35-c53")
PRJ = ROOT / "Float35-C53-KiCad"
BOARD_DIR = PRJ / "pcb/A5-R4E"
BOM_DIR = PRJ / "bom/A5-R4E"
MECH_DIR = ROOT / "mechanical_c53"
OUT = ROOT / "factory_c53"

KUSR = "/home/user/workspace/float-a5/work/libs/usr"
KCLI = f"{KUSR}/bin/kicad-cli"
KENV = os.environ.copy()
KENV["LD_LIBRARY_PATH"] = f"{KUSR}/lib/x86_64-linux-gnu:{KUSR}/lib/x86_64-linux-gnu/kicad:{KUSR}/lib/kicad"

H_BOARD = 32.5

LCSC_BY_REF_OR_KEY = {
    "U1":  ("ESP32-P4NRW32X", "QFN104", "C54540373", "直贴 P4X 主控"),
    "U2":  ("W25Q128JVSIQ", "SO208", "C97521", "16 MiB Flash (基础库, QE=1)"),
    "U3":  ("ESP32-C6-MINI-1-N4", "C6MINI", "C5736265", "4 MB 无线协处理器 (嘉立创现货)"),
    "U4":  ("RT9193-30GB", "SOT23-5", "C50004", "3.0V AMOLED IO LDO"),
    "U5":  ("RT9193-30GB", "SOT23-5", "C50004", "3.0V AMOLED VCI LDO (与 U4 同料, 300mV裕量)"),
    "U6":  ("TPS65631WDSKR", "DSK10", "C473381", "AMOLED ELVDD/ELVSS 驱动"),
    "U8":  ("TC4056A/D", "ESOP8", "C52109191", "1A 线性充电 (2k PROG=600mA, TEMP=GND)"),
    "U9":  ("RY3430", "SOT23-5", "C370755", "3A 100%占空比同步降压 3.33V VAON"),
    "U10": ("RY3430", "SOT23-5", "C370755", "3A 同步降压 1.20V HP (与 U9 同料)"),
    "U13": ("CS1237-SO", "SOP8", "C7464028", "24位称重电桥 ADC Ch1"),
    "U14": ("CS1237-SO", "SOP8", "C7464028", "24位称重电桥 ADC Ch2"),
    "U15": ("NS4168", "ESOP8", "C910588", "2.5W I2S D类功放 (直连J7)"),
    "U18": ("TCA9517ADGKR", "DGK8", "C201698", "息屏触摸唤醒 I2C 电平隔离缓冲"),
    "D1":  ("SS34", "SMA", "C8678", "VBUS→SYS 肖特基二极管 (基础库)"),
    "F2":  ("JFC1206-1400FS", "1206", "C136349", "4A 贴片快熔保险丝"),
    "Y1":  ("2.3.3.400000808", "3225", "C49010425", "40MHz 12pF 晶体"),
    "L1":  ("SWPA4020S2R2MT", "SWPA4020", "C83423", "2.2uH 2.9A 屏蔽功率电感"),
    "L2":  ("SWPA4020S2R2MT", "SWPA4020", "C83423", "2.2uH 2.9A 屏蔽功率电感 (与 L1 同料)"),
    "J1":  ("BM23FR0.6-30DS-0.35V(51)", "BM23", "C5597563", "AMOLED 30P BTB 母座 (底面全单面机贴, 配合前缘1.2mm滑入槽)"),
    "J2":  ("HC-SH1.0-6PWT", "SH06", "C53454624", "后板排线座 SH1.0-6P"),
    "J4":  ("MX1.25-4PWT", "MX4", "C52037388", "称重传感器座 Ch1"),
    "J5":  ("MX1.25-4PWT", "MX4", "C52037388", "称重传感器座 Ch2 (C5.3北移1.0mm避让50°斜面)"),
    "J6":  ("781710002", "PicoEZ2", "C505023", "外置 NTC 座"),
    "J7":  ("XY-SH1.0-2A61", "SH02", "C19271996", "扬声器座 SH1.0-2P"),
    "J9":  ("XY-MX1.25-6PWT", "PicoBlade6", "C52190529", "NFC 排线座 MX1.25-6P"),
}

KEY_MAP = {
    ("AO3401A", "SOT23"):           ("AO3401A", "SOT23", "C15127", "PMOS 开关/路径切换 (基础库)"),
    ("2N7002", "SOT23"):            ("2N7002", "SOT23", "C8545", "NMOS 驱动/反相 (基础库)"),
    ("SWPA4030S100MT", "SWPA4030"): ("SWPA4030S100MT", "SWPA4030", "C38117", "10uH AMOLED 升降压电感"),
    ("B3U-1000P", "B3U"):           ("B3U-1000P", "B3U", "C231329", "微动开关 BOOT/RESET"),
    ("10u 25V", "0805"):            ("CL21A106KAYNNNE", "0805", "C15850", "10uF 25V 0805 X5R (基础库)"),
    ("10u 10V", "0603"):            ("CL10A106KP8NNNC", "0603", "C19702", "10uF 10V 0603 X5R (基础库)"),
    ("10u", "0603"):                ("CL10A106KP8NNNC", "0603", "C19702", "10uF 10V 0603 X5R (基础库)"),
    ("1u", "0402"):                 ("CL05A105KA5NQNC", "0402", "C52923", "1uF 25V 0402 X5R (基础库)"),
    ("1u 10V", "0402"):             ("CL05A105KA5NQNC", "0402", "C52923", "1uF 25V 0402 X5R (基础库)"),
    ("100n", "0402"):               ("CL05B104KO5NNNC", "0402", "C1525", "100nF 16V 0402 X7R (基础库)"),
    ("100n 10V", "0402"):           ("CL05B104KO5NNNC", "0402", "C1525", "100nF 16V 0402 X7R (基础库)"),
    ("100n 16V", "0402"):           ("CL05B104KO5NNNC", "0402", "C1525", "100nF 16V 0402 X7R (基础库)"),
    ("1n C0G", "0402"):             ("CL05C102JB5NNNC", "0402", "C1523", "1nF 50V 0402 C0G (基础库)"),
    ("1n 10V", "0402"):             ("CL05C102JB5NNNC", "0402", "C1523", "1nF 50V 0402 C0G (基础库)"),
    ("12p C0G", "0402"):            ("CL05C120JB5NNNC", "0402", "C1547", "12pF 50V 0402 C0G (基础库)"),
    ("100k", "0402"):               ("0402WGF1003TCE", "0402", "C25741", "100k 1% 0402 (基础库)"),
    ("22k", "0402"):                ("0402WGF2202TCE", "0402", "C25768", "22k 1% 0402 (基础库)"),
    ("10k", "0402"):                ("0402WGF1002TCE", "0402", "C25744", "10k 1% 0402 (基础库)"),
    ("4k02 1%", "0402"):            ("RC0402FR-074K02L", "0402", "C137968", "4.02k 1% MIPI PHY 基准"),
    ("2k", "0402"):                 ("0402WGF2001TCE", "0402", "C4109", "2k 1% 0402 (基础库)"),
    ("2k00", "0402"):               ("0402WGF2001TCE", "0402", "C4109", "2k 1% 0402 (基础库)"),
    ("100R", "0402"):               ("0402WGF1000TCE", "0402", "C25076", "100R 1% 0402 (基础库)"),
    ("22R", "0402"):                ("0402WGF2200TCE", "0402", "C25092", "22R 1% 0402 (基础库)"),
    ("22R 1%", "0402"):             ("0402WGF2200TCE", "0402", "C25092", "22R 1% 0402 (基础库)"),
}

HAND_REFS = {"J3"}

def angle(v):
    x, y = v
    a = math.degrees(math.atan2(y, x)) % 360
    assert abs(a - 90 * round(a / 90)) < 0.2, v
    return round(a / 90) * 90 % 360

def jlc_rotation(k, t):
    def pos(i):
        p = next(p for p in t["p"] if p[0] == str(i))
        return ((1 if t["side"] == "F" else -1) * p[1], -p[2])
    x, y = pos(1); u, v = pos(2)
    if k.startswith(("U", "Q")):
        return (angle((u - x, v - y)) + 90) % 360, "IC"
    if k.startswith("RN") or k == "Y1":
        return angle((u - x, v - y)), ("ARRAY" if k != "Y1" else "XTAL")
    if k.startswith("J"):
        return angle((u - x, v - y)), ("BTB" if k == "J1" else "WIRE")
    if k.startswith("D"):
        return angle((u - x, v - y)), ("DIODE" if k == "D1" else "ESD")
    return angle((u - x, v - y)) % 180, "AXIS"

def write_csv(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(rows)

def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "norm").mkdir(parents=True)
    (OUT / "absolute").mkdir(parents=True)
    board = str(BOARD_DIR / "Main/Main.kicad_pcb")
    sch = str(BOARD_DIR / "Main/Main.kicad_sch")

    # 1. Strict ERC + DRC
    subprocess.run([KCLI, "sch", "erc", "--severity-all", "--format", "json", "--exit-code-violations",
                    "-o", str(OUT / "main-erc.json"), sch], env=KENV, check=True)
    subprocess.run([KCLI, "pcb", "drc", "--all-track-errors", "--schematic-parity", "--format", "json",
                    "--exit-code-violations", "-o", str(OUT / "main-drc.json"), board], env=KENV, check=True)

    # 2. Export Gerbers, Drills, POS, Schematic PDF, Assembly SVGs
    layers = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts"
    subprocess.run([KCLI, "pcb", "export", "gerbers", "--layers", layers, "-o", str(OUT / "absolute/"), board], env=KENV, check=True)
    subprocess.run([KCLI, "pcb", "export", "drill", "--excellon-separate-th", "-o", str(OUT / "absolute/"), board], env=KENV, check=True)
    subprocess.run([KCLI, "pcb", "export", "gerbers", "--use-drill-file-origin", "--layers", layers, "-o", str(OUT / "norm/"), board], env=KENV, check=True)
    subprocess.run([KCLI, "pcb", "export", "drill", "--drill-origin", "plot", "--excellon-separate-th", "-o", str(OUT / "norm/"), board], env=KENV, check=True)
    subprocess.run([KCLI, "pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both",
                    "--smd-only", "--exclude-dnp", "--use-drill-file-origin", "-o", str(OUT / "CAD-pos.csv"), board], env=KENV, check=True)

    (BOARD_DIR / "View").mkdir(exist_ok=True)
    (BOARD_DIR / "Assembly").mkdir(exist_ok=True)
    BOM_DIR.mkdir(parents=True, exist_ok=True)
    subprocess.run([KCLI, "sch", "export", "pdf", "--exclude-pdf-property-popups", "-o", str(BOARD_DIR / "View/Main.pdf"), sch], env=KENV, check=True)
    subprocess.run([KCLI, "pcb", "export", "svg", "--mode-single", "--page-size-mode", "2", "--black-and-white",
                    "--exclude-drawing-sheet", "--layers", "F.Fab,Edge.Cuts", "-o", str(BOARD_DIR / "Assembly/Main-front.svg"), board], env=KENV, check=True)
    subprocess.run([KCLI, "pcb", "export", "svg", "--mode-single", "--page-size-mode", "2", "--black-and-white",
                    "--exclude-drawing-sheet", "--mirror", "--layers", "B.Fab,Edge.Cuts", "-o", str(BOARD_DIR / "Assembly/Main-P4.svg"), board], env=KENV, check=True)
    subprocess.run([KCLI, "pcb", "export", "svg", "--mode-single", "--page-size-mode", "2", "--exclude-drawing-sheet",
                    "--layers", "F.Cu,F.Mask,F.Fab,Edge.Cuts", "-o", str(OUT / "preview-F.svg"), board], env=KENV, check=True)
    subprocess.run([KCLI, "pcb", "export", "svg", "--mode-single", "--page-size-mode", "2", "--exclude-drawing-sheet",
                    "--mirror", "--layers", "B.Cu,B.Mask,B.Fab,Edge.Cuts", "-o", str(OUT / "preview-B.svg"), board], env=KENV, check=True)

    for stem in ("preview-F", "preview-B"):
        svg_p = OUT / f"{stem}.svg"
        png_p = OUT / f"Float35-C5.3-{stem}.png"
        html_p = OUT / f"{stem}.html"
        html_p.write_text(f"<!doctype html><html><body style='margin:0;padding:24px;background:#fff;display:flex;justify-content:center;align-items:center;'><img src='file://{svg_p}' style='width:2120px;height:auto;'/></body></html>")
        subprocess.run(["chromium", "--headless=new", "--no-sandbox", "--disable-gpu", "--window-size=2200,960",
                        f"--screenshot={png_p}", f"file://{html_p}"], check=True)

    # 3. Parse Gerber Paste files
    sites = {}
    for f in (OUT / "norm").glob("*_Paste.*"):
        side = "F" if "-F_" in f.name else "B"
        for t in f.read_text().splitlines():
            if t.startswith("%TO.C,"):
                cur = t.split(",")[1].split("*")[0]
                assert cur not in sites, cur
                sites[cur] = side

    cad = {r["Ref"]: r for r in csv.DictReader(open(OUT / "CAD-pos.csv", encoding="utf-8-sig"))}
    parts = json.loads((BOARD_DIR / "Main/layout.json").read_text())["parts"]
    pins = {(r["Ref"], r["Pad"]): r for r in csv.DictReader(open(BOARD_DIR / "Main/Pins.csv", encoding="utf-8-sig")) if r["Pad"]}

    # 4. Build 100% Bottom-Only Full-SMT BOM, CPL, Orientation audit, Exclusions
    bom_groups = collections.OrderedDict()
    cpl = [["Designator", "Mid X", "Mid Y", "Layer", "Rotation"]]
    audit = [["Ref", "MPN", "LCSC", "Face", "Mid X", "Mid Y", "Rotation deg", "Zero convention", "Pin1 X", "Pin1 Y", "Pin2 X", "Pin2 Y", "Pin1 net", "Gerber paste face"]]
    omit = [["Ref", "Side", "Type", "Value", "Package", "Paste", "Note"]]

    for ref, t in parts.items():
        if ref in HAND_REFS or ref not in sites:
            if ref == "J3":
                omit.append([ref, t["side"], "HAND", t["val"], t["pkg"], "no", "锂电池插件座 S3B-PH-K (唯一直插手焊件)"])
            else:
                kind = "TEST" if ref.startswith("TP") else "NET_TIE" if ref.startswith("NT") else "DNP"
                omit.append([ref, t["side"], kind, t["val"], t["pkg"], "no", ""])
            continue

        assert ref in cad, f"{ref} in Paste but missing from CAD-pos.csv!"
        v = cad[ref]
        x, y = float(v["PosX"]), float(v["PosY"])
        layer_str = v["Side"].capitalize()
        assert layer_str == "Bottom", f"SINGLE-SIDED VIOLATION: {ref} is on {layer_str}!"
        assert t["side"] == "B" and sites[ref] == "B"
        assert max(abs(x - t["x"]), abs(y - (H_BOARD - t["y"]))) < 0.0001, f"{ref}: ({x},{y}) vs ({t['x']},{H_BOARD-t['y']})"

        if ref in LCSC_BY_REF_OR_KEY:
            mpn, fp_name, lcsc, note = LCSC_BY_REF_OR_KEY[ref]
        else:
            key = (t["val"], t["pkg"])
            assert key in KEY_MAP, f"Unmapped BOM part: {ref} val={t['val']!r} pkg={t['pkg']!r}"
            mpn, fp_name, lcsc, note = KEY_MAP[key]

        bom_groups.setdefault((mpn, fp_name, lcsc), [[], note])[0].append(ref)
        rot, kind = jlc_rotation(ref, t)
        p1 = pins[ref, "1"]; p2 = pins[ref, "2"]
        cpl.append([ref, f"{x:.4f}mm", f"{y:.4f}mm", layer_str, rot])
        audit.append([ref, mpn, lcsc, layer_str, f"{x:.4f}", f"{y:.4f}", rot, kind,
                      f"{float(p1['local X']):.4f}", f"{H_BOARD-float(p1['local Y']):.4f}",
                      f"{float(p2['local X']):.4f}", f"{H_BOARD-float(p2['local Y']):.4f}",
                      p1["Net"], sites[ref]])

    bom = [["Comment", "Designator", "Footprint", "LCSC Part #"]]
    bom_detail = [["Comment", "Designator", "Footprint", "LCSC Part #", "Per board", "3 boards", "Note"]]
    for (mpn, fp_name, lcsc), (refs, note) in bom_groups.items():
        bom.append([mpn, ",".join(refs), fp_name, lcsc])
        bom_detail.append([mpn, ",".join(refs), fp_name, lcsc, len(refs), 3 * len(refs), note])

    for old in BOM_DIR.glob("C4-*"): old.unlink()
    for old in BOM_DIR.glob("C5*"): old.unlink()
    write_csv(OUT / "C5.3-JLC-BOM.csv", bom)
    write_csv(OUT / "C5.3-JLC-CPL.csv", cpl)
    write_csv(BOM_DIR / "C5.3-JLC-BOM.csv", bom)
    write_csv(BOM_DIR / "C5.3-JLC-CPL.csv", cpl)
    write_csv(BOM_DIR / "Main-C5.3-BOM-detail.csv", bom_detail)
    write_csv(BOARD_DIR / "Assembly/Main-Orientation.csv", audit)
    write_csv(BOARD_DIR / "Assembly/Main-Exclusions.csv", omit)

    # 5. Zip normalized Gerbers + Drill
    gerber_zip = OUT / "Float35-C5.3-Main-Gerber.zip"
    with zipfile.ZipFile(gerber_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted((OUT / "norm").iterdir()):
            zf.write(p, p.name)

    # Full Single-Sided SMT Factory Bundle ZIP
    jlc_bundle = OUT / "Float35-C5.3-JLC-FullSingleSide-SMT.zip"
    with zipfile.ZipFile(jlc_bundle, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(gerber_zip, "Float35-C5.3-Main-Gerber.zip")
        zf.write(OUT / "C5.3-JLC-BOM.csv", "C5.3-JLC-BOM.csv")
        zf.write(OUT / "C5.3-JLC-CPL.csv", "C5.3-JLC-CPL.csv")
        zf.write(BOARD_DIR / "Assembly/Main-Orientation.csv", "Main-Orientation.csv")
        zf.write(BOARD_DIR / "Assembly/Main-Exclusions.csv", "Main-Exclusions.csv")
        zf.write(BOM_DIR / "Main-C5.3-BOM-detail.csv", "Main-C5.3-BOM-detail.csv")

    # Clean KiCad C5.3 source ZIP
    kicad_zip = OUT / "Float35-C5.3-KiCad.zip"
    with zipfile.ZipFile(kicad_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(PRJ.rglob("*")):
            if p.is_dir() or "__pycache__" in p.parts:
                continue
            if any(s in p.name for s in (".bak", "-backups", "fp-info-cache", "kicad_pcb-bak")):
                continue
            rel = p.relative_to(PRJ)
            if rel.parts[0] in ("mechanical", "Factory") or "Electrical" in rel.parts:
                continue
            zf.write(p, str(Path("Float35-C5.3-KiCad") / rel))

    # CNC Mechanical Package ZIP (Option C 50-deg single bevel + raised/shifted C5.3 PCB mount)
    mech_readme = MECH_DIR / "README-C5.3-CNC.md"
    mech_readme.write_text("""# Float 35 C5.3 — Option C CNC Mechanical Package

## Key Geometry Changes vs Original Float 35
1. **Frame-C5.3.step / .stl** (CNC 6061-T6 Aluminum):
   - Front (`-Y`) side: 2.0 mm upper lip at 14° (`Z=20.65 -> 18.65`), then **pure single 50° flat bevel** (`Z=18.65 -> 4.25`, `Y=-141.50 -> -124.34`), 1.25 mm normal wall thickness.
   - Left/Right sides remain 14°; rear `Y >= -112.0` preserved verbatim from original `CNC/Frame.step` (all USB/button/post/speaker features unchanged).
   - Front M2 ring-screw bosses (`RingScrew0/1`) relocated `+10.0 mm` rearward to `X=±50.20, Y=-124.20, Z=[12.0, 16.5]`.
2. **Base-C5.3.step** (CNC 6061-T6 Aluminum):
   - Rear `Y >= -100.0` preserved verbatim; front apron & front rubber-foot pockets shifted `+14.0 mm` rearward (`Y_front = -121.35`, front overhang = **22.0 mm**, 2.8x original).
3. **Frame-Nylon-C5.3.step / .stl** (SLS PA12 / CNC Nylon):
   - Matches 50° front inner wall and relocated `RingScrew0/1` M2 clearance holes (`Y=-124.20`).
   - Accommodates **C5.3 Main-PCB (`87.0 x 32.5 mm`, 0 Top SMT)** raised `+0.90 mm` (`Z=[16.65, 18.25]`) and shifted `+1.30 mm` rearward (`Y=[-136.50, -104.00]`), with `BoardScrew0/1` bosses at `(46.90, -106.50)` & `(-11.50, -106.50)`.
4. **REF_Feet-C5.3.step** (Silicone / Rubber Feet):
   - Front feet relocated `+14.0 mm` rearward to `Y=[-120.0, -104.0]`.
5. **Unchanged Reference Parts** (reuse original): `Cover`, `Pan_bracket`, `Post`, `Rear_plate`, `Rear-PCB`, `Battery`, `LoadCell`, `AMOLED`.
""")
    mech_zip = OUT / "Float35-C5.3-CNC-Mechanical.zip"
    with zipfile.ZipFile(mech_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for fn in ["Frame-C5.3.step", "Frame-C5.3.stl", "Base-C5.3.step",
                   "Frame-Nylon-C5.3.step", "Frame-Nylon-C5.3.stl",
                   "REF_Feet-C5.3.step", "README-C5.3-CNC.md"]:
            p = MECH_DIR / fn
            assert p.exists(), f"Missing mechanical file: {p}"
            zf.write(p, f"Float35-C5.3-CNC-Mechanical/{fn}")

    top_cnt = sum(1 for r in cpl[1:] if r[3] == "Top")
    bot_cnt = sum(1 for r in cpl[1:] if r[3] == "Bottom")
    omit_counts = collections.Counter(r[2] for r in omit[1:])
    print(f"=== C5.3 100% FULL SINGLE-SIDED + CNC MECHANICAL EXPORT COMPLETE ===")
    print(f"  Board size:       87.0 x {H_BOARD:.1f} mm (+ 1.2 mm front-open slide-in flex slot)")
    print(f"  SMT placed parts: {len(cpl)-1} (Top={top_cnt}, Bottom={bot_cnt}) -> 100% BOTTOM-ONLY INCL. J1!")
    print(f"  Unique BOM lines: {len(bom)-1} (all LCSC populated, JLCPCB Basic passives + J1 C5597563)")
    print(f"  Exclusions:       {dict(omit_counts)}")
    print(f"  Gerber ZIP:       {gerber_zip} ({gerber_zip.stat().st_size//1024} KB)")
    print(f"  JLC Bundle ZIP:   {jlc_bundle} ({jlc_bundle.stat().st_size//1024} KB)")
    print(f"  KiCad Source ZIP: {kicad_zip} ({kicad_zip.stat().st_size//1024} KB)")
    print(f"  CNC Mech ZIP:     {mech_zip} ({mech_zip.stat().st_size//1024} KB)")

if __name__ == "__main__":
    main()
