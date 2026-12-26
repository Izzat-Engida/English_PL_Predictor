# Premier League season simulator

Pick 20 clubs and play out a full Premier League season. The app shows every score and
the table week by week, plus each club's chance of winning the title, finishing in the
top four or going down.

![The Season tab, with the league table, fixtures and title race](screenshot.png)

This is an unofficial fan project, not affiliated with the Premier League.

## Live forecast website

**https://izzat-engida.github.io/English_PL_Predictor/**

Forecasts the rest of the real season: every club's likely finish, the chances in each
remaining match, and a comparison of any two clubs. GitHub Actions refreshes it four times a day.

To run it on your computer:

```bash
.venv/bin/python update_data.py
.venv/bin/python forecast.py
.venv/bin/python -m http.server -d site
```

Then open http://localhost:8000. Matches with published bookmakers' odds use those odds, which
are more accurate than the model. Later matches use the model's ratings.

If the league deducts points from a club, add it to `DEDUCTIONS` in `forecast.py`.

## Run the desktop app

You need Python 3 with Tkinter (on Fedora: `sudo dnf install python3-tkinter`).

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python Football.py
```

- **Season:** step through the 38 matchweeks of one simulated season.
- **Chances:** averages over 2,000 simulated seasons.
- **Clubs:** choose any 20 clubs, then press "Simulate a new season".

## Keep the data fresh

Recent matches count most, so update before you use it:

```bash
.venv/bin/python update_data.py
```

This downloads the current season's results, shots and odds for the top two divisions.

## How it works

1. Each side's performance in a match is measured in goals, as a mix of the goals it
   scored (30%), its shots and corners (10%), and what the betting odds expected (60%).
2. Every club gets an attack and a defence rating from those performances. A match from
   135 days ago counts half as much as one played today. Second-tier matches are included,
   so promoted clubs are rated on real results.
3. Scores are drawn at random from the ratings, with home advantage. Each simulated season
   also shifts the ratings slightly, because they are only estimates.

In the desktop app, a simulated season starts from zero points with today's ratings. It does not continue the
real league table.

## How accurate is it?

Tested on 2021-22 to 2025-26, using only matches played before each prediction. Lower log
loss is better.

| Prediction | Log loss | Correct results |
|---|---|---|
| This model, week by week | 0.974 | 53.1% |
| This model, whole season from August | 0.997 | 51.1% |
| Always the historical average | 1.070 | 44.2% |
| Bookmakers' odds for each match | 0.960 | 55.2% |

Football is hard to predict: even the bookmakers get only about 55% of results right.

For whole seasons, predicted points were off by 10 per club on average, and 65% of real
totals fell inside the model's 80% range. So treat the percentages as somewhat
overconfident.

XGBoost, random forest and logistic regression were also tried for whole-season
predictions. None was clearly better.

Run `.venv/bin/python backtest.py` to reproduce the table.

## Files

| File | What it does |
|---|---|
| `Football.py` | The app |
| `forecast.py` | Forecasts the rest of the real season for the website |
| `site/` | The website |
| `main.py` | Ratings and season simulation |
| `backtest.py` | Accuracy tests |
| `update_data.py` | Downloads the latest matches |
| `matches.csv` | Top two divisions, 2000-01 to now |
| `final_dataset.csv` | The original dataset, no longer used |

## Data sources

- [Club Football Match Data](https://www.kaggle.com/datasets/adamgbor/club-football-match-data-2000-2025)
  on Kaggle (MIT licence)
- [Fantasy Premier League](https://fantasy.premierleague.com/) for fixtures and live scores
- [football-data.co.uk](https://www.football-data.co.uk/) for the 2026-27 season
- `final_dataset.csv` for 90 matches from 2003 to 2005 that the Kaggle data lacks

Clubs that have not played in the top two divisions for about two and a half years, such as
Oldham and Swindon, get a default second-tier rating.
