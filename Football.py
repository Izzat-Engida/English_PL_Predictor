import tkinter as tk
from tkinter import ttk, messagebox
from main import run_epl_simulation


class EPLTeamSelectorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Premier League Season Simulator")
        self.root.geometry("900x700")


        self.all_teams = [
            "Arsenal", "Aston Villa", "Barnsley", "Birmingham City", "Blackburn Rovers", "Blackpool",
            "Bolton Wanderers", "Bournemouth", "Bradford City", "Brentford", "Brighton & Hove Albion",
            "Burnley", "Cardiff City", "Charlton Athletic", "Chelsea", "Coventry City", "Crystal Palace",
            "Derby County", "Everton", "Fulham", "Huddersfield Town", "Hull City", "Ipswich Town",
            "Leeds United", "Leicester City", "Liverpool", "Manchester City", "Manchester United",
            "Middlesbrough", "Newcastle United", "Norwich City", "Nottingham Forest", "Oldham Athletic",
            "Portsmouth", "Queens Park Rangers", "Reading", "Sheffield United", "Sheffield Wednesday",
            "Southampton", "Stoke City", "Sunderland", "Swansea City", "Swindon Town", "Tottenham Hotspur",
            "Watford", "West Bromwich Albion", "West Ham United", "Wigan Athletic", "Wolverhampton Wanderers",
            "Luton Town"
        ]
        self.selected_teams = set()
        self.team_buttons = {}
        self.create_widgets()

    def create_widgets(self):

        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.pack(fill="both", expand=True)


        team_frame = ttk.LabelFrame(main_frame, text="Select 20 Teams", padding=10)
        team_frame.pack(fill="both", expand=True, pady=5)

        canvas = tk.Canvas(team_frame)
        scrollbar = ttk.Scrollbar(team_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")


        style = ttk.Style()
        style.configure("Team.TButton", font=("Arial", 10), padding=5, background="#d9d9d9", foreground="black")
        style.configure("Selected.TButton", font=("Arial", 10), padding=5, background="#1C2526", foreground="white")
        style.map("Team.TButton",
                  background=[("active", "#e0e0e0")],
                  relief=[("pressed", "sunken"), ("!pressed", "raised")])
        style.map("Selected.TButton",
                  background=[("active", "#2A3B3D")],
                  relief=[("pressed", "sunken"), ("!pressed", "raised")])

        for i, team in enumerate(self.all_teams):
            row = i // 4
            col = i % 4
            btn = ttk.Button(
                scrollable_frame,
                text=team,
                width=20,
                command=lambda t=team: self.toggle_team(t),
                style="Team.TButton"
            )
            btn.grid(row=row, column=col, padx=5, pady=5, sticky="ew")
            self.team_buttons[team] = btn

        # Simulate button
        style.configure("Simulate.TButton", font=("Arial", 12, "bold"), padding=10)
        ttk.Button(
            main_frame,
            text="Simulate Season",
            command=self.run_simulation,
            style="Simulate.TButton"
        ).pack(pady=10)

    def toggle_team(self, team):
        if team in self.selected_teams:
            self.selected_teams.remove(team)
            self.team_buttons[team].configure(style="Team.TButton")
        else:
            if len(self.selected_teams) >= 20:
                messagebox.showwarning("Warning", "You can only select 20 teams.")
                return
            self.selected_teams.add(team)
            self.team_buttons[team].configure(style="Selected.TButton")

    def run_simulation(self):
        if len(self.selected_teams) != 20:
            messagebox.showerror("Error", "Please select exactly 20 teams.")
            return

        teams = list(self.selected_teams)
        try:
            results = run_epl_simulation(teams)
        except Exception as e:
            messagebox.showerror("Error", f"Simulation failed: {str(e)}")
            return

        if "error" in results:
            messagebox.showerror("Error", results["error"])
            return

        self.show_results(results)

    def show_results(self, results):

        results_window = tk.Toplevel(self.root)
        results_window.title("EPL Simulation Results")
        results_window.geometry("1000x600")

        main_frame = ttk.Frame(results_window, padding=10)
        main_frame.pack(fill="both", expand=True)


        week_frame = ttk.Frame(main_frame)
        week_frame.pack(fill="x", pady=5)
        ttk.Label(week_frame, text="Select Week:", font=("Arial", 12)).pack(side="left", padx=5)
        week_var = tk.StringVar()
        week_dropdown = ttk.Combobox(
            week_frame,
            textvariable=week_var,
            values=[f"Week {i}" for i in range(1, 39)] + ["Final Standings", "Average Standings"],
            state="readonly",
            width=15
        )
        week_dropdown.pack(side="left", padx=5)
        week_dropdown.set("Week 1")

        # Paned window for results and standings
        paned_window = ttk.PanedWindow(main_frame, orient=tk.HORIZONTAL)
        paned_window.pack(fill="both", expand=True, pady=5)


        left_frame = ttk.Frame(paned_window)
        paned_window.add(left_frame, weight=1)
        results_text = tk.Text(
            left_frame,
            width=40,
            height=25,
            font=("Arial", 10),
            wrap="word",
            state="normal"
        )
        results_scrollbar = ttk.Scrollbar(left_frame, orient="vertical", command=results_text.yview)
        results_text.configure(yscrollcommand=results_scrollbar.set)
        results_text.pack(side="left", fill="both", expand=True)
        results_scrollbar.pack(side="right", fill="y")


        right_frame = ttk.Frame(paned_window)
        paned_window.add(right_frame, weight=1)
        style = ttk.Style()
        style.configure("Treeview", font=("Arial", 10))
        style.configure("Treeview.Heading", font=("Arial", 12, "bold"))
        standings_tree = ttk.Treeview(
            right_frame,
            columns=("Team", "Points", "Goal Difference", "Goals Scored", "Goals Conceded"),
            show="headings",
            style="Treeview"
        )
        standings_tree.heading("Team", text="Team")
        standings_tree.heading("Points", text="Points")
        standings_tree.heading("Goal Difference", text="Goal Diff")
        standings_tree.heading("Goals Scored", text="GS")
        standings_tree.heading("Goals Conceded", text="GC")
        standings_tree.column("Team", width=150, anchor="w")
        standings_tree.column("Points", width=80, anchor="center")
        standings_tree.column("Goal Difference", width=80, anchor="center")
        standings_tree.column("Goals Scored", width=80, anchor="center")
        standings_tree.column("Goals Conceded", width=80, anchor="center")
        standings_scrollbar = ttk.Scrollbar(right_frame, orient="vertical", command=standings_tree.yview)
        standings_tree.configure(yscrollcommand=standings_scrollbar.set)
        standings_tree.pack(side="left", fill="both", expand=True)
        standings_scrollbar.pack(side="right", fill="y")

        def update_results(event=None):
            selection = week_dropdown.get()
            results_text.delete("1.0", tk.END)
            for item in standings_tree.get_children():
                standings_tree.delete(item)

            if selection == "Final Standings":
                results_text.insert(tk.END, "Final EPL Standings:\n\n")
                final_standings = results["final_standings"]
                results_text.insert(tk.END, final_standings.to_string(index=False))
                for _, row in final_standings.iterrows():
                    standings_tree.insert("", "end", values=(
                        row["Team"],
                        row["Points"],
                        row["Goal Difference"],
                        row["Goals Scored"],
                        row["Goals Conceded"]
                    ))
            elif selection == "Average Standings":
                results_text.insert(tk.END, "Average Standings (20 Simulations):\n\n")
                avg_standings = results["avg_standings"]
                results_text.insert(tk.END, avg_standings.to_string(index=False))
                for _, row in avg_standings.iterrows():
                    standings_tree.insert("", "end", values=(
                        row["Team"],
                        round(row["Points"], 1),
                        round(row["Goal Difference"], 1),
                        round(row["Goals Scored"], 1),
                        round(row["Goals Conceded"], 1)
                    ))
            else:
                week_num = int(selection.split()[1]) - 1
                week_data = results["weekly_results"][week_num]
                week, matches, standings = week_data
                results_text.insert(tk.END, f"Week {week} Results:\n\n")
                for match in matches:
                    results_text.insert(tk.END, f"{match}\n")
                for _, row in standings.iterrows():
                    standings_tree.insert("", "end", values=(
                        row["Team"],
                        row["Points"],
                        row["Goal Difference"],
                        row["Goals Scored"],
                        row["Goals Conceded"]
                    ))

        week_dropdown.bind("<<ComboboxSelected>>", update_results)
        update_results()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    root = tk.Tk()
    app = EPLTeamSelectorApp(root)
    app.run()