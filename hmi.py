"""
Tkinter control-room interface for the analog watch production line.

Run with: python hmi.py
"""

from __future__ import annotations

import queue
import random
import threading
import tkinter as tk
from tkinter import ttk

from prod import ProductionLine


INK = "#16262b"
INK_LIGHT = "#20363b"
PAPER = "#f3eee4"
CARD = "#fffdf8"
COPPER = "#b77845"
COPPER_DARK = "#8c5734"
TEAL = "#367b74"
TEAL_LIGHT = "#dcebe5"
RED = "#b74d42"
TEXT = "#25343a"
MUTED = "#718078"
LINE = "#e3ded2"

COMPONENTS = {
    "case": ("CASE", "#c38b4a"),
    "dial": ("DIAL", "#6a92a0"),
    "movement": ("MOVE", "#7d8060"),
    "hands": ("HANDS", "#ad6c4a"),
    "crystal": ("GLASS", "#6f9c9b"),
    "strap": ("STRAP", "#936951"),
}
LANE_Y = {name: 34 + index * 48 for index, name in enumerate(COMPONENTS)}
CANVAS_WIDTH = 1160
CANVAS_HEIGHT = 340
BOX_W = 30
BOX_H = 13
X_MAKE, X_QC, X_BIN = 120, 255, 390
X_ASSEMBLY, X_CAL, X_FINAL, X_BOX, X_SHIP = 555, 690, 825, 960, 1095
CENTER_Y = 154
STEP_DELAY = 0.35
MIN_SPEED = 1.0
MAX_SPEED = 3.0

EVT_ASSEMBLED = "assembled"
EVT_REJECTED = "rejected"
EVT_STAGE = "stage"
EVT_STATUS = "status"
EVT_ERROR = "error"
EVT_STOPPED = "stopped"


class SpeedControl:
    """Thread-safe speed multiplier shared by the HMI and production worker."""

    def __init__(self):
        self._lock = threading.Lock()
        self._multiplier = MIN_SPEED

    def set_multiplier(self, multiplier: float) -> None:
        with self._lock:
            self._multiplier = min(MAX_SPEED, max(MIN_SPEED, multiplier))

    def get_multiplier(self) -> float:
        with self._lock:
            return self._multiplier

    def get_delay(self) -> float:
        with self._lock:
            return STEP_DELAY / self._multiplier


class InstrumentedLine(ProductionLine):
    def __init__(
        self,
        event_queue: queue.Queue,
        stop_event: threading.Event,
        speed_control: SpeedControl,
    ):
        super().__init__()
        self._queue = event_queue
        self._stop = stop_event
        self._speed_control = speed_control

    def _stage(self, stage: str, component: str = "watch") -> None:
        if not self._stop.is_set():
            self._queue.put({
                "type": EVT_STAGE,
                "stage": stage,
                "component": component,
            })
            self._stop.wait(self._speed_control.get_delay())

    def _refill_bins(self) -> None:
        for name in self.COMPONENT_NAMES:
            while not self.bins[name] and not self._stop.is_set():
                self._stage(f"make_{name}", name)
                raw = self.makers[name].process()
                self._stage(f"qc_{name}", name)
                inspected = self.qcs[name].process(raw)
                if inspected is None:
                    self._queue.put({
                        "type": EVT_REJECTED,
                        "item": f"{name.title()} #{raw.serial}",
                        "station": f"QC {name}",
                        "reason": "Component outside tolerance",
                    })
                else:
                    self._stage(f"bin_{name}", name)
                    self.bins[name].append(inspected)

    def _assemble_one(self):
        if self._stop.is_set():
            return None

        parts = {name: self.bins[name].popleft() for name in self.COMPONENT_NAMES}
        self._stage("assembly")
        watch = self.assembly.process(parts)

        self._stage("timekeeping")
        calibrated = self.timekeeping.process(watch)
        if calibrated is None:
            self._queue.put({
                "type": EVT_REJECTED,
                "item": f"Watch #{watch.serial}",
                "station": "Timekeeping",
                "reason": "Movement rate outside tolerance",
            })
            return None

        self._stage("final_qc")
        inspected = self.final_qc.process(calibrated)
        if inspected is None:
            self._queue.put({
                "type": EVT_REJECTED,
                "item": f"Watch #{watch.serial}",
                "station": "Final inspection",
                "reason": "Assembly fault or incomplete watch",
            })
            return None

        self._stage("packaging")
        boxed = self.packaging.process(inspected)
        self._queue.put({"type": EVT_ASSEMBLED, "serial": boxed.serial})
        self._stage("shipped")
        return boxed

    def run_until_stopped(self) -> None:
        self._queue.put({"type": EVT_STATUS, "msg": "LINE RUNNING"})
        try:
            while not self._stop.is_set():
                self._refill_bins()
                if self._stop.is_set():
                    break
                watch = self._assemble_one()
                if watch is not None:
                    self.shipped.append(watch)
        except Exception as exc:
            self._queue.put({"type": EVT_ERROR, "msg": str(exc)})
            raise
        finally:
            self._queue.put({
                "type": EVT_STATUS,
                "msg": f"LINE STOPPED  /  {len(self.shipped)} watches boxed",
            })
            self._queue.put({"type": EVT_STOPPED})


class HMI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("HOROLOGY WORKS  |  Line control")
        self.configure(bg=PAPER)
        self.geometry("1560x900")
        self.minsize(1480, 820)

        self._queue: queue.Queue = queue.Queue()
        self._stop_event = threading.Event()
        self._speed_control = SpeedControl()
        self._thread: threading.Thread | None = None
        self._assembled = 0
        self._rejected = 0
        self._active_stage: str | None = None
        self._stage_items: dict[str, tuple[int, int]] = {}

        self._build_ui()
        self._poll()

    def _build_ui(self) -> None:
        header = tk.Frame(self, bg=INK, padx=28, pady=18)
        header.pack(fill="x")
        brand = tk.Frame(header, bg=INK)
        brand.pack(side="left", anchor="w")
        tk.Label(
            brand, text="H O R O L O G Y   W O R K S",
            bg=INK, fg=COPPER, font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")
        tk.Label(
            brand, text="Analog watch assembly",
            bg=INK, fg=PAPER, font=("Georgia", 23),
        ).pack(anchor="w", pady=(3, 0))
        tk.Label(
            header, text="MANUFACTURING  /  CONTROL DESK",
            bg=INK, fg="#c1c8bd", font=("Segoe UI", 9, "bold"),
        ).pack(side="right", anchor="s", pady=6)

        body = tk.Frame(self, bg=PAPER, padx=22, pady=18)
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(1, weight=1)

        self._build_control_card(body)
        self._build_pipeline_card(body)
        self._build_rejection_card(body)

    def _card(self, parent: tk.Widget, **kwargs) -> tk.Frame:
        return tk.Frame(parent, bg=CARD, highlightbackground=LINE,
                        highlightthickness=1, **kwargs)

    def _build_control_card(self, parent: tk.Frame) -> None:
        card = self._card(parent, width=260, padx=18, pady=18)
        card.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(0, 14))
        card.grid_propagate(False)

        tk.Label(
            card, text="SHIFT OUTPUT", bg=CARD, fg=MUTED,
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")
        self._assembled_var = tk.StringVar(value="000")
        tk.Label(
            card, textvariable=self._assembled_var, bg=CARD, fg=INK,
            font=("Georgia", 46),
        ).pack(anchor="w", pady=(3, 0))
        tk.Label(
            card, text="watches boxed", bg=CARD, fg=MUTED,
            font=("Segoe UI", 10),
        ).pack(anchor="w")

        tk.Frame(card, bg=LINE, height=1).pack(fill="x", pady=18)
        tk.Label(
            card, text="QUALITY REJECTS", bg=CARD, fg=MUTED,
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")
        self._rejected_var = tk.StringVar(value="0")
        tk.Label(
            card, textvariable=self._rejected_var, bg=CARD, fg=RED,
            font=("Georgia", 30),
        ).pack(anchor="w", pady=(0, 8))

        tk.Frame(card, bg=LINE, height=1).pack(fill="x", pady=(0, 14))
        speed_header = tk.Frame(card, bg=CARD)
        speed_header.pack(fill="x")
        tk.Label(
            speed_header, text="LINE SPEED", bg=CARD, fg=MUTED,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")
        self._speed_var = tk.DoubleVar(value=MIN_SPEED)
        self._speed_label_var = tk.StringVar(value="1.0×")
        tk.Label(
            speed_header, textvariable=self._speed_label_var, bg=CARD,
            fg=COPPER_DARK, font=("Segoe UI", 10, "bold"),
        ).pack(side="right")
        self._speed_scale = ttk.Scale(
            card, from_=MIN_SPEED, to=MAX_SPEED, orient="horizontal",
            variable=self._speed_var, command=self._set_speed,
        )
        self._speed_scale.pack(fill="x", pady=(8, 2))
        speed_marks = tk.Frame(card, bg=CARD)
        speed_marks.pack(fill="x", pady=(0, 12))
        tk.Label(
            speed_marks, text="STANDARD", bg=CARD, fg=MUTED,
            font=("Segoe UI", 7, "bold"),
        ).pack(side="left")
        tk.Label(
            speed_marks, text="3× FASTER", bg=CARD, fg=MUTED,
            font=("Segoe UI", 7, "bold"),
        ).pack(side="right")

        self._status_var = tk.StringVar(value="LINE IDLE")
        self._status_label = tk.Label(
            card, textvariable=self._status_var, bg=TEAL_LIGHT, fg=TEAL,
            font=("Segoe UI", 9, "bold"), padx=10, pady=8, anchor="w",
        )
        self._status_label.pack(fill="x", pady=(0, 18))

        self._btn_start = tk.Button(
            card, text="START PRODUCTION",
            command=self._start, bg=TEAL, fg="white",
            activebackground="#2e6d67", activeforeground="white",
            font=("Segoe UI", 10, "bold"), relief="flat",
            padx=12, pady=11, cursor="hand2",
        )
        self._btn_start.pack(fill="x", pady=(0, 9))
        self._btn_stop = tk.Button(
            card, text="STOP LINE",
            command=self._stop, bg="#ede8df", fg=TEXT,
            activebackground="#ddd5c8", font=("Segoe UI", 10, "bold"),
            relief="flat", padx=12, pady=11, cursor="hand2",
            state="disabled",
        )
        self._btn_stop.pack(fill="x")

        tk.Label(
            card,
            text="Six precision components\nOne calibrated timepiece",
            bg=CARD, fg=MUTED, justify="left",
            font=("Georgia", 11, "italic"),
        ).pack(anchor="w", side="bottom", pady=(16, 0))

    def _build_pipeline_card(self, parent: tk.Frame) -> None:
        card = self._card(parent, padx=14, pady=12)
        card.grid(row=0, column=1, sticky="nsew")
        heading = tk.Frame(card, bg=CARD)
        heading.pack(fill="x", padx=4, pady=(0, 8))
        tk.Label(
            heading, text="THE ASSEMBLY ROUTE", bg=CARD, fg=INK,
            font=("Segoe UI", 11, "bold"),
        ).pack(side="left")
        tk.Label(
            heading, text="COMPONENTS  →  CALIBRATION  →  FINISH",
            bg=CARD, fg=MUTED, font=("Segoe UI", 8, "bold"),
        ).pack(side="right")

        self._canvas = tk.Canvas(
            card, bg="#f8f5ed", width=CANVAS_WIDTH, height=CANVAS_HEIGHT,
            highlightthickness=0,
        )
        self._canvas.pack(fill="both", expand=True)
        self._draw_pipeline()

    def _draw_pipeline(self) -> None:
        canvas = self._canvas

        def box(x: int, y: int, label: str, stage: str) -> None:
            rect = canvas.create_rectangle(
                x - BOX_W, y - BOX_H, x + BOX_W, y + BOX_H,
                fill="#fffdf8", outline=LINE, width=1,
            )
            text = canvas.create_text(
                x, y, text=label, fill=MUTED,
                font=("Segoe UI", 7, "bold"),
            )
            self._stage_items[stage] = (rect, text)

        def arrow(x1: int, y1: int, x2: int, y2: int) -> None:
            canvas.create_line(
                x1, y1, x2, y2, fill="#b9b4a9", width=1,
                arrow=tk.LAST, arrowshape=(5, 7, 3),
            )

        for name, (label, color) in COMPONENTS.items():
            y = LANE_Y[name]
            canvas.create_text(
                16, y, text=label, anchor="w", fill=color,
                font=("Segoe UI", 7, "bold"),
            )
            box(X_MAKE, y, "MAKE", f"make_{name}")
            box(X_QC, y, "QC", f"qc_{name}")
            box(X_BIN, y, "STOCK", f"bin_{name}")
            arrow(X_MAKE + BOX_W, y, X_QC - BOX_W, y)
            arrow(X_QC + BOX_W, y, X_BIN - BOX_W, y)
            arrow(X_BIN + BOX_W, y, X_ASSEMBLY - BOX_W, CENTER_Y)

        for x, label, stage in (
            (X_ASSEMBLY, "BUILD", "assembly"),
            (X_CAL, "RATE", "timekeeping"),
            (X_FINAL, "INSPECT", "final_qc"),
            (X_BOX, "BOX", "packaging"),
            (X_SHIP, "SHIP", "shipped"),
        ):
            box(x, CENTER_Y, label, stage)
        for start, end in (
            (X_ASSEMBLY, X_CAL),
            (X_CAL, X_FINAL),
            (X_FINAL, X_BOX),
            (X_BOX, X_SHIP),
        ):
            arrow(start + BOX_W, CENTER_Y, end - BOX_W, CENTER_Y)

        canvas.create_text(
            X_CAL, CENTER_Y + 28, text="timekeeping test",
            fill=MUTED, font=("Segoe UI", 7),
        )
        canvas.create_text(
            22, CANVAS_HEIGHT - 13, text="COMPONENT CELLS",
            anchor="w", fill=MUTED, font=("Segoe UI", 7, "bold"),
        )
        canvas.create_text(
            CANVAS_WIDTH - 18, CANVAS_HEIGHT - 13,
            text="FINISHED WATCH", anchor="e",
            fill=COPPER_DARK, font=("Segoe UI", 7, "bold"),
        )

    def _build_rejection_card(self, parent: tk.Frame) -> None:
        card = self._card(parent, padx=14, pady=12)
        card.grid(row=1, column=1, sticky="nsew", pady=(14, 0))
        tk.Label(
            card, text="INSPECTION NOTES", bg=CARD, fg=INK,
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", padx=4, pady=(0, 8))

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Watch.Treeview", background="#fbf9f4", foreground=TEXT,
            fieldbackground="#fbf9f4", rowheight=25,
            font=("Segoe UI", 9), borderwidth=0,
        )
        style.configure(
            "Watch.Treeview.Heading", background=INK_LIGHT, foreground=PAPER,
            font=("Segoe UI", 9, "bold"), relief="flat",
        )
        style.map(
            "Watch.Treeview",
            background=[("selected", TEAL)],
            foreground=[("selected", "white")],
        )
        wrapper = tk.Frame(card, bg=CARD)
        wrapper.pack(fill="both", expand=True)
        columns = ("Item", "Station", "Finding")
        self._tree = ttk.Treeview(
            wrapper, columns=columns, show="headings",
            style="Watch.Treeview", height=7,
        )
        for column, width in zip(columns, (190, 210, 500)):
            self._tree.heading(column, text=column.upper())
            self._tree.column(column, width=width, anchor="w")
        scrollbar = ttk.Scrollbar(
            wrapper, orient="vertical", command=self._tree.yview,
        )
        self._tree.configure(yscrollcommand=scrollbar.set)
        self._tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def _highlight_stage(self, stage: str, component: str) -> None:
        if self._active_stage in self._stage_items:
            rect, text = self._stage_items[self._active_stage]
            self._canvas.itemconfig(rect, fill="#fffdf8", outline=LINE)
            self._canvas.itemconfig(text, fill=MUTED)

        self._active_stage = stage
        if stage not in self._stage_items:
            return
        color = COMPONENTS.get(component, ("", COPPER))[1]
        rect, text = self._stage_items[stage]
        self._canvas.itemconfig(rect, fill=color, outline=color)
        self._canvas.itemconfig(text, fill="white")

    def _reset_pipeline(self) -> None:
        for rect, text in self._stage_items.values():
            self._canvas.itemconfig(rect, fill="#fffdf8", outline=LINE)
            self._canvas.itemconfig(text, fill=MUTED)
        self._active_stage = None

    def _start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._assembled = 0
        self._rejected = 0
        self._assembled_var.set("000")
        self._rejected_var.set("0")
        self._tree.delete(*self._tree.get_children())
        self._status_var.set("LINE RUNNING")
        self._status_label.configure(bg=TEAL_LIGHT, fg=TEAL)
        self._reset_pipeline()

        self._stop_event.clear()
        random.seed(42)
        line = InstrumentedLine(
            self._queue, self._stop_event, self._speed_control,
        )
        self._thread = threading.Thread(
            target=line.run_until_stopped, daemon=True,
        )
        self._thread.start()
        self._btn_start.configure(state="disabled")
        self._btn_stop.configure(state="normal")

    def _stop(self) -> None:
        self._stop_event.set()
        self._btn_stop.configure(state="disabled")

    def _set_speed(self, value: str) -> None:
        multiplier = float(value)
        self._speed_control.set_multiplier(multiplier)
        self._speed_label_var.set(f"{self._speed_control.get_multiplier():.1f}×")

    def _poll(self) -> None:
        try:
            while True:
                event = self._queue.get_nowait()
                event_type = event["type"]
                if event_type == EVT_ASSEMBLED:
                    self._assembled += 1
                    self._assembled_var.set(f"{self._assembled:03}")
                elif event_type == EVT_REJECTED:
                    self._rejected += 1
                    self._rejected_var.set(str(self._rejected))
                    self._tree.insert(
                        "", "end",
                        values=(event["item"], event["station"], event["reason"]),
                    )
                    self._tree.yview_moveto(1.0)
                elif event_type == EVT_STAGE:
                    self._highlight_stage(event["stage"], event["component"])
                elif event_type == EVT_STATUS:
                    self._status_var.set(event["msg"])
                elif event_type == EVT_ERROR:
                    self._status_var.set(f"LINE ERROR  /  {event['msg']}")
                    self._status_label.configure(bg="#f4ded9", fg=RED)
                elif event_type == EVT_STOPPED:
                    self._reset_pipeline()
                    self._btn_start.configure(state="normal")
                    self._btn_stop.configure(state="disabled")
        except queue.Empty:
            pass
        self.after(50, self._poll)


if __name__ == "__main__":
    HMI().mainloop()
