# Cascade Probe Station + Keysight B1500A — Setup Guide

This guide walks you through setting up automated IV measurements using a **Cascade probe station** and a **Keysight B1500A Semiconductor Parameter Analyzer**, controlled from a single Python script. By the end, you'll be able to move probes across a wafer and measure devices automatically.

---

## What the Equipment Does

The **Cascade probe station** is a motorized stage that holds your chip and moves it under a set of needle probes. You can tell it to step across a grid of devices without touching anything by hand.

The **Keysight B1500A** is the measurement brain. It has **embedded Windows** running internally, but you don't need to interact with that directly — you control it remotely from the Cascade computer over a GPIB connection. It contains plug-in modules (SMUs, WGFMUs, CMUs) that force voltage or current through your device and measure what comes back. In this setup we use two **SMU** (Source Measure Unit) modules: one sweeps a voltage, the other sits at 0 V as the ground return.

The **Python script** (`metal_grid.py`) runs on the Cascade computer and ties them together: move the stage → measure → move again → measure → repeat.

---

## How the Communication Works (GPIB and SCPI Basics)

### GPIB (the physical bus)

[Good video explainer](https://www.youtube.com/watch?v=EEtETGfL_VE)

GPIB (General Purpose Interface Bus) is a cable standard for connecting lab instruments. Each instrument on the bus gets a unique **address number** (0–30). In this setup the Cascade prober is set to **address 28**.

A **GPIB-to-USB adapter cable** connects the B1500A to the Cascade computer: the GPIB end plugs into the B1500A's rear-panel GPIB port, and the USB end plugs into a USB port on the Cascade computer. The Cascade computer (where Python runs) uses this adapter to send commands to the B1500A.

The full VISA resource string for the Cascade prober looks like `GPIB0::28::INSTR`, where `GPIB0` is the adapter/bus number and `28` is the instrument address. The B1500A appears as `USB0::0x0957::0x0001::0001::0::INSTR`.

### SCPI (the language)

SCPI (Standard Commands for Programmable Instruments) is a text-based command language. You send a string like `*IDN?` and the instrument sends back its name. Commands ending in `?` are queries (they expect a response); commands without `?` are actions.

The B1500A uses a variant called **FLEX commands** rather than pure SCPI. The syntax is different (e.g., `WV` for a voltage sweep, `DV` for a DC voltage, `XE` to execute), but the concept is the same: you send text strings and read text responses over the bus.

### PyVISA (the Python library)

PyVISA is the Python wrapper that handles all of this. The pattern is always the same:

```python
import pyvisa
rm = pyvisa.ResourceManager()                # Find all instruments
inst = rm.open_resource("GPIB0::28::INSTR")  # Connect to one
inst.write("SOME_COMMAND")                    # Send a command
response = inst.query("SOME_QUERY?")          # Send a query and read the reply
```

---

## Physical Connections

The B1500A has **embedded Windows** running internally — its measurement hardware (SMUs, CMU, WGFMU) connects to that internal PC over an internal USB bus. However, you do **not** run Python on the B1500A. Instead, you run Python on the **Cascade computer** (the separate PC that controls the probe station).

A **GPIB-to-USB adapter cable** links the two systems: the GPIB end plugs into the B1500A's rear-panel GPIB port, and the USB end plugs into a USB port on the Cascade computer.

```
┌──────────────────────────────────────────────┐
│            Keysight B1500A                    │
│                                              │
│  ┌────────────┐  internal USB  ┌──────────┐  │
│  │ SMU / CMU  │ ◄────────────► │ Embedded │  │
│  │  modules   │  (no cable)    │ Windows  │  │
│  └────────────┘                └──────────┘  │
│                                              │
│                          GPIB port (rear)    │
└──────────────────────────────┼───────────────┘
                               │ GPIB cable
                               │
                    ┌──────────┴──────────┐
                    │  GPIB-to-USB adapter │
                    │  (e.g. 82357B)       │
                    └──────────┬──────────┘
                               │ USB
                    ┌──────────┴──────────────────┐
                    │      Cascade Computer        │
                    │   (runs Python + controls    │
                    │    the probe station)         │
                    │                              │
                    │   Also runs:                 │
                    │   - Keysight Connection Expert│
                    │   - Nucleus (Cascade SW)      │
                    └──────────┬──────────────────┘
                               │ (direct connection)
                    ┌──────────┴──────────┐
                    │   Cascade Prober     │
                    │   (GPIB address 28)  │
                    └─────────────────────┘
```

1. **B1500A → Cascade computer**: A GPIB-to-USB adapter cable. The GPIB end plugs into the B1500A's GPIB port on the back panel. The USB end plugs into a USB port on the Cascade computer. Through this connection, the Cascade computer can send FLEX commands to the B1500A. It appears in VISA as `USB0::0x0957::0x0001::0001::0::INSTR`.

2. **Cascade prober → Cascade computer**: The Cascade computer directly controls the prober (it's the prober's own dedicated PC). The prober appears on the GPIB bus at address 28, showing up as `GPIB0::28::INSTR` (or `GPIB1::28` depending on adapter numbering).

3. **Probe tips → B1500A**: Two triax/coax cables run from the B1500A's SMU outputs (slots 2 and 3 on the front panel) down to the probe tip holders on the Cascade station.

---

## Software Setup

Everything below is done on the **Cascade computer** (the PC that controls the probe station — this is also where you run Python scripts).

### 1. Keysight IO Libraries Suite

Download and install from Keysight's website onto the Cascade computer. This gives you:

- **IO Libraries Suite** — the VISA drivers that let PyVISA talk to instruments.
- **Keysight Connection Expert** — a GUI to verify instruments are visible.

### 2. Close EasyEXPERT

**This is critical.** EasyEXPERT is Keysight's GUI for the B1500A. If it's running (on the B1500A's embedded Windows) it takes exclusive control of the instrument and your Python script may fail to connect. Close it completely — make sure no window of it is open at all.

### 3. Verify instruments in Connection Expert

Open Keysight Connection Expert on the Cascade computer and confirm you see:

- The **B1500A** at its USB/GPIB address (after adding the instrument through the USB-to-GPIB adapter connection).
- The **Cascade prober** at GPIB address 28 — click "Add instrument" at address 28 and it should pop up as Cascade.

If the Cascade doesn't appear, try rebooting the Nucleus software on the Cascade computer and restarting the probe station.

### 4. Install Python dependencies

Open a command prompt on the Cascade computer and run:

```
pip install pyvisa pyvisa-py
```

If you're using the Keysight IO Libraries as your VISA backend (recommended), `pyvisa-py` is optional — PyVISA will use the Keysight backend automatically.

### 5. Quick sanity check

Run this in Python on the Cascade computer to confirm both instruments respond:

```python
import pyvisa
rm = pyvisa.ResourceManager()

# List everything visible
print(rm.list_resources())

# Test B1500A
b1500 = rm.open_resource("USB0::0x0957::0x0001::0001::0::INSTR")
b1500.write_termination = "\n"
b1500.read_termination = "\n"
print("B1500A:", b1500.query("*IDN?"))

# Test Cascade
prober = rm.open_resource("GPIB0::28::INSTR")
prober.write("*cls")
print("Cascade: connected (no error)")
```

---

## Loading and Aligning Your Chip on the Cascade

### Load your chip

Place your chip on the vacuum chuck and turn on the vacuum to hold it in place. Use the microscope to navigate to your first device and lower the probes onto the contact pads.

### Align wafer theta (rotation correction)

If your device grid is slightly rotated relative to the stage axes, the prober will drift off-target as it steps across devices. Fix this with theta alignment:

1. Click the **Align Wafer** icon on the Cascade toolbar.
2. Select **Standard** mode.
3. Navigate to a recognizable feature on the **left** side of your chip and click to set **Point 1**.
4. Move along the **same horizontal row** to a recognizable feature on the **right** side of the chip and click to set **Point 2**.
5. The software calculates the rotation angle from these two points and corrects for it.

Both points must be on the same horizontal line (same row of devices, same edge, etc.). The further apart the points are, the more accurate the correction.

After alignment, when the script sends relative move commands like "move 500 µm in X," the stage accounts for the theta offset so you land on the correct device.

---

## What the Code Does

The script `metal_grid.py` follows this flow:

```
Connect to both instruments
        │
Configure B1500A sweep (once)
        │
  ┌─────┴──────────────────────────┐
  │  For each device in the grid:  │
  │    1. Move the Cascade stage   │
  │    2. Run an IV sweep          │
  │    3. Parse the raw data       │
  │    4. Check: did current flow? │
  │    5. Print CONNECTED / NOT    │
  └─────┬──────────────────────────┘
        │
Return stage to start position
        │
Disable SMU outputs and close
```

### Key B1500A commands used

| Command | What it does |
|---|---|
| `*RST` | Reset to factory defaults |
| `CN 2,3` | Enable (turn on) channels 2 and 3 |
| `FMT 1,1` | Set output format to include channel IDs and source data |
| `MM 2,2,3` | Set measurement mode to staircase sweep, measure channels 2 and 3 |
| `WV 2,1,0,0,0.05,25,0.01` | Channel 2: linear sweep, auto-range, 0→50 mV, 25 steps, 10 mA compliance |
| `DV 3,0,0,0.01` | Channel 3: force 0 V (ground), auto-range, 10 mA compliance |
| `XE` | Execute the sweep |
| `ERRX?` | Read the last error (returns `+0,"No Error."` if everything is fine) |
| `CL` | Disable all channel outputs (safe state) |

### Key Cascade command used

| Command | What it does |
|---|---|
| `:mov:rel 2 X Y 0` | Move the chuck by (X, Y) microns relative to current position |

### How the contact check works

After each sweep the script looks at the current measured at the highest voltage point. If the current exceeds 1 µA (`CONTACT_THRESHOLD`), it's clearly flowing through metal, so the probes are in contact. The script calculates resistance as R = V / I and prints it. If the current is below the threshold, the probes are likely lifted or misaligned.

### How to read the raw data

The B1500A returns a comma-separated string. Each token looks like `NBI+1.234E-03`:

| Character | Meaning |
|---|---|
| Position 0: `N` | Status flag — `N` = normal, `C` = compliance hit, `E` = end of data |
| Position 1: `B` | Channel — `A` = slot 1, `B` = slot 2, `C` = slot 3, etc. |
| Position 2: `I` | Data type — `I` = current, `V` = voltage |
| Position 3+: `+1.234E-03` | The numeric value (in Amps or Volts) |

---

## Configurable Settings

All user-adjustable parameters are at the top of `metal_grid.py`:

| Setting | Default | What to change it for |
|---|---|---|
| `PROBER_ADDR` | `GPIB0::28::INSTR` | Change `GPIB0` to `GPIB1` if your adapter is on a different bus number |
| `B1500_ADDR` | `USB0::0x0957::...` | Shouldn't need to change unless you have multiple B1500As |
| `CH_FORCE` / `CH_SENSE` | 2 / 3 | Change if your SMUs are in different slots |
| `SWEEP_STOP` | 0.05 (50 mV) | Increase for higher-resistance samples, decrease for sensitive devices |
| `COMPLIANCE` | 0.01 (10 mA) | Lower this to protect delicate devices |
| `CONTACT_THRESHOLD` | 1e-6 (1 µA) | Raise if you get false positives from noise |
| `GRID` | 2×2, 500 µm spacing | Edit the list of (x, y, label) tuples for your device layout |
| `DELAY_AFTER_MOVE` | 1.0 s | Increase if probes need more time to settle |

---

## Troubleshooting

**"Timeout expired" error on any query**
The instrument didn't understand the command, so it never replied. Check spelling. Remember the B1500A uses FLEX commands, not standard SCPI (e.g., `UNT?` not `MX?`).

**`ERRX?` returns "Incorrect parameter value"**
One of the command arguments is wrong. Common mistake: passing a step size instead of a step count to `WV`. The 6th argument must be an integer number of steps.

**B1500A won't connect at all**
Make sure EasyEXPERT is fully closed on the B1500A's embedded Windows (no windows open at all). Also verify the GPIB-to-USB adapter cable is connected: GPIB end into the B1500A's rear panel, USB end into the Cascade computer.

**Cascade doesn't appear in Connection Expert**
Reboot the Nucleus software on the Cascade computer and restart the probe station. Check that the GPIB cable is firmly seated in the B1500A's GPIB port and that the USB end of the adapter is plugged into the Cascade computer. Try adding the instrument manually at address 28.

**Probes drift off-target after a few moves**
Re-run the theta alignment (Align Wafer → Standard → two points on the same horizontal line). Small rotational errors compound over multiple steps.

**Current reads near zero even though probes look like they're touching**
Check that both triax cables are connected to the correct SMU outputs (slots 2 and 3). Make sure the probe tips are actually making contact — try increasing the over-travel slightly.

---

## Installed Modules Reference

The `UNT?` query on this specific B1500A returns:

```
B1530A,0;B1511B,1;B1511B,1;B1511B,1;B1511B,1;B1520A,0;0,0;0,0;0,0;0,0
```

| Slot | Module | Type | Used in this script? |
|---|---|---|---|
| 1 | B1530A | WGFMU (Waveform Generator/Fast Measurement Unit) | No |
| 2 | B1511B | MPSMU (Medium Power SMU) | Yes — force channel |
| 3 | B1511B | MPSMU (Medium Power SMU) | Yes — sense/ground channel |
| 4 | B1511B | MPSMU | Available spare |
| 5 | B1511B | MPSMU | Available spare |
| 6 | B1520A | CMU (Capacitance Measurement Unit) | No |
| 7–10 | Empty | — | — |
