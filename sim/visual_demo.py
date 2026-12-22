"""Interactive replay of the one-aisle warehouse scenarios."""

from __future__ import annotations

from dataclasses import dataclass
import tkinter as tk

from sim.warehouse import DemoAgent, OPEN_TICK, RobotRequest, WarehouseConfig, WarehouseSimulation


BG = "#10151d"
PANEL = "#192331"
LINE = "#34465b"
TEXT = "#edf4fa"
MUTED = "#b1c4d4"
WEST = "#79c5ff"
EAST = "#ffba75"
ACCENT = "#85e4c4"
CASES = ("Six robot queue", "Both arrive together", "Blue arrives first",
         "Blue arrives alone", "Slow creep vs Yield")


class FixedChoiceAgent:
    def __init__(self, action: str):
        self.action = action

    def act(self, obs):
        return self.action

    def update(self, my_action, opp_action, payoff):
        pass


@dataclass(frozen=True)
class Frame:
    tick: int
    queues: tuple[tuple[int, ...], tuple[int, ...]]
    # Robot ID, side of origin and fraction of the lane already crossed.
    moving: tuple[tuple[int, int, float], ...]
    status: str
    message: str
    completed: int


class ReplayWarehouse(WarehouseSimulation):
    """Use the simulator's queue rules with a fixed arrival schedule for the GUI."""

    def __init__(self, schedule, agents=None):
        ids = {robot for _, _, robot in schedule}
        super().__init__(WarehouseConfig(fleet_size=len(ids), aisle_count=1),
                         agents=agents or {robot: DemoAgent(robot) for robot in ids})
        self.schedule = schedule
        self.aisles[0].busy_until = OPEN_TICK

    def _generate_arrivals(self, tick):
        for arrival, side, robot in self.schedule:
            if arrival == tick:
                aisle = self.aisles[0]
                queue = aisle.west if side == 0 else aisle.east
                queue.append(RobotRequest(robot, tick, self.agents[robot]))


def build_replay(case: str) -> list[Frame]:
    schedule = [(12, 0, 2)]
    if case == CASES[0]:
        schedule += [(12, 0, 3), (13, 1, 7), (13, 0, 4), (14, 1, 8), (14, 1, 9)]
    elif case == "Slow creep vs Yield":
        schedule.append((12, 1, 7))
    elif case != "Blue arrives alone":
        schedule.append((12 if case == "Both arrive together" else 14, 1, 7))
    agents = None
    if case == "Slow creep vs Yield":
        agents = {2: FixedChoiceAgent("S"), 7: FixedChoiceAgent("Y")}
    warehouse = ReplayWarehouse(schedule, agents)
    aisle = warehouse.aisles[0]
    frames = []
    active = []
    start = completed = 0
    collision = False
    message = "Robots will arrive at the two entrances."
    for tick in range(11, 100):
        events = []
        if active and tick == aisle.busy_until:
            if collision:
                events.append("The collision delay ends.")
            else:
                completed += 1
                events.append(f"Bot {active[0][0]} finished crossing.")
            active = []
        heads = [q[0].robot_id if q else None for q in (aisle.west, aisle.east)]
        for arrival, side, robot in schedule:
            if arrival == tick:
                events.append(f"Bot {robot} joins the {'west' if side == 0 else 'east'} line.")
                if heads[side] is None:
                    heads[side] = robot
        rows = warehouse.step(tick)
        if not active and tick >= OPEN_TICK and aisle.busy_until > tick:
            start = tick
            collision = bool(rows and rows[0]["collision"])
            if collision:
                active = list(zip(heads, (0, 1)))
                events.append(f"Bots {heads[0]} and {heads[1]} both go and collide.")
            else:
                if rows and rows[0]["a1"] in {"G", "S"} and rows[0]["a2"] == "Y":
                    side = 0
                elif rows and rows[0]["a2"] in {"G", "S"} and rows[0]["a1"] == "Y":
                    side = 1
                else:
                    side = 0 if heads[0] is not None else 1
                active = [(heads[side], side)]
                if rows:
                    duration = 5 if "S" in (rows[0]["a1"], rows[0]["a2"]) else 3
                    events.append(f"Bot {heads[side]} crosses in {duration} ticks. The other bot waits.")
                else:
                    events.append(f"Bot {heads[side]} enters alone.")
            if rows:
                events.append(f"West earns {rows[0]['u1']:g}, east earns {rows[0]['u2']:g}.")
        moving = []
        for robot, side in active:
            progress = (tick - start + 0.35) / (aisle.busy_until - start)
            if collision:
                progress = 0.42
            moving.append((robot, side, progress))
        if events:
            message = " ".join(events)
        if tick < OPEN_TICK:
            status = f"Opens at tick {OPEN_TICK}"
        elif active:
            status = ("Collision" if collision else "Crossing") + f"  ·  opens at {aisle.busy_until}"
        else:
            status = "Aisle open"
        queues = tuple(tuple(req.robot_id for req in q) for q in (aisle.west, aisle.east))
        frames.append(Frame(tick, queues, tuple(moving), status, message, completed))
        if tick >= OPEN_TICK and not any(queues) and not active:
            break
    return frames


class AisleWindow:
    def __init__(self, root):
        self.root = root
        root.title("Warehouse aisle")
        root.configure(bg=BG)
        root.geometry("940x530")
        root.minsize(780, 490)
        self.timer = self.animation = None
        self.playing = False
        self.positions = {}
        self.frames = []
        self.index = 0

        def label(parent, text, size=10, color=TEXT):
            return tk.Label(parent, text=text, bg=BG, fg=color, font=("Segoe UI", size))

        def button(parent, text, command):
            return tk.Button(parent, text=text, command=command, bg=PANEL, fg=TEXT,
                             activebackground=LINE, activeforeground=TEXT, relief="flat",
                             padx=12, pady=5, font=("Segoe UI", 10), cursor="hand2")

        header = tk.Frame(root, bg=BG)
        header.pack(fill="x", padx=24, pady=(16, 8))
        label(header, "Warehouse aisle", 18).pack(side="left")
        self.clock = label(header, "", 13, ACCENT)
        self.clock.pack(side="right")
        tabs = tk.Frame(root, bg=BG)
        tabs.pack(anchor="w", padx=24)
        self.tabs = {}
        for case in CASES:
            tab = button(tabs, case, lambda c=case: self.select(c))
            tab.pack(side="left", padx=(0, 5))
            self.tabs[case] = tab
        self.canvas = tk.Canvas(root, height=175, bg=PANEL, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=24, pady=(12, 0))
        self.canvas.bind("<Configure>", lambda _: self.paint(self.positions) if self.frames else None)
        label(root, "The first robot in each line waits nearest the aisle. When it leaves, the next robot moves up.",
              10, MUTED).pack(anchor="w", padx=24, pady=(4, 0))
        self.note = label(root, "", 11)
        self.note.configure(anchor="w", justify="left", wraplength=725, height=2)
        self.note.pack(fill="x", padx=24)
        self.scale = tk.Scale(root, from_=11, to=30, orient="horizontal", resolution=1,
                              bg=BG, fg=TEXT, troughcolor=LINE, activebackground=ACCENT,
                              highlightthickness=0, showvalue=False, sliderrelief="flat",
                              command=self.scrub)
        self.scale.pack(fill="x", padx=24)
        bar = tk.Frame(root, bg=BG)
        bar.pack(fill="x", padx=24, pady=(5, 15))
        for title, callback in (("Restart", lambda: self.seek(0)), ("Back", lambda: self.seek(self.index-1)),
                                ("Play", self.toggle), ("Next tick", lambda: self.seek(self.index+1))):
            b = button(bar, title, callback)
            b.pack(side="left", padx=(0, 5))
            if title == "Play":
                self.play_button = b
        self.count = label(bar, "", 11, MUTED)
        self.count.pack(side="right")
        self.select(CASES[0])

    def select(self, case):
        self.pause()
        for name, tab in self.tabs.items():
            tab.configure(bg=LINE if name == case else PANEL)
        self.frames = build_replay(case)
        self.positions = {}
        self.scale.configure(from_=self.frames[0].tick, to=self.frames[-1].tick)
        self.display(0, False)

    def pause(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.playing = False
        self.play_button.configure(text="Play")

    def toggle(self):
        if self.playing:
            self.pause()
        else:
            if self.index == len(self.frames)-1:
                self.display(0, False)
            self.playing = True
            self.play_button.configure(text="Pause")
            self.advance()

    def advance(self):
        self.timer = None
        if self.index == len(self.frames)-1:
            self.pause()
            return
        self.display(self.index + 1, True)
        self.timer = self.root.after(900, self.advance)

    def scrub(self, value):
        index = int(float(value)) - self.frames[0].tick
        if index != self.index:
            self.pause()
            self.display(index, False)

    def seek(self, index):
        self.pause()
        self.display(max(0, min(index, len(self.frames)-1)), True)

    def display(self, index, animate):
        if self.animation is not None:
            self.root.after_cancel(self.animation)
            self.animation = None
        self.index = index
        frame = self.frames[index]
        self.scale.set(frame.tick)
        self.clock.configure(text=f"Tick {frame.tick} / {self.frames[-1].tick}")
        self.count.configure(text=f"{frame.completed} crossings finished")
        self.note.configure(text=frame.message)
        target = {}
        for side, queue in enumerate(frame.queues):
            for place, robot in enumerate(queue):
                x = 0.27 - place * 0.082
                target[robot] = (1-x if side else x, side)
        for robot, side, progress in frame.moving:
            x = 0.36 + 0.28 * progress
            target[robot] = (1-x if side else x, side)
        old = self.positions.copy()
        def render(step):
            self.animation = None
            fraction = step / 10
            self.positions = {}
            for robot, (x, side) in target.items():
                start = old.get(robot, (1.02 if side else -0.02, side))[0]
                self.positions[robot] = (start + (x-start)*fraction, side)
            self.paint(self.positions)
            if step < 10:
                self.animation = self.root.after(26, render, step+1)
        render(0 if animate else 10)

    def paint(self, positions):
        c = self.canvas
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        y = h * 0.58
        frame = self.frames[self.index]
        def caption(x, yy, text, color=MUTED):
            c.create_text(x*w, yy, text=text, fill=color, font=("Segoe UI", 10, "bold"))
        for side, x, name in ((0, 0.17, "West queue  →"), (1, 0.83, "←  East queue")):
            caption(x, 22, name, (WEST, EAST)[side])
            for i in range(3):
                pos = 0.27 - i * 0.082
                xx = (1-pos if side else pos) * w
                c.create_rectangle(xx-22, y-20, xx+22, y+20, outline=LINE, dash=(3, 3))
                if i == 0:
                    caption(xx/w, y+38, "Front")
        c.create_rectangle(.32*w, y-30, .68*w, y+30, fill="#263547", outline=LINE, width=2)
        c.create_line(.32*w, y, .68*w, y, fill="#617488", dash=(7, 7))
        caption(.5, 22, "One-lane aisle")
        caption(.5, y+49, frame.status, ACCENT)
        for robot, (pos, side) in positions.items():
            x = pos*w
            for offset in (-12, 12):
                c.create_rectangle(x-14, y+offset-5, x+14, y+offset+5, fill="#090d13", outline="")
            c.create_rectangle(x-19, y-12, x+19, y+12, fill=(WEST, EAST)[side], outline="")
            c.create_text(x, y, text=f"R{robot}", fill=BG, font=("Segoe UI", 10, "bold"))


def launch() -> None:
    root = tk.Tk()
    AisleWindow(root)
    root.mainloop()
