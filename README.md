# PravaahForge

A Windows desktop app for designing **sewer** and **water supply** networks, from the road layout to the detailed
project report (DPR) workbook. The page works in **Hindi and English**.

## What it does

- **Network:** read a road layout from a KML / KMZ or a network from a DXF drawing, check and repair it on the map,
  ground levels from spot levels, a flat level or the drawing.
- **Sewer:** population and flows by stage, zoning options with their costs, design of every sewer (size, slope,
  depth), pumping stations and rising mains, the DPR workbook with live formulas, DXF / PDF drawings.
- **Water:** operation zones and DMAs, OHT and CWR capacities, the distribution design and its hydraulics, a
  simulation (steady state and hour by hour), tube wells and their rising mains, Intze overhead tank design and
  drawings, the DPR workbook with live formulas.
- Every result stays editable: the rates and settings are JSON files, the DPR sheets are laid out by JSON specs.

## Install

Download `PravaahForge_Setup_<version>.exe` from the
[Releases](../../releases) page and run it. On the first start the app asks for a master folder where all its
projects and outputs are kept.

The setup is not code-signed: Windows SmartScreen may ask once before it runs.

## Run from the source

Python 3.10 or later on Windows (the setup is built with 3.12):

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py
```

`python -m sewer` or `python -m water` starts one program's page on its own (in the browser).

## Tests

```powershell
.venv\Scripts\python.exe -m pytest -q
```

`tools/dpr_golden.py` compares every cell of the DPR workbooks of sample projects (value, format, fill, font,
border, merges, widths, heights, page setup) with a saved copy: `python tools/dpr_golden.py water save`, then
`... water check` after a change.

## Build

`build_exe.bat` makes the app with PyInstaller (`PravaahForge.spec`); `build_setup.bat` makes the setup with
Inno Setup 6 (`installer/PravaahForge.iss`), its version from `launcher/about.py`.

## Layout

```
sewer/      the sewer program (its own core, engine, network, data, outputs, page, rules, decisions)
water/      the water program - the same layout, its own copy (+ intze/)
launcher/   the start page and the update check
tests/  tools/  samples/
```

Sewer and water are separate programs: neither uses the other's code.

## License

GPL-3.0 - see [LICENSE](LICENSE).

## Credits

- Aurobindoji - the engineering requirements, design decisions, reference data and testing.
- Claude (Anthropic) - written together with Aurobindoji, as an AI coding assistant.
