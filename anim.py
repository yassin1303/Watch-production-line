"""
Animated companion to the analog watch production line.

Run with: python anim.py
The animation is saved beside this script as watch_production_line.gif.
"""

from pathlib import Path
import random

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.patches import Circle, FancyBboxPatch


random.seed(42)

COMPONENT_TYPES = ["case", "dial", "movement", "hands", "crystal", "strap"]
COLORS = {
    "case": "#c38b4a",
    "dial": "#72a2ad",
    "movement": "#a7a77b",
    "hands": "#cd8058",
    "crystal": "#88c0b9",
    "strap": "#a67a5e",
    "watch": "#e4bd70",
}
X_MAKER, X_QC, X_BIN = 1.7, 3.8, 5.9
X_ASSEMBLY, X_RATE, X_FINAL = 8.2, 10.4, 12.0
X_PACK, X_SHIPPED = 13.8, 15.5
LANE_Y = {
    "case": 11.0,
    "dial": 9.2,
    "movement": 7.4,
    "hands": 5.6,
    "crystal": 3.8,
    "strap": 2.0,
}
CENTER_Y = 6.5
SPEED = 0.14
TOTAL_FRAMES = 260

fig, ax = plt.subplots(figsize=(13, 7), dpi=80)
ax.set_xlim(0, 17)
ax.set_ylim(0, 13)
ax.set_aspect("equal")
ax.axis("off")
fig.patch.set_facecolor("#14252a")
ax.set_facecolor("#14252a")

ax.text(
    8.5, 12.45, "HOROLOGY WORKS",
    ha="center", fontsize=11, weight="bold", color="#d5a56e",
)
ax.text(
    8.5, 11.9, "Analog Watch  /  Assembly & Calibration",
    ha="center", fontsize=17, weight="bold", color="#f0eadc",
)


def draw_station(x, y, width, height, label, face, edge="#60736f"):
    station = FancyBboxPatch(
        (x - width / 2, y - height / 2), width, height,
        boxstyle="round,pad=0.07,rounding_size=0.12",
        facecolor=face, edgecolor=edge, linewidth=1.2, zorder=2,
    )
    ax.add_patch(station)
    ax.text(
        x, y, label, ha="center", va="center",
        fontsize=8, weight="bold", color="#203136", zorder=3,
    )


for component in COMPONENT_TYPES:
    y = LANE_Y[component]
    ax.text(
        0.2, y, component.upper(), ha="left", va="center",
        fontsize=7, weight="bold", color=COLORS[component],
    )
    draw_station(X_MAKER, y, 1.3, 0.8, "MAKE", "#e7d6b7")
    draw_station(X_QC, y, 1.0, 0.8, "QC", "#bad0c9")
    draw_station(X_BIN, y, 1.0, 0.8, "CELL", "#d9d4b8")
    ax.plot(
        [X_MAKER + 0.65, X_BIN - 0.5], [y, y],
        color="#526662", linewidth=1, zorder=1,
    )
    ax.plot(
        [X_BIN + 0.5, X_ASSEMBLY - 1.0], [y, CENTER_Y],
        color="#526662", linewidth=1, zorder=1,
    )

draw_station(X_ASSEMBLY, CENTER_Y, 1.7, 4.5, "ASSEMBLY", "#d9c098")
draw_station(X_RATE, CENTER_Y, 1.35, 1.0, "RATE\nTEST", "#b8d2c8")
draw_station(X_FINAL, CENTER_Y, 1.35, 1.0, "FINAL\nQC", "#b8d2c8")
draw_station(X_PACK, CENTER_Y, 1.3, 1.0, "BOX", "#d8c49c")
draw_station(X_SHIPPED, CENTER_Y, 1.45, 4.5, "READY\nTO SHIP", "#d5d9c1")

for start, end in (
    (X_ASSEMBLY, X_RATE),
    (X_RATE, X_FINAL),
    (X_FINAL, X_PACK),
    (X_PACK, X_SHIPPED),
):
    ax.plot(
        [start + 0.85, end - 0.65], [CENTER_Y, CENTER_Y],
        color="#526662", linewidth=1, zorder=1,
    )

counter_text = ax.text(
    8.5, 0.45, "", ha="center", fontsize=9, weight="bold",
    color="#e3d8c3",
)
bin_labels = {
    component: ax.text(
        X_BIN, LANE_Y[component] - 0.48, "",
        ha="center", fontsize=7, color="#e3d8c3",
    )
    for component in COMPONENT_TYPES
}

items: list[dict] = []
bins = {component: 0 for component in COMPONENT_TYPES}
spawn_timers = {
    component: random.randint(0, 15) for component in COMPONENT_TYPES
}
arrivals_at_assembly = 0
counters = {
    "made": {component: 0 for component in COMPONENT_TYPES},
    "tested": 0,
    "rejected": 0,
    "shipped": 0,
}
frame_artists: list = []
shipped_marks: list = []


def step_components(to_remove):
    global arrivals_at_assembly
    for item in items:
        if item["kind"] != "component":
            continue
        stage = item["stage"]
        if stage == "to_qc":
            item["x"] += SPEED
            if item["x"] >= X_QC:
                item["stage"] = "falling" if item["defective"] else "to_bin"
        elif stage == "to_bin":
            item["x"] += SPEED
            if item["x"] >= X_BIN:
                bins[item["type"]] += 1
                to_remove.append(item)
        elif stage == "falling":
            item["y"] -= SPEED * 1.4
            if item["y"] < 0.2:
                counters["rejected"] += 1
                to_remove.append(item)
        elif stage == "to_assembly":
            tx, ty = X_ASSEMBLY - 0.7, CENTER_Y
            dx, dy = tx - item["x"], ty - item["y"]
            distance = (dx * dx + dy * dy) ** 0.5
            if distance < SPEED:
                arrivals_at_assembly += 1
                to_remove.append(item)
            else:
                item["x"] += SPEED * dx / distance
                item["y"] += SPEED * dy / distance


def step_watches(to_remove):
    next_stage = {
        "to_rate": ("to_final", X_RATE),
        "to_final": ("to_pack", X_FINAL),
        "to_pack": ("to_shipped", X_PACK),
        "to_shipped": ("done", X_SHIPPED),
    }
    for item in items:
        if item["kind"] != "watch":
            continue
        stage = item["stage"]
        next_name, target = next_stage[stage]
        item["x"] += SPEED
        if item["x"] < target:
            continue
        if stage == "to_rate":
            counters["tested"] += 1
            if item["rate_defect"]:
                counters["rejected"] += 1
                to_remove.append(item)
                continue
        elif stage == "to_final" and item["defective"]:
            counters["rejected"] += 1
            to_remove.append(item)
        elif next_name == "done":
            counters["shipped"] += 1
            column = (counters["shipped"] - 1) % 4
            row = (counters["shipped"] - 1) // 4
            mark = Circle(
                (X_SHIPPED - 0.35 + column * 0.22, CENTER_Y - 0.65 - row * 0.28),
                0.075, facecolor=COLORS["watch"], edgecolor="#384a44",
                linewidth=0.7, zorder=4,
            )
            ax.add_patch(mark)
            shipped_marks.append(mark)
            to_remove.append(item)
        else:
            item["stage"] = next_name


def maybe_spawn_components():
    for component in COMPONENT_TYPES:
        spawn_timers[component] -= 1
        if spawn_timers[component] <= 0:
            counters["made"][component] += 1
            items.append({
                "type": component,
                "kind": "component",
                "x": X_MAKER,
                "y": LANE_Y[component],
                "defective": random.random() < 0.05,
                "stage": "to_qc",
            })
            spawn_timers[component] = random.randint(22, 38)


def maybe_dispatch_assembly(frame):
    in_flight = sum(
        1 for item in items
        if item["kind"] == "component" and item["stage"] == "to_assembly"
    )
    if in_flight == 0 and all(bins[component] for component in COMPONENT_TYPES):
        if frame % 12 == 0:
            for component in COMPONENT_TYPES:
                bins[component] -= 1
                items.append({
                    "type": component,
                    "kind": "component",
                    "x": X_BIN,
                    "y": LANE_Y[component],
                    "defective": False,
                    "stage": "to_assembly",
                })


def maybe_emit_watch():
    global arrivals_at_assembly
    if arrivals_at_assembly >= len(COMPONENT_TYPES):
        arrivals_at_assembly -= len(COMPONENT_TYPES)
        items.append({
            "type": "watch",
            "kind": "watch",
            "x": X_ASSEMBLY + 0.65,
            "y": CENTER_Y,
            "defective": random.random() < 0.02,
            "rate_defect": random.random() < 0.04,
            "stage": "to_rate",
        })


def render_dynamic():
    for item in items:
        radius = 0.23 if item["kind"] == "watch" else 0.16
        token = Circle(
            (item["x"], item["y"]), radius,
            facecolor=COLORS[item["type"]], edgecolor="#24383a",
            linewidth=0.9, zorder=5,
        )
        ax.add_patch(token)
        frame_artists.append(token)
        if item["kind"] == "watch":
            hands = ax.plot(
                [item["x"], item["x"] + 0.11],
                [item["y"], item["y"] + 0.07],
                color="#26363a", linewidth=1.1, zorder=6,
            )[0]
            frame_artists.append(hands)

    for component in COMPONENT_TYPES:
        for index in range(min(bins[component], 4)):
            dot = Circle(
                (X_BIN - 0.22 + (index % 2) * 0.22,
                 LANE_Y[component] - 0.12 - (index // 2) * 0.20),
                0.075, facecolor=COLORS[component],
                edgecolor="#24383a", linewidth=0.5, zorder=3,
            )
            ax.add_patch(dot)
            frame_artists.append(dot)
        bin_labels[component].set_text(
            f"{bins[component]} in cell" if bins[component] else ""
        )


def update(frame):
    for artist in frame_artists:
        artist.remove()
    frame_artists.clear()

    maybe_spawn_components()
    to_remove = []
    step_components(to_remove)
    step_watches(to_remove)
    for item in to_remove:
        if item in items:
            items.remove(item)

    maybe_dispatch_assembly(frame)
    maybe_emit_watch()

    render_dynamic()
    made = counters["made"]
    counter_text.set_text(
        f"Built: {sum(made.values())} parts     "
        f"Rate-tested watches: {counters['tested']}     "
        f"Rejected: {counters['rejected']}     "
        f"Boxed: {counters['shipped']}"
    )
    return [counter_text, *bin_labels.values(), *frame_artists, *shipped_marks]


animation = FuncAnimation(
    fig, update, frames=TOTAL_FRAMES, interval=50, blit=False,
)

if __name__ == "__main__":
    output = Path(__file__).with_name("watch_production_line.gif")
    animation.save(output, writer=PillowWriter(fps=20))
    print(f"Saved animation to {output}")
