"""Forecast the rest of the real Premier League season and write site/data.json.

Finished matches keep their real scores. The rest are simulated: from the bookmakers' odds
where those are published (usually the next round), otherwise from the model's ratings.
"""
import gzip
import io
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from main import RATING_SD, GoalsModel, goals_from_odds, load_matches, outcome_probs, season_totals

FPL_URL = "https://fantasy.premierleague.com/api/{}/"
ODDS_URL = "https://www.football-data.co.uk/fixtures.csv"
OUTPUT = Path(__file__).resolve().parent / "site" / "data.json"
N_SIMS = 20_000

# Official feed name -> name in matches.csv (only where they differ).
FEED_NAMES = {
    "Man Utd": "Man United", "Spurs": "Tottenham", "Coventry City": "Coventry",
    "Hull City": "Hull", "Ipswich Town": "Ipswich", "Leeds United": "Leeds",
    "Leicester City": "Leicester", "Luton Town": "Luton", "Norwich City": "Norwich",
    "Sheffield Utd": "Sheffield United", "Sheffield Wed": "Sheffield Weds",
    "Birmingham City": "Birmingham", "Derby County": "Derby", "Stoke City": "Stoke",
    "Swansea City": "Swansea", "Cardiff City": "Cardiff",
}
# Points taken off by the league this season, e.g. {"Everton": 8}. The feeds do not include these.
DEDUCTIONS = {}


def download(url, attempts=3):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"})
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                body = response.read()
                return gzip.decompress(body) if response.headers.get("Content-Encoding") == "gzip" else body
        except OSError:
            if attempt == attempts - 1:
                raise
            time.sleep(5 * (attempt + 1))


def load_season():
    """Every fixture of the current season, with scores for the finished ones."""
    clubs = json.loads(download(FPL_URL.format("bootstrap-static")))["teams"]
    names = {club["id"]: FEED_NAMES.get(club["name"], club["name"]) for club in clubs}
    season = pd.DataFrame([{
        "Home": names[f["team_h"]], "Away": names[f["team_a"]], "Kickoff": f["kickoff_time"],
        "Finished": bool(f["finished"] or f["finished_provisional"]),
        "HomeGoals": f["team_h_score"], "AwayGoals": f["team_a_score"],
    } for f in json.loads(download(FPL_URL.format("fixtures")))])
    if len(season) != 380 or len(names) != 20:
        raise ValueError(f"Expected 380 fixtures and 20 clubs, got {len(season)} and {len(names)}.")
    return sorted(names.values()), season


def load_odds():
    """Average bookmaker odds for upcoming matches, keyed by (home, away)."""
    table = pd.read_csv(io.BytesIO(download(ODDS_URL)), encoding="utf-8-sig")
    table = table[table["Div"] == "E0"].dropna(subset=["AvgH", "AvgD", "AvgA"])
    return {(r.HomeTeam, r.AwayTeam): (r.AvgH, r.AvgD, r.AvgA) for r in table.itertuples()}


def build():
    teams, season = load_season()
    index = {team: i for i, team in enumerate(teams)}
    matches = load_matches(recent_only=True)
    model = GoalsModel().fit(matches)
    unknown = [team for team in teams if team not in model.index]
    if unknown:
        raise ValueError(f"No recent matches for {unknown}. Add them to FEED_NAMES.")
    attack, defence = model.ratings(teams)

    done = season[season["Finished"]]
    left = season[~season["Finished"]].sort_values("Kickoff", na_position="last")

    def sides(games):
        return games["Home"].map(index).to_numpy(dtype=int), games["Away"].map(index).to_numpy(dtype=int)

    home, away = sides(done)
    scores = (done[[col]].to_numpy(dtype=int).T for col in ("HomeGoals", "AwayGoals"))
    points, scored, conceded = (t[0] for t in season_totals(home, away, *scores, 20))
    points = points - np.array([DEDUCTIONS.get(team, 0) for team in teams])
    played = np.bincount(np.concatenate([home, away]), minlength=20)

    home, away = sides(left)
    published = load_odds()
    nan = (np.nan,) * 3
    odds = np.array([published.get(pair, nan) for pair in zip(left["Home"], left["Away"])], dtype=float).reshape(-1, 3)
    priced = (np.nan_to_num(odds) > 1).all(axis=1)
    market = goals_from_odds(odds)

    home_rate = np.exp(model.log_home + attack[home] - defence[away])
    away_rate = np.exp(model.log_away + attack[away] - defence[home])
    chances = outcome_probs(home_rate, away_rate)
    implied = 1 / odds[priced]
    chances[priced] = implied / implied.sum(axis=1, keepdims=True)

    rng = np.random.default_rng(0)
    sim_attack = attack + rng.normal(0, RATING_SD, (N_SIMS, 20))
    sim_defence = defence + rng.normal(0, RATING_SD, (N_SIMS, 20))
    home_sim = np.exp(model.log_home + sim_attack[:, home] - sim_defence[:, away])
    away_sim = np.exp(model.log_away + sim_attack[:, away] - sim_defence[:, home])
    home_sim[:, priced], away_sim[:, priced] = market[priced, 0], market[priced, 1]
    totals = season_totals(home, away, rng.poisson(home_sim), rng.poisson(away_sim), 20)
    final_points, final_for, final_against = (now + rest for now, rest in zip((points, scored, conceded), totals))

    def rank(pts, goals_for, goals_against):
        score = pts * 1_000_000 + (goals_for - goals_against) * 1_000 + goals_for
        return (-score).argsort(axis=-1, kind="stable").argsort(axis=-1)

    final_rank = rank(final_points, final_for, final_against)
    now = rank(points, scored, conceded)
    low, high = np.percentile(final_points, [10, 90], axis=0)
    first_kickoff = pd.to_datetime(season["Kickoff"].dropna()).min()

    return {
        "season": f"{first_kickoff.year}-{(first_kickoff.year + 1) % 100:02d}",
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "ratings_to": f"{matches['Date'].max():%Y-%m-%d}",
        "sims": N_SIMS,
        "log_home": round(float(model.log_home), 4),
        "log_away": round(float(model.log_away), 4),
        "teams": [{
            "name": team, "now": int(now[i]) + 1, "played": int(played[i]), "points": int(points[i]),
            "gd": int(scored[i] - conceded[i]), "deducted": DEDUCTIONS.get(team, 0),
            "expected": round(float(final_points[:, i].mean()), 1), "low": int(low[i]), "high": int(high[i]),
            "positions": [round(float(p), 5) for p in np.bincount(final_rank[:, i], minlength=20) / N_SIMS],
            "attack": round(float(attack[i]), 4), "defence": round(float(defence[i]), 4),
        } for i, team in enumerate(teams)],
        "fixtures": [{
            "home": int(h), "away": int(a), "kickoff": k if isinstance(k, str) else None,
            "chances": [round(float(c), 4) for c in p], "odds": bool(o),
        } for h, a, k, p, o in zip(home, away, left["Kickoff"], chances, priced)],
    }


if __name__ == "__main__":
    data = build()
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(data, separators=(",", ":")))
    print(f"{data['season']}: {len(data['fixtures'])} matches left, "
          f"{sum(f['odds'] for f in data['fixtures'])} with odds.")
    for t in sorted(data["teams"], key=lambda t: -t["expected"]):
        p = t["positions"]
        print(f"{t['name']:16}{t['now']:3}{t['points']:4} -> {t['expected']:5}  "
              f"title {p[0]:5.1%}  top 4 {sum(p[:4]):5.1%}  down {sum(p[17:]):5.1%}")
