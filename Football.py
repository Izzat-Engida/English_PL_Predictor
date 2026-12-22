import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox

from main import run_epl_simulation

CURRENT_SEASON = "2026-27"
CURRENT_CLUBS = [
    "Arsenal", "Aston Villa", "Bournemouth", "Brentford", "Brighton & Hove Albion", "Chelsea",
    "Coventry City", "Crystal Palace", "Everton", "Fulham", "Hull City", "Ipswich Town",
    "Leeds United", "Liverpool", "Manchester City", "Manchester United", "Newcastle United",
    "Nottingham Forest", "Sunderland", "Tottenham Hotspur"
]

# Every club that can be picked, with its two shirt colours.
CLUB_COLOURS = {
    "Arsenal": ("#d71920", "#ffffff"),
    "Aston Villa": ("#670e36", "#95bfe5"),
    "Barnsley": ("#d71920", "#ffffff"),
    "Birmingham City": ("#0000d0", "#ffffff"),
    "Blackburn Rovers": ("#009ee0", "#ffffff"),
    "Blackpool": ("#f68712", "#ffffff"),
    "Bolton Wanderers": ("#ffffff", "#263c7e"),
    "Bournemouth": ("#da291c", "#111111"),
    "Bradford City": ("#8c1d40", "#fdb913"),
    "Brentford": ("#d71920", "#ffffff"),
    "Brighton & Hove Albion": ("#0057b8", "#ffffff"),
    "Burnley": ("#6c1d45", "#99d6ea"),
    "Cardiff City": ("#0070b5", "#ffffff"),
    "Charlton Athletic": ("#d71920", "#ffffff"),
    "Chelsea": ("#034694", "#034694"),
    "Coventry City": ("#59cbe8", "#ffffff"),
    "Crystal Palace": ("#1b458f", "#c4122e"),
    "Derby County": ("#ffffff", "#111111"),
    "Everton": ("#003399", "#ffffff"),
    "Fulham": ("#ffffff", "#111111"),
    "Huddersfield Town": ("#0e63ad", "#ffffff"),
    "Hull City": ("#f5a12d", "#111111"),
    "Ipswich Town": ("#0044a9", "#ffffff"),
    "Leeds United": ("#ffffff", "#1d428a"),
    "Leicester City": ("#003090", "#fdbe11"),
    "Liverpool": ("#c8102e", "#c8102e"),
    "Luton Town": ("#f78f1e", "#002d62"),
    "Manchester City": ("#6cabdd", "#ffffff"),
    "Manchester United": ("#da291c", "#111111"),
    "Middlesbrough": ("#d71920", "#ffffff"),
    "Newcastle United": ("#111111", "#ffffff"),
    "Norwich City": ("#fff200", "#00a650"),
    "Nottingham Forest": ("#dd0000", "#ffffff"),
    "Oldham Athletic": ("#004b9b", "#ffffff"),
    "Portsmouth": ("#001489", "#ffffff"),
    "Queens Park Rangers": ("#1d5ba4", "#ffffff"),
    "Reading": ("#004494", "#ffffff"),
    "Sheffield United": ("#ee2737", "#ffffff"),
    "Sheffield Wednesday": ("#0b4da2", "#ffffff"),
    "Southampton": ("#d71920", "#ffffff"),
    "Stoke City": ("#e03a3e", "#ffffff"),
    "Sunderland": ("#eb172b", "#ffffff"),
    "Swansea City": ("#ffffff", "#111111"),
    "Swindon Town": ("#d71920", "#ffffff"),
    "Tottenham Hotspur": ("#ffffff", "#132257"),
    "Watford": ("#fbee23", "#111111"),
    "West Bromwich Albion": ("#122f67", "#ffffff"),
    "West Ham United": ("#7a263a", "#1bb1e7"),
    "Wigan Athletic": ("#1d59af", "#ffffff"),
    "Wolverhampton Wanderers": ("#fdb913", "#111111"),
}

PURPLE = "#37003c"
PURPLE_LIGHT = "#54185a"
GREEN = "#00ff85"
CYAN = "#04f5ff"
PINK = "#e90052"
BLUE = "#0077b6"
PAGE = "#f6f2f7"
WHITE = "#ffffff"
LINE = "#ebe3ed"
TRACK = "#efe7f1"
MUTED = "#6a4a6e"
FORM_COLOURS = {"W": ("#00753d", WHITE), "D": ("#e2d8e4", PURPLE), "L": ("#c2003f", WHITE)}

ROW = 32
WEEKS = 38


def percent(value):
    if 0 < value < 1:
        return "<1%"
    if 99 < value < 100:
        return ">99%"
    return f"{value:.0f}%"


class ScrollArea(tk.Frame):
    """A frame that scrolls vertically when its content is taller than the window."""

    def __init__(self, parent):
        super().__init__(parent, bg=PAGE)
        self.canvas = tk.Canvas(self, bg=PAGE, highlightthickness=0)
        bar = tk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.content = tk.Frame(self.canvas, bg=PAGE, padx=24, pady=20)
        window = self.canvas.create_window((0, 0), window=self.content, anchor="nw")
        self.content.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(window, width=e.width))

    def scroll(self, units):
        if self.canvas.yview() != (0.0, 1.0):
            self.canvas.yview_scroll(units, "units")


class EPLTeamSelectorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Premier League Season Simulator")
        self.root.geometry("1280x900")
        self.root.minsize(1240, 500)
        self.root.configure(bg=PAGE)

        families = set(tkfont.families(root))
        default = tkfont.nametofont("TkDefaultFont").actual("family")
        self.display = "Red Hat Display" if "Red Hat Display" in families else default
        self.text = "Red Hat Text" if "Red Hat Text" in families else default

        self.selected_teams = set(CURRENT_CLUBS)
        self.team_buttons = {}
        self.tab_buttons = {}
        self.views = {}
        self.results = None
        self.week = tk.IntVar(value=WEEKS)

        self.create_header()
        self.body = tk.Frame(root, bg=PAGE)
        self.body.pack(fill="both", expand=True)
        self.create_season_view()
        self.create_chances_view()
        self.create_clubs_view()
        self.root.bind_all("<MouseWheel>", lambda e: self.scroll(-2 if e.delta > 0 else 2))
        self.root.bind_all("<Button-4>", lambda e: self.scroll(-2))
        self.root.bind_all("<Button-5>", lambda e: self.scroll(2))

        self.update_clubs()
        self.show_view("Season")
        self.run_simulation()

    def font(self, size, weight="normal", display=False):
        return (self.display if display else self.text, -size, weight)

    def button(self, parent, text, command, bg=PURPLE, fg=WHITE, active=PURPLE_LIGHT, size=15, **options):
        return tk.Button(
            parent, text=text, command=command, bg=bg, fg=fg, activebackground=active, activeforeground=fg,
            disabledforeground="#8d7a90", font=self.font(size, "bold"), relief="flat", bd=0,
            highlightthickness=2, highlightbackground=bg, highlightcolor=CYAN, cursor="hand2", **options
        )

    def panel_title(self, parent, text=""):
        return tk.Label(parent, text=text, bg=WHITE, fg=PURPLE, font=self.font(22, "bold", display=True), anchor="w")

    def create_header(self):
        header = tk.Frame(self.root, bg=PURPLE)
        header.pack(fill="x")
        top = tk.Frame(header, bg=PURPLE)
        top.pack(fill="x", padx=24, pady=(20, 14))
        self.simulate_button = self.button(
            top, "Simulate a new season", self.run_simulation, bg=GREEN, fg=PURPLE, active="#5cffb0",
            size=16, padx=22, pady=10
        )
        self.simulate_button.pack(side="right")
        tk.Label(top, text="Season simulator", bg=PURPLE, fg=WHITE,
                 font=self.font(42, "bold", display=True)).pack(anchor="w")
        tk.Label(top, text="Premier League football, 38 matchweeks, played out from real results. Unofficial fan project.",
                 bg=PURPLE, fg="#e3d3e6", font=self.font(15)).pack(anchor="w")

        tabs = tk.Frame(header, bg=PURPLE)
        tabs.pack(fill="x", padx=24)
        for name in ("Season", "Chances", "Clubs"):
            tab = self.button(tabs, name, lambda n=name: self.show_view(n), padx=18, pady=8)
            tab.pack(side="left", padx=(0, 4))
            self.tab_buttons[name] = tab

    def add_view(self, name):
        area = ScrollArea(self.body)
        self.views[name] = area
        return area.content

    def show_view(self, name):
        self.current_view = name
        for view_name, area in self.views.items():
            tab = self.tab_buttons[view_name]
            if view_name == name:
                area.pack(fill="both", expand=True)
                tab.configure(bg=PAGE, fg=PURPLE, activebackground=PAGE, activeforeground=PURPLE)
            else:
                area.pack_forget()
                tab.configure(bg=PURPLE_LIGHT, fg=WHITE, activebackground="#6d2a74", activeforeground=WHITE)

    def scroll(self, units):
        self.views[self.current_view].scroll(units)

    def drawing(self, parent, height, draw):
        """A canvas that is redrawn by draw() whenever its width changes."""
        canvas = tk.Canvas(parent, bg=WHITE, highlightthickness=0, height=height, width=100)
        canvas.pack(fill="x")
        canvas.bind("<Configure>", lambda e: draw())
        return canvas

    def create_season_view(self):
        content = self.add_view("Season")
        content.columnconfigure(0, weight=1)
        content.columnconfigure(1, minsize=440)

        left = tk.Frame(content, bg=WHITE, padx=16, pady=14)
        left.grid(row=0, column=0, sticky="new", padx=(0, 20))
        self.table_title = self.panel_title(left)
        self.table_title.pack(fill="x", pady=(0, 6))
        self.table_canvas = self.drawing(left, ROW * 21, self.draw_table)
        legend = tk.Frame(left, bg=WHITE)
        legend.pack(fill="x", pady=(8, 0))
        for colour, text in ((BLUE, "Top four"), (PINK, "Relegation")):
            tk.Frame(legend, bg=colour, width=4, height=16).pack(side="left", padx=(0, 6))
            tk.Label(legend, text=text, bg=WHITE, fg=PURPLE, font=self.font(13)).pack(side="left", padx=(0, 16))

        right = tk.Frame(content, bg=PAGE)
        right.grid(row=0, column=1, sticky="new")
        picker = tk.Frame(right, bg=CYAN, padx=14, pady=10)
        picker.pack(fill="x")
        picker.columnconfigure(1, weight=1)
        self.previous_button = self.button(picker, "\u2039", lambda: self.week.set(self.week.get() - 1), size=22, width=2)
        self.previous_button.grid(row=0, column=0)
        self.week_label = tk.Label(picker, bg=CYAN, fg=PURPLE, font=self.font(22, "bold", display=True))
        self.week_label.grid(row=0, column=1)
        self.next_button = self.button(picker, "\u203a", lambda: self.week.set(self.week.get() + 1), size=22, width=2)
        self.next_button.grid(row=0, column=2)
        tk.Scale(
            picker, from_=1, to=WEEKS, variable=self.week, orient="horizontal", showvalue=False, bg=PURPLE,
            activebackground=PURPLE_LIGHT, troughcolor="#a5fbff", highlightthickness=2, highlightbackground=CYAN,
            highlightcolor=PURPLE, bd=0, sliderrelief="flat"
        ).grid(row=1, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        self.week.trace_add("write", lambda *_: self.update_week())

        fixtures = tk.Frame(right, bg=WHITE, padx=10, pady=8)
        fixtures.pack(fill="x")
        self.fixtures_canvas = self.drawing(fixtures, 34 * 10, self.draw_fixtures)

        race = tk.Frame(right, bg=WHITE, padx=16, pady=14)
        race.pack(fill="x", pady=(20, 0))
        self.panel_title(race, "Title race").pack(fill="x")
        self.race_note = tk.Label(race, bg=WHITE, fg=MUTED, font=self.font(13), anchor="w")
        self.race_note.pack(fill="x", pady=(0, 4))
        self.race_canvas = self.drawing(race, 28 * 5, self.draw_race)

    def create_chances_view(self):
        content = self.add_view("Chances")
        panel = tk.Frame(content, bg=WHITE, padx=16, pady=14)
        panel.pack(fill="x")
        self.chances_title = self.panel_title(panel)
        self.chances_title.pack(fill="x")
        tk.Label(panel, text="Clubs in order of average points.", bg=WHITE, fg=MUTED,
                 font=self.font(14), anchor="w").pack(fill="x", pady=(0, 6))
        self.chances_canvas = self.drawing(panel, ROW * 21, self.draw_chances)

    def create_clubs_view(self):
        content = self.add_view("Clubs")
        panel = tk.Frame(content, bg=WHITE, padx=20, pady=18)
        panel.pack(fill="x")
        top = tk.Frame(panel, bg=WHITE)
        top.pack(fill="x", pady=(0, 14))
        self.button(top, "Clear all", self.clear_teams, padx=14, pady=6).pack(side="right")
        self.button(top, f"Use {CURRENT_SEASON} clubs", self.select_current_clubs,
                    padx=14, pady=6).pack(side="right", padx=8)
        self.panel_title(top, "Pick 20 clubs").pack(fill="x")
        self.count_label = tk.Label(top, bg=WHITE, fg=MUTED, font=self.font(15), anchor="w")
        self.count_label.pack(fill="x")

        grid = tk.Frame(panel, bg=WHITE)
        grid.pack(fill="x")
        for col in range(4):
            grid.columnconfigure(col, weight=1, uniform="clubs")
        for i, (team, colours) in enumerate(CLUB_COLOURS.items()):
            swatch = tk.PhotoImage(master=self.root, width=20, height=18)
            swatch.put(MUTED, to=(0, 0, 20, 18))
            swatch.put(colours[0], to=(1, 1, 10, 17))
            swatch.put(colours[1], to=(10, 1, 19, 17))
            btn = self.button(
                grid, f"  {team}", lambda t=team: self.toggle_team(t),
                image=swatch, compound="left", anchor="w", padx=10, pady=7
            )
            btn.image = swatch
            btn.grid(row=i // 4, column=i % 4, padx=4, pady=4, sticky="ew")
            self.team_buttons[team] = btn

    def toggle_team(self, team):
        if team in self.selected_teams:
            self.selected_teams.remove(team)
        elif len(self.selected_teams) < 20:
            self.selected_teams.add(team)
        else:
            self.count_label.configure(text="You already have 20 clubs. Remove one to add another.", fg="#c2003f")
            return
        self.update_clubs()

    def clear_teams(self):
        self.selected_teams.clear()
        self.update_clubs()

    def select_current_clubs(self):
        self.selected_teams = set(CURRENT_CLUBS)
        self.update_clubs()

    def update_clubs(self):
        for team, btn in self.team_buttons.items():
            if team in self.selected_teams:
                btn.configure(bg=PURPLE, fg=WHITE, activebackground=PURPLE_LIGHT, activeforeground=WHITE,
                              highlightbackground=PURPLE)
            else:
                btn.configure(bg=WHITE, fg=PURPLE, activebackground=TRACK, activeforeground=PURPLE,
                              highlightbackground="#d8cadb")
        count = len(self.selected_teams)
        note = "Simulate a new season to play it." if count == 20 else f"Add {20 - count} more to simulate."
        self.count_label.configure(text=f"{count} of 20 picked. {note}", fg=MUTED)
        ready = count == 20
        self.simulate_button.configure(state="normal" if ready else "disabled", bg=GREEN if ready else "#cbbfce")

    def run_simulation(self):
        try:
            results = run_epl_simulation(list(self.selected_teams))
        except Exception as e:
            messagebox.showerror("Error", f"Simulation failed: {e}")
            return
        if "error" in results:
            messagebox.showerror("Error", results["error"])
            return

        self.results = results
        seasons = f"{results['n_sims']:,}"
        self.race_note.configure(text=f"How often each club finished first in {seasons} seasons.")
        self.chances_title.configure(text=f"Chances across {seasons} seasons")
        self.week.set(WEEKS)
        self.draw_race()
        self.draw_chances()
        if self.current_view == "Clubs":
            self.show_view("Season")

    def update_week(self):
        week = self.week.get()
        self.week_label.configure(text=f"Matchweek {week}")
        matches = "match" if week == 1 else "matches"
        self.table_title.configure(text="Final table" if week == WEEKS else f"Table after {week} {matches}")
        self.previous_button.configure(state="disabled" if week == 1 else "normal")
        self.next_button.configure(state="disabled" if week == WEEKS else "normal")
        self.draw_table()
        self.draw_fixtures()

    def draw_club(self, canvas, x, y, team):
        first, second = CLUB_COLOURS[team]
        canvas.create_rectangle(x, y - 8, x + 8, y + 8, fill=first, outline="")
        canvas.create_rectangle(x + 8, y - 8, x + 16, y + 8, fill=second, outline="")
        canvas.create_rectangle(x, y - 8, x + 16, y + 8, outline="#cdbcd0")
        canvas.create_text(x + 26, y, text=team, anchor="w", fill=PURPLE, font=self.font(15, "bold"))

    def draw_bar(self, canvas, x1, x2, y, value, colour):
        end = x2 - 52
        canvas.create_rectangle(x1, y - 6, end, y + 6, fill=TRACK, outline="")
        if value > 0:
            canvas.create_rectangle(x1, y - 6, x1 + (end - x1) * value / 100, y + 6, fill=colour, outline="")
        canvas.create_text(x2, y, text=percent(value), anchor="e", fill=PURPLE, font=self.font(14, "bold"))

    def draw_table(self):
        canvas = self.table_canvas
        canvas.delete("all")
        if not self.results:
            return
        width = canvas.winfo_width()
        table = self.results["weekly_results"][self.week.get() - 1][2]
        columns = [("W", "Won", 407), ("D", "Drawn", 372), ("L", "Lost", 337), ("GF", "Goals Scored", 297),
                   ("GA", "Goals Conceded", 255), ("GD", "Goal Difference", 205), ("Pts", "Points", 150)]
        form_x = width - 62

        for text, x in [("Pos", 24)] + [(c[0], width - c[2]) for c in columns] + [("Form", form_x)]:
            canvas.create_text(x, ROW / 2, text=text, fill=MUTED, font=self.font(13, "bold"))
        canvas.create_text(50, ROW / 2, text="Club", anchor="w", fill=MUTED, font=self.font(13, "bold"))

        for i, row in table.iterrows():
            top = ROW * (i + 1)
            y = top + ROW / 2
            canvas.create_line(0, top, width, top, fill=LINE)
            if i < 4 or i >= len(table) - 3:
                canvas.create_rectangle(0, top + 1, 4, top + ROW, fill=BLUE if i < 4 else PINK, outline="")
            canvas.create_text(24, y, text=i + 1, fill=PURPLE, font=self.font(15, "bold"))
            self.draw_club(canvas, 50, y, row["Team"])
            for heading, name, from_right in columns:
                value = f"{row[name]:+d}" if heading == "GD" and row[name] else row[name]
                font = self.font(17, "bold") if heading == "Pts" else self.font(15)
                canvas.create_text(width - from_right, y, text=value, fill=PURPLE, font=font)
            left = form_x - (len(row["Form"]) * 23 - 3) / 2
            for j, result in enumerate(row["Form"]):
                bg, fg = FORM_COLOURS[result]
                x = left + j * 23
                canvas.create_rectangle(x, y - 10, x + 20, y + 10, fill=bg, outline="")
                canvas.create_text(x + 10, y, text=result, fill=fg, font=self.font(12, "bold"))

    def draw_fixtures(self):
        canvas = self.fixtures_canvas
        canvas.delete("all")
        if not self.results:
            return
        middle = canvas.winfo_width() / 2
        for i, (home, home_goals, away_goals, away) in enumerate(self.results["fixtures"][self.week.get() - 1]):
            y = i * 34 + 17
            home_font = self.font(13, "bold" if home_goals > away_goals else "normal")
            away_font = self.font(13, "bold" if away_goals > home_goals else "normal")
            canvas.create_text(middle - 40, y, text=home, anchor="e", fill=PURPLE, font=home_font)
            canvas.create_rectangle(middle - 31, y - 13, middle + 31, y + 13, fill=PURPLE, outline="")
            canvas.create_text(middle, y, text=f"{home_goals} \u2013 {away_goals}", fill=WHITE, font=self.font(16, "bold"))
            canvas.create_text(middle + 40, y, text=away, anchor="w", fill=PURPLE, font=away_font)

    def draw_race(self):
        canvas = self.race_canvas
        canvas.delete("all")
        if not self.results:
            return
        top_five = self.results["avg_standings"].nlargest(5, "Title %")
        for i, (_, row) in enumerate(top_five.iterrows()):
            y = i * 28 + 14
            canvas.create_text(0, y, text=row["Team"], anchor="w", fill=PURPLE, font=self.font(14, "bold"))
            self.draw_bar(canvas, 180, canvas.winfo_width(), y, row["Title %"], PURPLE)

    def draw_chances(self):
        canvas = self.chances_canvas
        canvas.delete("all")
        if not self.results:
            return
        width = canvas.winfo_width()
        bars = [("Champions", "Title %", PURPLE, 0.40), ("Top four", "Top 4 %", BLUE, 0.61),
                ("Relegated", "Relegation %", PINK, 0.82)]
        bar_width = width * 0.17
        canvas.create_text(4, ROW / 2, text="Club", anchor="w", fill=MUTED, font=self.font(13, "bold"))
        canvas.create_text(width * 0.31, ROW / 2, text="Avg points", fill=MUTED, font=self.font(13, "bold"))
        for heading, _, _, x in bars:
            canvas.create_text(width * x, ROW / 2, text=heading, anchor="w", fill=MUTED, font=self.font(13, "bold"))
        for i, row in self.results["avg_standings"].iterrows():
            top = ROW * (i + 1)
            y = top + ROW / 2
            canvas.create_line(0, top, width, top, fill=LINE)
            self.draw_club(canvas, 4, y, row["Team"])
            canvas.create_text(width * 0.31, y, text=f"{row['Points']:.1f}", fill=PURPLE, font=self.font(15, "bold"))
            for _, name, colour, x in bars:
                self.draw_bar(canvas, width * x, width * x + bar_width, y, row[name], colour)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    root = tk.Tk()
    app = EPLTeamSelectorApp(root)
    app.run()
