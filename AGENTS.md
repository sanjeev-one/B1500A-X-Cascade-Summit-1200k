# AGENTS.md

## Cursor Cloud specific instructions

### Project overview

This is a **single-file Python project** (`grid_demo.py`) for automating IV measurements on a semiconductor wafer using a Cascade probe station and Keysight B1500A analyzer via GPIB/VISA. See `README.md` for full hardware/software setup details.

### Dependencies

- Python 3.12+ (pre-installed in the VM)
- `pyvisa` and `pyvisa-py` — core runtime dependencies
- `pyvisa-sim` — enables simulated instrument testing without physical hardware
- `flake8`, `pyright` — linting and type checking

All installed via: `pip install pyvisa pyvisa-py pyvisa-sim flake8 pyright`

### Running without physical instruments

The script **cannot** run end-to-end without physical lab equipment (Cascade prober + Keysight B1500A connected via GPIB). In the cloud VM, use the `pyvisa-sim` backend with `sim_devices.yaml` to simulate instrument connectivity. The test script `test_hello_world.py` exercises all core functions (data parsing, contact check, result printing) against simulated instruments.

### Lint & type-check commands

```bash
flake8 grid_demo.py                # Style/lint — expect E221, E201, E501, W292 from existing code
pyright grid_demo.py               # Type check — expect 5 errors from pyvisa Resource type stubs
python3 -c "import py_compile; py_compile.compile('grid_demo.py', doraise=True)"  # Syntax check
```

The flake8 warnings (alignment spacing, line length) and pyright errors (pyvisa `Resource` type stubs lacking `write`/`read` attributes) are pre-existing in the codebase and not introduced by setup.

### Hello-world test

```bash
python3 test_hello_world.py
```

This exercises simulated VISA connections, B1500A data parsing, contact-check logic, and result printing.
