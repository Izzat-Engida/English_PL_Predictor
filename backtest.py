"""Check the model on matches it has not seen.

Week by week: ratings are refitted before each round, using only earlier matches.
Whole season: all 380 matches are predicted from the ratings in August.
Settings were chosen on the TUNE seasons; TEST seasons only report the result.
"""
import numpy as np
import pandas as pd

import main
from main import GoalsModel, load_matches, outcome_probs, season_totals, simulate_goals

TUNE = range(2012, 2021)
TEST = range(2021, 2026)


def top_flight(matches, season):
    return matches[(matches["Season"] == season) & (matches["Division"] == "E0")]


def predict(model, games):
    home_attack, home_defence = model.ratings(games["HomeTeam"])
    away_attack, away_defence = model.ratings(games["AwayTeam"])
    return outcome_probs(
        np.exp(model.log_home + home_attack - away_defence),
        np.exp(model.log_away + away_attack - home_defence),
    )


def outcomes(games):
    home, away = games["HomeGoals"], games["AwayGoals"]
    return np.where(home > away, 0, np.where(home == away, 1, 2))


def score(probs, actual):
    log_loss = -np.log(probs[np.arange(len(actual)), actual]).mean()
    return f"log loss {log_loss:.4f}   correct results {(probs.argmax(axis=1) == actual).mean():.1%}"


def weekly(matches, seasons):
    probs, actual = [], []
    for season in seasons:
        games = top_flight(matches, season)
        for _, week in games.groupby((games["Date"] - games["Date"].min()).dt.days // 7):
            model = GoalsModel().fit(matches, week["Date"].min())
            probs.append(predict(model, week))
            actual.append(outcomes(week))
    return score(np.concatenate(probs), np.concatenate(actual))


def whole_season(matches, seasons, rating_sd):
    """Match score, average points error, share of real totals inside the 80% range."""
    rng = np.random.default_rng(0)
    probs, actual, errors, inside = [], [], [], []
    for season in seasons:
        games = top_flight(matches, season)
        model = GoalsModel().fit(matches, games["Date"].min())
        probs.append(predict(model, games))
        actual.append(outcomes(games))

        teams = sorted(set(games["HomeTeam"]))
        index = {team: i for i, team in enumerate(teams)}
        home, away = (games[col].map(index).to_numpy() for col in ("HomeTeam", "AwayTeam"))
        goals = simulate_goals(model, teams, home, away, 2000, rng, rating_sd)
        points = season_totals(home, away, *goals, len(teams))[0]
        real_goals = (games[[col]].to_numpy().T for col in ("HomeGoals", "AwayGoals"))
        real = season_totals(home, away, *real_goals, len(teams))[0][0]
        low, high = np.percentile(points, [10, 90], axis=0)
        errors.append(abs(points.mean(axis=0) - real))
        inside.append((real >= low) & (real <= high))
    return (f"{score(np.concatenate(probs), np.concatenate(actual))}   "
            f"points error {np.mean(errors):.1f}   inside 80% range {np.mean(inside):.0%}")


if __name__ == "__main__":
    matches = load_matches()
    for name, seasons in (("Tuning seasons", TUNE), ("Test seasons", TEST)):
        print(name)
        print("  week by week  ", weekly(matches, seasons))
        sds = (0.05, 0.1, 0.15, 0.2, 0.25) if seasons is TUNE else (main.RATING_SD,)
        for sd in sds:
            print(f"  whole season, rating sd {sd:.2f}  ", whole_season(matches, seasons, sd))

    test = pd.concat([top_flight(matches, season) for season in TEST])
    past = matches[(matches["Season"] < TEST[0]) & (matches["Division"] == "E0")]
    rates = np.bincount(outcomes(past), minlength=3) / len(past)
    print("  always the historical average  ", score(np.tile(rates, (len(test), 1)), outcomes(test)))
    implied = 1 / test[["OddsHome", "OddsDraw", "OddsAway"]].to_numpy()
    print("  bookmakers' odds for each match  ", score(implied / implied.sum(axis=1, keepdims=True), outcomes(test)))
