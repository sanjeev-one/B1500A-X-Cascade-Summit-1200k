"""
metal_grid.py — 2×2 Wafer Grid Sweep with Contact Check
=========================================================
This script does two things:
  1. Moves a Cascade probe station through a 2×2 grid of devices.
  2. At each device, runs a quick IV sweep on the B1500A to check
     whether the SMU probes are making good contact with the metal.

How it decides "connected" vs "not connected":
  - A small voltage (0 → 50 mV) is swept across the device.
  - If measurable current flows (above a noise threshold), the probes
    are in contact and we report the resistance.
  - If current is negligible, the probes are likely open / not touching.

Equipment setup:
  - Cascade probe station on GPIB0::28
  - Keysight B1500A on USB
  - SMU in slot 2 (channel 2) → forces voltage (probe tip 1)
  - SMU in slot 3 (channel 3) → forces 0 V ground return (probe tip 2)
"""

import pyvisa
import time

# =============================================================================
# USER SETTINGS — adjust these to match your setup
# =============================================================================

PROBER_ADDR   = "GPIB1::28::INSTR"          # GPIB address of Cascade prober
B1500_ADDR    = "USB0::0x0957::0x0001::0001::0::INSTR"  # USB address of B1500A

CH_FORCE      = 2          # B1500A channel that sweeps voltage (slot 2)
CH_SENSE      = 3          # B1500A channel held at 0 V as ground (slot 3)

SWEEP_START   = 0.0        # Sweep start voltage (V)
SWEEP_STOP    = 0.05       # Sweep stop voltage (V)  — 50 mV is safe for metals
SWEEP_STEPS   = 25         # Number of voltage steps
COMPLIANCE    = 0.01       # Current compliance limit (A) — 10 mA

# Minimum current (A) at the last sweep point to count as "connected".
# Anything below this is treated as noise / open circuit.
CONTACT_THRESHOLD = 1e-6   # 1 µA

DELAY_AFTER_MOVE = 1.0     # Seconds to wait after prober moves (let probes settle)

# 2×2 grid: list of (relative_x, relative_y, label) moves.
# The first entry is (0,0) meaning "measure here first, don't move."
# All distances are in microns.
GRID = [
    (   0,     0,  "Top-Left (Device 1) — start position"),
    ( 500,     0,  "Top-Right (Device 2)"),
    (   0,  -500,  "Bottom-Right (Device 3)"),
    (-500,     0,  "Bottom-Left (Device 4)"),
]

# After the last device, move back to start
RETURN_MOVE = (0, 500, "Returning to start")


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def connect_instruments():
    """Open VISA connections to the prober and B1500A."""
    rm = pyvisa.ResourceManager()

    prober = rm.open_resource(PROBER_ADDR)
    prober.timeout = 60000          # 60 s — prober moves can be slow
    prober.write("*cls")            # Clear any old status/errors

    b1500 = rm.open_resource(B1500_ADDR)
    b1500.timeout = 5000
    b1500.write_termination = "\n"
    b1500.read_termination = "\n"

    # Reset B1500A to a known state
    b1500.write("*RST")
    time.sleep(0.5)

    return rm, prober, b1500


def setup_sweep(b1500):
    """
    Configure the B1500A for a staircase voltage sweep.
    This only needs to be done once — the same settings are reused
    at every device.
    """
    # Enable the two SMU channels
    b1500.write(f"CN {CH_FORCE},{CH_SENSE}")

    # Output format: FMT 1,1 → include channel/type headers + source data
    b1500.write("FMT 1,1")

    # Measurement mode 2 = staircase sweep; measure current on both channels
    b1500.write(f"MM 2,{CH_FORCE},{CH_SENSE}")

    # Force channel: linear staircase sweep (mode 1), auto-range (0)
    b1500.write(
        f"WV {CH_FORCE},1,0,"
        f"{SWEEP_START},{SWEEP_STOP},{SWEEP_STEPS},{COMPLIANCE}"
    )

    # Sense channel: constant 0 V, auto-range, same compliance
    b1500.write(f"DV {CH_SENSE},0,0,{COMPLIANCE}")

    # Verify no setup errors
    err = b1500.query("ERRX?")
    if "+0," not in err:
        raise RuntimeError(f"B1500A setup error: {err}")
    print("  B1500A sweep configured — no errors.")


def run_sweep(b1500):
    """
    Execute one IV sweep and return parsed results as a list of
    (voltage, current_force, current_sense) tuples.
    """
    b1500.timeout = 30000       # Longer timeout while sweep runs
    b1500.write("XE")           # Start the sweep
    raw = b1500.read()          # Read all data in one line
    b1500.timeout = 5000        # Restore normal timeout

    # Check for measurement errors
    err = b1500.query("ERRX?")
    if "+0," not in err:
        print(f"  WARNING — measurement error: {err}")

    # --- Parse the comma-separated raw string ---
    # Each token looks like "NAI+1.234E-03" where:
    #   [0]   = status flag  (N=normal, C=compliance, E=end-of-data, etc.)
    #   [1]   = channel ID   (A=ch1, B=ch2, C=ch3, ...)
    #   [2]   = data type    (I=current, V=voltage)
    #   [3:]  = numeric value
    tokens = raw.strip().split(",")

    voltages = []
    currents_force = []
    currents_sense = []

    for tok in tokens:
        tok = tok.strip()
        if len(tok) < 4:
            continue

        # Channel B = ch2 (force), Channel C = ch3 (sense)
        channel = tok[1]
        data_type = tok[2]
        value = float(tok[3:])

        if data_type == "V":                # Voltage reading
            voltages.append(value)
        elif channel == "B" and data_type == "I":   # Force-side current
            currents_force.append(value)
        elif channel == "C" and data_type == "I":   # Sense-side current
            currents_sense.append(value)

    # Zip into neat rows
    n = min(len(voltages), len(currents_force), len(currents_sense))
    results = []
    for i in range(n):
        results.append((voltages[i], currents_force[i], currents_sense[i]))

    return results


def check_contact(results):
    """
    Look at the last measurement point to decide if the probes
    are making contact.

    Returns (connected: bool, resistance: float or None).
    """
    if not results:
        return False, None

    voltage, current, _ = results[-1]

    if abs(current) < CONTACT_THRESHOLD:
        return False, None

    resistance = abs(voltage / current)
    return True, resistance


def print_results(results, connected, resistance):
    """Print a short summary table and the contact verdict."""
    print(f"\n  {'Voltage (mV)':>14}  {'I_force (mA)':>14}  {'I_sense (mA)':>14}")
    print(f"  {'─' * 14}  {'─' * 14}  {'─' * 14}")

    # Print every 5th point to keep output brief (plus the last point)
    for i, (v, i_f, i_s) in enumerate(results):
        if i % 5 == 0 or i == len(results) - 1:
            print(f"  {v*1000:14.3f}  {i_f*1000:14.5f}  {i_s*1000:14.5f}")

    if connected:
        print(f"\n  ✓ CONNECTED — Resistance ≈ {resistance:.2f} Ω")
    else:
        print(f"\n  ✗ NOT CONNECTED — current below {CONTACT_THRESHOLD*1e6:.1f} µA threshold")


def move_prober(prober, dx, dy):
    """Send a relative move command to the Cascade prober."""
    cmd = f":mov:rel 2 {dx} {dy} 0"
    prober.write(cmd)
    time.sleep(DELAY_AFTER_MOVE)    # Wait for probes to land and settle


# =============================================================================
# MAIN ROUTINE
# =============================================================================

def main():
    print("=" * 60)
    print("  Metal Contact Check — 2×2 Grid Sweep")
    print("=" * 60)

    rm, prober, b1500 = connect_instruments()
    print("\nInstruments connected.\n")

    setup_sweep(b1500)

    # ---- Step through each device in the grid ----
    for i, (dx, dy, label) in enumerate(GRID):
        device_num = i + 1
        print(f"\n{'─' * 60}")
        print(f"  Device {device_num}: {label}")
        print(f"{'─' * 60}")

        # Move the prober (skip move for the first device — we're already there)
        if i > 0:
            print(f"  Moving prober by ({dx}, {dy}) µm ...")
            move_prober(prober, dx, dy)
        else:
            print("  Already at start position — no move needed.")

        # Run the IV sweep and check contact
        print("  Running IV sweep ...")
        results = run_sweep(b1500)
        connected, resistance = check_contact(results)
        print_results(results, connected, resistance)

    # ---- Return to start position ----
    dx, dy, label = RETURN_MOVE
    print(f"\n{'─' * 60}")
    print(f"  {label}")
    print(f"{'─' * 60}")
    print(f"  Moving prober by ({dx}, {dy}) µm ...")
    move_prober(prober, dx, dy)

    # ---- Clean up ----
    b1500.write("CL")          # Disable all SMU outputs
    print("\n" + "=" * 60)
    print("  Done. All outputs disabled.")
    print("=" * 60)

    b1500.close()
    prober.close()
    rm.close()


if __name__ == "__main__":
    main()