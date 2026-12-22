"""Premier League season simulator.

Every team gets an attack and a defence rating, learned from the goals, shots and
betting odds of its recent matches with a time-weighted Poisson model. Seasons are then simulated by drawing scores
from those ratings, so a match's result always follows from its score.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import poisson

DATA_FILE = Path(__file__).resolve().parent / "matches.csv"
REQUIRED_COLS = [
    "Date", "Division", "HomeTeam", "AwayTeam", "HomeGoals", "AwayGoals",
    "HomeShots", "AwayShots", "HomeTarget", "AwayTarget", "HomeCorners", "AwayCorners",
    "OddsHome", "OddsDraw", "OddsAway",
]

# Tuned with backtest.py.
GOALS_WEIGHT, SHOTS_WEIGHT, ODDS_WEIGHT = 0.3, 0.1, 0.6
HALF_LIFE_DAYS = 135   # a match this old counts half as much as one played today
MAX_AGE_DAYS = 7 * HALF_LIFE_DAYS  # older matches carry almost no weight, so skip them
PRIOR_STRENGTH = 0.3   # how strongly ratings are pulled towards their starting level
RATING_SD = 0.10       # uncertainty in each rating, redrawn for every simulated season

SECOND_TIER_RATING = -0.25  # starting level outside the top flight (0 = average top-flight club)
# Goals per shot on target, other shot and corner, fitted on 2000-01 to 2011-12.
SHOT_VALUES = np.array([0.2035, 0.0193, -0.0143])
GOALS_PER_MATCH = 2.7

N_SIMULATIONS = 2000

# Full club name -> name used in the dataset (only where they differ).
DATASET_NAMES = {
    "Birmingham City": "Birmingham",
    "Blackburn Rovers": "Blackburn",
    "Bolton Wanderers": "Bolton",
    "Bradford City": "Bradford",
    "Brighton & Hove Albion": "Brighton",
    "Cardiff City": "Cardiff",
    "Charlton Athletic": "Charlton",
    "Coventry City": "Coventry",
    "Derby County": "Derby",
    "Huddersfield Town": "Huddersfield",
    "Hull City": "Hull",
    "Ipswich Town": "Ipswich",
    "Leeds United": "Leeds",
    "Leicester City": "Leicester",
    "Luton Town": "Luton",
    "Manchester City": "Man City",
    "Manchester United": "Man United",
    "Newcastle United": "Newcastle",
    "Norwich City": "Norwich",
    "Nottingham Forest": "Nott'm Forest",
    "Queens Park Rangers": "QPR",
    "Sheffield Wednesday": "Sheffield Weds",
    "Stoke City": "Stoke",
    "Swansea City": "Swansea",
    "Tottenham Hotspur": "Tottenham",
    "West Bromwich Albion": "West Brom",
    "West Ham United": "West Ham",
    "Wigan Athletic": "Wigan",
    "Wolverhampton Wanderers": "Wolves",
}


def outcome_probs(home_rate, away_rate):
    """P(home win), P(draw), P(away win) for each pair of expected goals."""
    goals = np.arange(16)
    home = poisson.pmf(goals, np.asarray(home_rate)[:, None])
    away = poisson.pmf(goals, np.asarray(away_rate)[:, None])
    grid = home[:, :, None] * away[:, None, :]
    margin = goals[:, None] - goals[None, :]
    probs = np.stack([grid[:, m].sum(axis=1) for m in (margin > 0, margin == 0, margin < 0)], axis=1)
    return probs / probs.sum(axis=1, keepdims=True)


def goals_from_odds(odds):
    """Expected (home, away) goals implied by home/draw/away odds; NaN where missing."""
    expected = np.full((len(odds), 2), np.nan)
    valid = (np.nan_to_num(odds) > 1).all(axis=1)
    chances = 1 / odds[valid]
    chances /= chances.sum(axis=1, keepdims=True)
    target = chances[:, 0] - chances[:, 2]
    # Bisect on the home side's share of the goals until the win chances match.
    low, high = np.full(len(target), 0.02), np.full(len(target), 0.98)
    for _ in range(25):
        share = (low + high) / 2
        probs = outcome_probs(GOALS_PER_MATCH * share, GOALS_PER_MATCH * (1 - share))
        too_low = probs[:, 0] - probs[:, 2] < target
        low, high = np.where(too_low, share, low), np.where(too_low, high, share)
    expected[valid] = GOALS_PER_MATCH * np.column_stack([share, 1 - share])
    return expected


def goals_from_shots(matches, side):
    on_target = matches[f"{side}Target"]
    counts = [on_target, matches[f"{side}Shots"] - on_target, matches[f"{side}Corners"]]
    return np.maximum(np.column_stack(counts).astype(float) @ SHOT_VALUES, 0.05)


def add_performance(matches):
    """Add how well each side played, in goals: a mix of goals, shots and odds."""
    odds_goals = goals_from_odds(matches[["OddsHome", "OddsDraw", "OddsAway"]].to_numpy(dtype=float))
    weights = np.array([GOALS_WEIGHT, SHOTS_WEIGHT, ODDS_WEIGHT])
    for i, side in enumerate(("Home", "Away")):
        signals = np.column_stack([
            matches[f"{side}Goals"].astype(float), goals_from_shots(matches, side), odds_goals[:, i],
        ])
        used = weights * ~np.isnan(signals)
        matches[f"{side}Performance"] = (used * np.nan_to_num(signals)).sum(axis=1) / used.sum(axis=1)
    return matches


def load_matches(path=DATA_FILE, recent_only=False):
    matches = pd.read_csv(path, parse_dates=["Date"])
    missing = [col for col in REQUIRED_COLS if col not in matches.columns]
    if missing:
        raise ValueError(f"{path.name} is missing columns {missing}.")
    if recent_only:
        matches = matches[matches["Date"] > matches["Date"].max() - pd.Timedelta(days=MAX_AGE_DAYS)]
    matches = matches.sort_values("Date", kind="stable").reset_index(drop=True)
    # A season is named after the year it starts in. 2019-20 finished in late July.
    matches["Season"] = matches["Date"].dt.year - (matches["Date"].dt.month < 8)
    return add_performance(matches)


class GoalsModel:
    """expected goals = exp(venue average + own attack - opponent defence)"""

    def fit(self, matches, as_of=None):
        as_of = as_of or matches["Date"].max() + pd.Timedelta(days=1)
        age = (as_of - matches["Date"]).dt.days
        recent = (age > 0) & (age < MAX_AGE_DAYS)
        matches = matches[recent]
        weight = 0.5 ** (age[recent].to_numpy() / HALF_LIFE_DAYS)

        self.teams = sorted(set(matches["HomeTeam"]) | set(matches["AwayTeam"]))
        self.index = {team: i for i, team in enumerate(self.teams)}
        n = len(self.teams)
        home = matches["HomeTeam"].map(self.index).to_numpy()
        away = matches["AwayTeam"].map(self.index).to_numpy()
        home_goals = matches["HomePerformance"].to_numpy()
        away_goals = matches["AwayPerformance"].to_numpy()
        top_flight = (matches["Division"] == "E0").to_numpy()

        # Fixed rather than fitted, so that a rating of 0 means "average top-flight club".
        self.log_home = np.log(np.average(home_goals[top_flight], weights=weight[top_flight]))
        self.log_away = np.log(np.average(away_goals[top_flight], weights=weight[top_flight]))

        latest_division = np.zeros(n, dtype=bool)
        for h, a, top in zip(home, away, top_flight):
            latest_division[h] = latest_division[a] = top
        prior = np.tile(np.where(latest_division, 0.0, SECOND_TIER_RATING), 2)
        second_tier = (~top_flight).astype(float)

        def loss(params):
            attack, defence, scoring = params[:n], params[n:2 * n], params[2 * n]
            home_rate = np.exp(self.log_home + second_tier * scoring + attack[home] - defence[away])
            away_rate = np.exp(self.log_away + second_tier * scoring + attack[away] - defence[home])
            pull = params[:2 * n] - prior
            value = (
                weight @ (home_rate - home_goals * np.log(home_rate))
                + weight @ (away_rate - away_goals * np.log(away_rate))
                + PRIOR_STRENGTH / 2 * pull @ pull
            )
            home_err = weight * (home_rate - home_goals)
            away_err = weight * (away_rate - away_goals)
            grad_attack = np.bincount(home, home_err, n) + np.bincount(away, away_err, n)
            grad_defence = -np.bincount(away, home_err, n) - np.bincount(home, away_err, n)
            gradient = np.concatenate([grad_attack, grad_defence]) + PRIOR_STRENGTH * pull
            return value, np.append(gradient, second_tier @ (home_err + away_err))

        params = minimize(loss, np.append(prior, 0.0), jac=True, method="L-BFGS-B").x
        self.attack, self.defence = params[:n], params[n:2 * n]
        return self

    def ratings(self, teams):
        """Attack and defence arrays; teams without recent matches get the second-tier level."""
        known = [self.index.get(team) for team in teams]
        attack = [SECOND_TIER_RATING if i is None else self.attack[i] for i in known]
        defence = [SECOND_TIER_RATING if i is None else self.defence[i] for i in known]
        return np.array(attack), np.array(defence)


def generate_schedule(teams):
    """Double round robin with home and away games spread evenly.

    The second half repeats the first with venues swapped.
    """
    n = len(teams)
    order = list(teams)
    first_half = []
    for week in range(n - 1):
        games = []
        for j in range(n // 2):
            pair = (order[j], order[n - 1 - j])
            swap = week % 2 if j == 0 else j % 2
            games.append(pair[::-1] if swap else pair)
        first_half.append(games)
        order = [order[0], order[-1]] + order[1:-1]
    return first_half + [[(a, h) for h, a in games] for games in first_half]


def simulate_goals(model, dataset_names, home, away, n_sims, rng, rating_sd=RATING_SD):
    """Goals for every match in every simulated season, shape (n_sims, n_matches)."""
    attack, defence = model.ratings(dataset_names)
    shape = (n_sims, len(dataset_names))
    attack = attack + rng.normal(0, rating_sd, shape)
    defence = defence + rng.normal(0, rating_sd, shape)
    home_goals = rng.poisson(np.exp(model.log_home + attack[:, home] - defence[:, away]))
    away_goals = rng.poisson(np.exp(model.log_away + attack[:, away] - defence[:, home]))
    return home_goals, away_goals


def season_totals(home, away, home_goals, away_goals, n_teams):
    """Points, goals for and goals against per team, each (n_sims, n_teams)."""
    is_home = np.eye(n_teams, dtype=int)[home]
    is_away = np.eye(n_teams, dtype=int)[away]
    draw = home_goals == away_goals
    home_points = 3 * (home_goals > away_goals) + draw
    away_points = 3 * (away_goals > home_goals) + draw
    points = home_points @ is_home + away_points @ is_away
    scored = home_goals @ is_home + away_goals @ is_away
    conceded = away_goals @ is_home + home_goals @ is_away
    return points, scored, conceded


def make_table(teams, points, scored, conceded, **extra):
    table = pd.DataFrame({
        "Team": teams,
        "Points": points,
        "Goal Difference": scored - conceded,
        "Goals Scored": scored,
        "Goals Conceded": conceded,
        **extra,
    })
    order = ["Points", "Goal Difference", "Goals Scored"]
    return table.sort_values(order, ascending=False).reset_index(drop=True)


@lru_cache(maxsize=1)
def fitted_model():
    return GoalsModel().fit(load_matches(recent_only=True))


def run_epl_simulation(teams, n_sims=N_SIMULATIONS, seed=None):
    """Simulate a season for 20 teams.

    Returns one season week by week ("weekly_results", "fixtures", "final_standings")
    and the average over n_sims seasons with finishing chances ("avg_standings").
    """
    teams = sorted(teams)
    if len(teams) != 20 or len(set(teams)) != 20:
        return {"error": "Please provide exactly 20 different teams."}
    try:
        model = fitted_model()
    except FileNotFoundError:
        return {"error": f"'{DATA_FILE.name}' not found. It should be next to main.py."}
    except ValueError as e:
        return {"error": str(e)}

    rng = np.random.default_rng(seed)
    n = len(teams)
    schedule = generate_schedule([int(i) for i in rng.permutation(n)])
    home, away = np.array([game for week in schedule for game in week]).T
    dataset_names = [DATASET_NAMES.get(team, team) for team in teams]
    home_goals, away_goals = simulate_goals(model, dataset_names, home, away, n_sims, rng)

    weekly_results = []
    fixtures = []
    form = [""] * n
    per_week = n // 2
    for week in range(1, len(schedule) + 1):
        results = []
        scores = []
        for m in range((week - 1) * per_week, week * per_week):
            hg, ag = home_goals[0, m], away_goals[0, m]
            label = "Home Win" if hg > ag else "Away Win" if ag > hg else "Draw"
            results.append(f"{teams[home[m]]} {hg}-{ag} {teams[away[m]]} ({label})")
            scores.append((teams[home[m]], int(hg), int(ag), teams[away[m]]))
            form[home[m]] += "W" if hg > ag else "L" if ag > hg else "D"
            form[away[m]] += "W" if ag > hg else "L" if hg > ag else "D"
        fixtures.append(scores)
        played = slice(0, week * per_week)
        totals = season_totals(home[played], away[played],
                               home_goals[:1, played], away_goals[:1, played], n)
        table = make_table(
            teams, *(t[0] for t in totals),
            Won=[f.count("W") for f in form],
            Drawn=[f.count("D") for f in form],
            Lost=[f.count("L") for f in form],
            Form=[f[-5:] for f in form],
        )
        weekly_results.append((week, results, table))

    points, scored, conceded = season_totals(home, away, home_goals, away_goals, n)
    score = points * 1_000_000 + (scored - conceded) * 1_000 + scored
    position = (-score).argsort(axis=1, kind="stable").argsort(axis=1) + 1
    avg_standings = make_table(
        teams, points.mean(axis=0), scored.mean(axis=0), conceded.mean(axis=0),
        **{
            "Title %": 100 * (position == 1).mean(axis=0),
            "Top 4 %": 100 * (position <= 4).mean(axis=0),
            "Relegation %": 100 * (position > n - 3).mean(axis=0),
        },
    )
    return {
        "weekly_results": weekly_results,
        "fixtures": fixtures,
        "final_standings": weekly_results[-1][2],
        "avg_standings": avg_standings,
        "n_sims": n_sims,
    }
