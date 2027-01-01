#!/usr/bin/env python3
"""C5.6 Main copper estimates. KiPI 67374309, 20 um via walls, independent DC cases.
First-order transient examples use assumed loads, capacitor values and idealised switches.
These estimates do not validate RF, sequencing, transient response or the cell current rating.
"""
import math
from pathlib import Path
from kipi.dc.solver import CurrentLoad, NetProblem, SolveSettings, VoltageSource, pads_for, run
from kipi.dc.solver.via_barrel import ViaRule
from kipi.sources.kicad_pcb.reader import read_board

PCB = str(Path(__file__).resolve().parents[1] / "Main/Main.kicad_pcb")
snap = read_board(PCB)
print(f"Loaded C5.6 PCB into KiPI FEM solver: tracks={len(snap.tracks)}, vias={len(snap.vias)}, pads={len(snap.pads)}", flush=True)

def solve_dc(label, net, vin, src_spec, loads_spec, h=0.22, temp=25):
    net_full = "/" + net
    def get_ids(spec):
        part, _, pins = spec.partition(".")
        pads = pads_for(snap, net_full, part, pins.split("+") if pins else None)
        assert pads, f"No pads found for {spec} on {net_full}"
        return [p.id for p in pads]
    src = [VoltageSource(src_spec, get_ids(src_spec), vin)]
    loads = [CurrentLoad(k, get_ids(k), v) for k, v in loads_spec.items()]
    cfg = SolveSettings(
        max_edge_mm=h, min_edge_mm=min(0.02, h/5), simplify_mm=min(0.002, h/50),
        rho_ohm_mm=1.724e-5 * (1 + 0.00393 * (temp - 20)),
        via_rules=[ViaRule("any", 0.020)],
    )
    r = run(snap, NetProblem(net_full, src, loads, cfg))
    f = r.fields
    dp = {t.name: [1000.0 * (vin - x) for x in t.v_pads] for t in f.terminals}
    summary = {k: round(max(v), 3) for k, v in dp.items()}
    print(f"  [FEM DC] {label:40s} tris={len(r.mesh.tris):6d} loss={f.summary['power_loss']*1000:6.2f}mW drop_mV={summary}", flush=True)
    return dp, f.summary["power_loss"] * 1000.0

print("\n=== 1. KiPI 4-Layer Finite-Element Copper IR-Drop (Actual C5.6 87x32.5mm Open-Slot PCB) ===", flush=True)
dp_v33, _ = solve_dc("V33 (Q4.3 -> U1 0.8A)", "V33", 3.3, "Q4.3", {"U1": 0.80}, h=0.25)
dp_gnd_u1, _ = solve_dc("GND return (U1.105 0.8A -> U9.2)", "GND", 0.0, "U9.2", {"U1.105": 0.80}, h=0.30)
v33_drop = max(dp_v33["U1"])
v33_loop = v33_drop + abs(min(dp_gnd_u1["U1.105"]))
print(f"    -> V33 copper drop={v33_drop:.2f} mV, total loop={v33_loop:.2f} mV", flush=True)

dp_vaon_rf, _ = solve_dc("VAON (L1.1 -> U3 0.4A + J1 0.04A)", "VAON", 3.33, "L1.1", {"U3.3": 0.40, "J1.11": 0.04}, h=0.22)
dp_vaon_q4, _ = solve_dc("VAON (L1.1 -> Q4.2 0.8A)", "VAON", 3.33, "L1.1", {"Q4.2": 0.80}, h=0.22)

dp_hp, _ = solve_dc("HP 1.2V (L2.2 -> U1 1.0A)", "HP", 1.20, "L2.2", {"U1.26": 0.25, "U1.54": 0.25, "U1.76": 0.25, "U1.91": 0.25}, h=0.18)
dp_gnd_hp, _ = solve_dc("GND return HP (U1.105 1A -> U10.2)", "GND", 0.0, "U10.2", {"U1.105": 1.0}, h=0.30)
hp_loop = max(dp_hp["U1.91"]) + abs(min(dp_gnd_hp["U1.105"]))
print(f"    -> Total HP 1.2V loop drop at U1.91 (1.0A): {hp_loop:.2f} mV", flush=True)

solve_dc("SYS (D1.1 -> U9.4 1.0A)", "SYS", 4.65, "D1.1", {"U9.4": 1.0}, h=0.22)
solve_dc("SYS (Q3.2 -> U9.4 1.0A)", "SYS", 3.80, "Q3.2", {"U9.4": 1.0}, h=0.22)
solve_dc("CELL (F2.2 -> Q3.3 1.0A)", "CELL", 3.80, "F2.2", {"Q3.3": 1.0}, h=0.22)
solve_dc("VBUS (J2.2 -> U8.4 0.6A+D1.2 0.4A)", "VBUS", 5.00, "J2.2", {"U8.4": 0.60, "D1.2": 0.40}, h=0.22)

solve_dc("BAT (J3.1 -> F2.1 1.0A)", "BAT", 3.8, "J3.1", {"F2.1": 1.0})
solve_dc("PN7160 VBAT and UP", "SYS", 3.3,"Q3.2",{"U16.12":.02,"U16.28":.02,"U16.13":.2})
solve_dc("PN7160 TX", "NFC_VDDTX",3,"U16.14",{"U16.18":.1,"U16.22":.1})

dp_g_usb, _ = solve_dc("GND bounce: USB charge 0.6A", "GND", 0.0, "J2.1+3", {"U8.3+9": 0.60, "U13.2": 1e-6, "U14.2": 1e-6}, h=0.30)
dp_g_rf, _  = solve_dc("GND bounce: C6 Radio 0.4A TX", "GND", 0.0, "U9.2", {"U3.49": 0.40, "U13.2": 1e-6, "U14.2": 1e-6}, h=0.30)
rf_gnd = abs(dp_g_rf["U3.49"][0])
print(f"    -> USB 0.6A GND bounce at U13.2={abs(dp_g_usb['U13.2'][0])*1000:.2f} uV, U14.2={abs(dp_g_usb['U14.2'][0])*1000:.2f} uV", flush=True)
print(f"    -> Radio 0.4A GND at U3.49={rf_gnd:.3f} mV, at U13.2={abs(dp_g_rf['U13.2'][0])*1000:.2f} uV", flush=True)

print("\n=== 2. Transient Power-Path & Soft-Start ODE Simulations ===", flush=True)
def sim_soft_start(R17=10e3, C18=100e-9, C_vaon=30e-6, C_v33=60e-6):
    dt = 1e-6; T = 4e-3; steps = int(T / dt)
    v_aon = 3.33; v_v33 = 0.0; v_g = 3.33; i_buck = 0.05
    min_vaon = 3.33; max_inrush = 0.0; t_90 = None
    R15 = 100e3; Vth = 1.05; k_mos = 8.0
    for s in range(steps):
        t = s * dt
        i_gate_pull = (v_g / R17 - (v_aon - v_g) / R15) if t >= 0.1e-3 else -(v_aon - v_g) / R15
        vsg = v_aon - v_g; vsd = max(0.0, v_aon - v_v33)
        if vsg <= Vth: i_ds = 0.0
        else:
            vov = vsg - Vth
            i_ds = min(k_mos * vov * vov, vsd / max(0.065, 1.0 / (2.0 * k_mos * vov)), 15.0)
        i_load_v33 = v_v33 / 25.0
        dv_v33 = (i_ds - i_load_v33) / C_v33
        dv_g = (C18 * dv_v33 - i_gate_pull) / (C18 + 650e-12)
        i_buck_cmd = max(0.0, min(3.0, 0.05 + (3.33 - v_aon) * 18.0))
        i_buck += (i_buck_cmd - i_buck) * (dt / 15e-6)
        dv_aon = (i_buck - 0.05 - i_ds) / C_vaon
        v_aon += dv_aon * dt; v_v33 = min(v_aon, max(0.0, v_v33 + dv_v33 * dt))
        v_g = max(0.0, min(v_aon, v_g + dv_g * dt))
        min_vaon = min(min_vaon, v_aon)
        max_inrush = max(max_inrush, i_ds)
        if t_90 is None and v_v33 >= 0.9 * 3.33: t_90 = (t - 0.1e-3) * 1e3
    return min_vaon, max_inrush * 1000, t_90

min_v, pk_ma, t90 = sim_soft_start(R17=10e3, C18=100e-9)
print(f"  [Soft-Start C5.6] R17=10k+C18=100n: VAON min={min_v:.3f}V (droop={(3.33-min_v)*1000:.1f}mV), peak={pk_ma:.0f}mA, t90={t90:.2f}ms")

def sim_usb_unplug(R14, C4, Vcell=3.60, I_sys=0.45):
    dt = 20e-6; T = 0.6; steps = int(T / dt)
    v_bus = 5.0; v_sys = 4.65; C_sys = 29.6e-6; Vth = 1.05
    t_q3_on = None; min_vsys = 4.65; diode_ms = 0.0
    for s in range(steps):
        t = s * dt
        v_bus *= math.exp(-dt / (R14 * C4))
        vsg = v_sys - v_bus
        if vsg > Vth + 0.5:
            if t_q3_on is None: t_q3_on = t * 1e3
            v_target = Vcell - I_sys * 0.060
        else:
            v_target = Vcell - 0.68
            if v_sys <= v_target + 0.02: diode_ms += dt * 1e3
        if v_sys > v_target: v_sys = max(v_target, v_sys - (I_sys / C_sys) * dt)
        else: v_sys = min(v_target, v_sys + (2.0 / C_sys) * dt)
        min_vsys = min(min_vsys, v_sys)
    return t_q3_on, min_vsys, diode_ms

ton_c53, vmin_c53, dms_c53 = sim_usb_unplug(2e3, 1e-6)
print(f"  [USB Unplug C5.6] R14=2k, C4=1u: Q3 ON={ton_c53:.2f}ms, Vsys_min={vmin_c53:.2f}V, diode={dms_c53:.2f}ms")

print("\n=== 3. Analog RC Filter, U5 and illustrative charger loss ===", flush=True)
fc_rc = 1.0 / (2 * math.pi * 22.0 * 10e-6)
vdrop_av3 = 22.0 * 0.005
print(f"  [AV3 RC LPF] R89=22R + C91=10uF: fc={fc_rc:.1f} Hz (1MHz buck ripple atten ≈ -63 dB), DC drop @5mA={vdrop_av3*1000:.1f} mV")
print("  U8 at 5 V in, 3.7 V cell and 0.60 A would dissipate 0.78 W before thermal regulation.")
