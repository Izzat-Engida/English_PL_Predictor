"""Refresh the current season in matches.csv from football-data.co.uk."""
from datetime import date

import pandas as pd

from main import DATA_FILE, REQUIRED_COLS

URL = "https://football-data.co.uk/mmz4281/{season}/{division}.csv"
COLUMNS = {
    "Div": "Division", "FTHG": "HomeGoals", "FTAG": "AwayGoals", "HS": "HomeShots", "AS": "AwayShots",
    "HST": "HomeTarget", "AST": "AwayTarget", "HC": "HomeCorners", "AC": "AwayCorners",
    "AvgH": "OddsHome", "AvgD": "OddsDraw", "AvgA": "OddsAway",
}


def update(today=None):
    today = today or date.today()
    start = today.year - (today.month < 8)
    season = f"{start % 100:02d}{(start + 1) % 100:02d}"
    new = pd.concat([
        pd.read_csv(URL.format(season=season, division=division), encoding="utf-8-sig").rename(columns=COLUMNS)
        for division in ("E0", "E1")
    ])[REQUIRED_COLS].dropna(subset=["Date", "HomeGoals", "AwayGoals"])
    new["Date"] = pd.to_datetime(new["Date"], dayfirst=True)

    old = pd.read_csv(DATA_FILE, parse_dates=["Date"])
    old = old[old["Date"] < f"{start}-08-01"]
    matches = pd.concat([old, new]).sort_values(["Date", "Division", "HomeTeam"])
    counts = [col for col in REQUIRED_COLS if col.startswith(("Home", "Away")) and not col.endswith("Team")]
    matches[counts] = matches[counts].astype("Int64")
    matches.to_csv(DATA_FILE, index=False, date_format="%Y-%m-%d")
    print(f"{len(new)} matches this season, up to {new['Date'].max():%d %B %Y}.")


if __name__ == "__main__":
    update()
