# Horology Works — Analog Watch Production Line

A Python simulation of an analog-watch production line. The line builds a
watch from six components, calibrates its timekeeping, performs final
inspection, and boxes each passing watch.

## Operator interface

```powershell
python hmi.py
```

Use **START PRODUCTION** and **STOP LINE** to control the line. The **LINE
SPEED** slider adjusts active production from standard speed up to 3×. The
inspection notes table records rejected components and watches.

## MES work-order interface

```powershell
python mes_hmi.py
```

The MES interface supports queued watch orders, configurable component
variants and quantities, saved recipes, live production and yield metrics, a
shared quality-rejection log, and component genealogy (variant, machine,
timestamp, and work order). Orders run one at a time and advance automatically
when their target is met. Its **LINE SPEED** control adjusts the active order
up to 3×. Click **Download Report** to save a CSV containing work-order
production/yield totals, rejection details, and watch-component genealogy.

## Console simulation

```powershell
python prod.py
```

## Generate the production animation

The animation requires Matplotlib and Pillow:

```powershell
python -m pip install matplotlib pillow
python anim.py
```

This writes `watch_production_line.gif` next to `anim.py`.

The project contains eight files, matching the supplied MES branch: this
README, six Python modules, and the generated watch animation.
