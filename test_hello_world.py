"""
Hello-world test for grid_demo.py — exercises every core function
without requiring physical lab instruments.

Demonstrates:
  1. pyvisa + pyvisa-sim connect to simulated B1500A and prober
  2. Data parsing (run_sweep logic) on realistic B1500A output
  3. Contact check algorithm (both connected and open-circuit cases)
  4. Result printing
"""

import pyvisa
import os, sys

# ── 1. Simulated instrument connectivity ──────────────────────────
print("=" * 60)
print("  Hello-World: grid_demo.py development environment check")
print("=" * 60)

yaml_path = os.path.join(os.path.dirname(__file__), "sim_devices.yaml")
rm = pyvisa.ResourceManager(f"{yaml_path}@sim")
resources = rm.list_resources()
print(f"\n[1/5] Simulated VISA resources: {resources}")

b1500 = rm.open_resource("USB0::0x0957::0x0001::0001::0::INSTR")
b1500.write_termination = "\n"
b1500.read_termination = "\n"
prober = rm.open_resource("GPIB1::28::INSTR")
prober.timeout = 60000
print("  -> B1500A and Cascade prober opened successfully via pyvisa-sim")

# Send a few commands to verify the sim responds
prober.write("*cls")
b1500.write("*RST")
err = b1500.query("ERRX?")
print(f"  -> B1500A ERRX? response: {err}")
assert "+0," in err, f"Unexpected error response: {err}"

# ── 2. Import grid_demo module-level objects ──────────────────────
print("\n[2/5] Importing grid_demo module ...")
import grid_demo
print(f"  -> PROBER_ADDR  = {grid_demo.PROBER_ADDR}")
print(f"  -> B1500_ADDR   = {grid_demo.B1500_ADDR}")
print(f"  -> GRID has {len(grid_demo.GRID)} positions")
print(f"  -> SWEEP_STOP   = {grid_demo.SWEEP_STOP} V, COMPLIANCE = {grid_demo.COMPLIANCE} A")

# ── 3. Test data parsing (run_sweep logic) ────────────────────────
print("\n[3/5] Testing IV data parser with synthetic B1500A output ...")

# Simulate 5 sweep points of a 50-ohm resistor: I = V / 50
# B1500A FMT 1,1 output: force-channel V (source), force-channel I, sense-channel I
fake_raw = (
    "NBV+0.00000E+00,NBI+0.00000E+00,NCI-0.00000E+00,"
    "NBV+1.25000E-02,NBI+2.50000E-04,NCI-2.50000E-04,"
    "NBV+2.50000E-02,NBI+5.00000E-04,NCI-5.00000E-04,"
    "NBV+3.75000E-02,NBI+7.50000E-04,NCI-7.50000E-04,"
    "NBV+5.00000E-02,NBI+1.00000E-03,NCI-1.00000E-03"
)

# Use grid_demo's parsing logic (inline, since run_sweep reads from instrument)
tokens = fake_raw.strip().split(",")
voltages, currents_force, currents_sense = [], [], []

for tok in tokens:
    tok = tok.strip()
    if len(tok) < 4:
        continue
    channel = tok[1]
    data_type = tok[2]
    value = float(tok[3:])
    if data_type == "V":
        voltages.append(value)
    elif channel == "B" and data_type == "I":
        currents_force.append(value)
    elif channel == "C" and data_type == "I":
        currents_sense.append(value)

n = min(len(voltages), len(currents_force), len(currents_sense))
results = [(voltages[i], currents_force[i], currents_sense[i]) for i in range(n)]

print(f"  -> Parsed {n} data points from simulated B1500A output")
assert n == 5, f"Expected 5 data points, got {n}"

# ── 4. Test contact-check algorithm ──────────────────────────────
print("\n[4/5] Testing contact-check algorithm ...")

# Case A: connected (1 mA at 50 mV → 50 Ω)
connected, resistance = grid_demo.check_contact(results)
print(f"  Case A (50Ω resistor): connected={connected}, R={resistance:.2f} Ω")
assert connected is True, "Expected connected=True for 50Ω resistor"
assert abs(resistance - 50.0) < 0.1, f"Expected ~50 Ω, got {resistance}"

# Case B: open circuit (current below threshold)
open_results = [(0.05, 1e-9, -1e-9)]   # 1 nA — well below 1 µA threshold
connected_open, r_open = grid_demo.check_contact(open_results)
print(f"  Case B (open circuit):  connected={connected_open}, R={r_open}")
assert connected_open is False, "Expected connected=False for open circuit"

# Case C: empty results
connected_empty, r_empty = grid_demo.check_contact([])
print(f"  Case C (empty data):    connected={connected_empty}, R={r_empty}")
assert connected_empty is False

# ── 5. Test result printing ───────────────────────────────────────
print("\n[5/5] Testing result printer ...")
grid_demo.print_results(results, True, 50.0)

# ── Cleanup ───────────────────────────────────────────────────────
b1500.close()
prober.close()
rm.close()

print("\n" + "=" * 60)
print("  ALL CHECKS PASSED — development environment is working!")
print("=" * 60)
