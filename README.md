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

## Docker and Grafana E10 monitoring

The watch E10 stack runs a simulated watch-line telemetry producer in a Docker
container named `watch`, stores samples in InfluxDB, and automatically
provisions a Grafana dashboard with eight time-series panels: boxed watches,
rejects, first-pass yield, production rate, line speed, timekeeping error,
calibration-bench temperature, and line state.

1. Copy `e10/.env.example` to `e10/.env` and set unique values for all three
   passwords/tokens.
2. Open a terminal in `e10` and start the services:

   ```powershell
   docker compose up -d --build
   ```

3. Open Grafana at `http://localhost:13000` (or the configured `GRAFANA_PORT`),
   sign in as `admin` using the password from `e10/.env`, and open the
   **Watch Production Line** dashboard.

InfluxDB is available at `http://localhost:18086` (or the configured
`INFLUXDB_PORT`). Stop services without deleting stored data with
`docker compose down` from `e10`.
