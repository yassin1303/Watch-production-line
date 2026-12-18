# Horology Works — Analog Watch Production Line

A small Python production-line simulation for assembling analog watches. The
operator HMI tracks live output and inspection rejects; the animation shows
parts moving through assembly, timekeeping calibration, final inspection, and
boxing.

## Run the operator interface

```powershell
python hmi.py
```

Use **START PRODUCTION** and **STOP LINE** to control the simulation. The
**LINE SPEED** slider adjusts the running line from standard speed up to 3×;
the change takes effect on the next production stage. The inspection notes
table records rejected components and watches.

## Run the console simulation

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

The project intentionally contains five files, matching the supplied
ball-pen project: this README, three Python scripts, and the generated GIF.
