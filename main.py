import pandas as pd
import numpy as np
import xgboost as xgb
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.metrics import accuracy_score, f1_score, make_scorer
from sklearn.preprocessing import StandardScaler, LabelEncoder
from collections import deque

def run_epl_simulation(teams):
    try:
        epl_matches = pd.read_csv("final_dataset.csv")
    except FileNotFoundError:
        return {"error": "Error: 'final_dataset.csv' not found. Ensure the file is in the directory."}


    required_cols = ['Date', 'HomeTeam', 'AwayTeam', 'FTHG', 'FTAG', 'HTFormPts', 'ATFormPts', 'HTWinStreak3', 'ATWinStreak3', 'HTGS', 'ATGS', 'DiffPts', 'HTGD', 'ATGD', 'HTGC', 'ATGC']
    optional_cols = ['HM1', 'HM2', 'HM3', 'AM1', 'AM2', 'AM3']
    missing_cols = [col for col in required_cols if col not in epl_matches.columns]
    if missing_cols:
        return {"error": f"Error: Missing columns {missing_cols}. Check dataset."}
    match_history_available = all(col in epl_matches.columns for col in optional_cols)


    epl_matches['Date'] = pd.to_datetime(epl_matches['Date'], format='%d/%m/%y', errors='coerce')
    if epl_matches['Date'].notna().any():
        epl_matches = epl_matches[epl_matches['Date'].dt.year >= 2010]
    else:
        epl_matches['Date'] = pd.NaT


    MATCH_HOME_COL = 'HomeTeam'
    MATCH_AWAY_COL = 'AwayTeam'
    MATCH_HOME_SCORE = 'FTHG'
    MATCH_AWAY_SCORE = 'FTAG'


    epl_matches['outcome'] = np.where(epl_matches[MATCH_HOME_SCORE] > epl_matches[MATCH_AWAY_SCORE], 'H',
                                      np.where(epl_matches[MATCH_HOME_SCORE] == epl_matches[MATCH_AWAY_SCORE], 'D', 'A'))
    epl_matches['HTFormGD'] = epl_matches['HTGS'] - epl_matches['HTGC']
    epl_matches['ATFormGD'] = epl_matches['ATGS'] - epl_matches['ATGC']


    label_encoder = LabelEncoder()
    epl_matches['outcome_encoded'] = label_encoder.fit_transform(epl_matches['outcome'])


    features = ['HTFormPts', 'ATFormPts', 'HTWinStreak3', 'ATWinStreak3', 'HTGS', 'ATGS', 'DiffPts', 'HTGD', 'ATGD', 'HTFormGD', 'ATFormGD']
    if match_history_available:
        for col in ['HM1', 'HM2', 'HM3', 'AM1', 'AM2', 'AM3']:
            epl_matches[col] = epl_matches[col].astype(str)
        epl_matches = pd.get_dummies(epl_matches, columns=['HM1', 'HM2', 'HM3', 'AM1', 'AM2', 'AM3'], prefix=['HM1', 'HM2', 'HM3', 'AM1', 'AM2', 'AM3'])
        dummy_cols = [col for col in epl_matches.columns if col.startswith(('HM1_', 'HM2_', 'HM3_', 'AM1_', 'AM2_', 'AM3_'))]
        features.extend(dummy_cols)
    epl_matches = epl_matches.dropna(subset=['outcome_encoded'] + features)


    X = epl_matches[features]
    y = epl_matches['outcome_encoded']


    scaler = StandardScaler()
    X = scaler.fit_transform(X)


    if len(np.unique(y)) != 3:
        return {"error": "Error: Dataset must include all outcomes (0, 1, 2). Check FTHG and FTAG."}

    param_grid = {
        'learning_rate': [0.1, 0.01],
        'n_estimators': [40, 100],
        'max_depth': [3, 5],
        'min_child_weight': [1, 3],
        'subsample': [0.8],
        'colsample_bytree': [0.8]
    }
    clf = xgb.XGBClassifier(seed=42)
    f1_scorer = make_scorer(f1_score, average='weighted')
    model = GridSearchCV(clf, param_grid, scoring=f1_scorer, cv=5, n_jobs=-1)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    model.fit(X_train, y_train)

    # Base xG for all 51 teams
    base_xg = {
        "Arsenal": 2.0, "Aston Villa": 1.5, "Barnsley": 0.9, "Birmingham City": 1.2, "Blackburn Rovers": 1.4,
        "Blackpool": 1.1, "Bolton Wanderers": 1.3, "Bournemouth": 1.4, "Bradford City": 0.9, "Brentford": 1.5,
        "Brighton & Hove Albion": 1.4, "Burnley": 1.2, "Cardiff City": 1.1, "Charlton Athletic": 1.2, "Chelsea": 2.1,
        "Coventry City": 1.0, "Crystal Palace": 1.3, "Derby County": 1.0, "Everton": 1.6, "Fulham": 1.3,
        "Huddersfield Town": 1.1, "Hull City": 1.2, "Ipswich Town": 1.1, "Leeds United": 1.5, "Leicester City": 1.5,
        "Liverpool": 2.0, "Manchester City": 2.2, "Manchester United": 2.0, "Middlesbrough": 1.2, "Newcastle United": 1.5,
        "Norwich City": 1.2, "Nottingham Forest": 1.3, "Oldham Athletic": 0.8, "Portsmouth": 1.2, "Queens Park Rangers": 1.2,
        "Reading": 1.1, "Sheffield United": 1.2, "Sheffield Wednesday": 1.0, "Southampton": 1.4, "Stoke City": 1.3,
        "Sunderland": 1.2, "Swansea City": 1.3, "Swindon Town": 0.8, "Tottenham Hotspur": 1.9, "Watford": 1.3,
        "West Bromwich Albion": 1.3, "West Ham United": 1.5, "Wigan Athletic": 1.2, "Wolverhampton Wanderers": 1.4,
        "Luton Town": 1.1
    }


    def compute_team_xg(team, matches):
        home_matches = matches[matches[MATCH_HOME_COL] == team]
        away_matches = matches[matches[MATCH_AWAY_COL] == team]
        total_matches = len(home_matches) + len(away_matches)
        if total_matches < 10:
            return base_xg.get(team, 1.0)
        goals_scored = home_matches[MATCH_HOME_SCORE].sum() + away_matches[MATCH_AWAY_SCORE].sum()
        goals_conceded = home_matches[MATCH_AWAY_SCORE].sum() + away_matches[MATCH_HOME_SCORE].sum()
        avg_goals_scored = goals_scored / total_matches if total_matches > 0 else 1.0
        avg_goals_conceded = goals_conceded / total_matches if total_matches > 0 else 1.0
        xg = (avg_goals_scored + (2.0 - avg_goals_conceded)) / 2
        return max(0.5, min(3.0, xg))

    team_xg = {team: compute_team_xg(team, epl_matches) for team in teams}

    # Generate schedule
    def generate_schedule(teams):
        n = len(teams)
        matches = []
        for i in range(n - 1):
            week_matches = []
            for j in range(n // 2):
                home = teams[j]
                away = teams[n - 1 - j]
                week_matches.append((home, away))
            matches.append(week_matches)
            teams = [teams[0]] + [teams[-1]] + teams[1:-1]
        second_half = [[(away, home) for home, away in week] for week in matches]
        return matches + second_half

    schedule = generate_schedule(teams)


    def estimate_score(outcome, matches, team1, team2, team_xg):
        avg_goals = matches[[MATCH_HOME_SCORE, MATCH_AWAY_SCORE]].mean()
        xg1 = team_xg.get(team1, 1.0)
        xg2 = team_xg.get(team2, 1.0)
        strength_factor = (xg1 / xg2) ** 1.2
        outcome_str = label_encoder.inverse_transform([outcome])[0]
        if outcome_str == 'H':
            home_goals = max(1, int(np.random.normal(avg_goals[MATCH_HOME_SCORE] * strength_factor, 0.2)))
            away_goals = max(0, int(np.random.normal(avg_goals[MATCH_AWAY_SCORE] / strength_factor, 0.2)))
        elif outcome_str == 'A':
            home_goals = max(0, int(np.random.normal(avg_goals[MATCH_HOME_SCORE] / strength_factor, 0.2)))
            away_goals = max(1, int(np.random.normal(avg_goals[MATCH_AWAY_SCORE] * strength_factor, 0.2)))
        else:
            home_goals = max(0, int(np.random.normal(avg_goals[MATCH_HOME_SCORE], 0.2)))
            away_goals = max(0, int(np.random.normal(avg_goals[MATCH_AWAY_SCORE], 0.2)))
        return (home_goals, away_goals)

    def simulate_match(team1, team2, model, features, matches, scaler, team_xg, team_form):
        default_stats = matches[features].mean().to_dict()
        if team1 in ['Ipswich', 'Leicester', 'Southampton']:
            default_stats.update({'HTFormPts': 1.0, 'HTGS': 3.0, 'HTGD': -20.0, 'HTFormGD': -20.0})
            if match_history_available:
                default_stats.update({f'HM{i}_{x}': 0.1 for i in [1, 2, 3] for x in ['W', 'D', 'L']})
                default_stats.update({f'HM1_L': 0.5, f'HM2_L': 0.5, f'HM3_L': 0.5})
        if team2 in ['Ipswich', 'Leicester', 'Southampton']:
            default_stats.update({'ATFormPts': 1.0, 'ATGS': 3.0, 'ATGD': -20.0, 'ATFormGD': -20.0})
            if match_history_available:
                default_stats.update({f'AM{i}_{x}': 0.1 for i in [1, 2, 3] for x in ['W', 'D', 'L']})
                default_stats.update({f'AM1_L': 0.5, f'AM2_L': 0.5, f'AM3_L': 0.5})
        team1_home = matches[matches[MATCH_HOME_COL] == team1]
        team2_away = matches[matches[MATCH_AWAY_COL] == team2]
        feature_values = []
        for f in features:
            if f.startswith(('HM', 'AM')):
                value = team1_home[f].mean() if (f.startswith('HM') and not team1_home.empty) else \
                        team2_away[f].mean() if (f.startswith('AM') and not team2_away.empty) else default_stats[f]
            else:
                value = team1_home[f].mean() if (not team1_home.empty and f.startswith('HT')) else \
                        team2_away[f].mean() if (not team2_away.empty and f.startswith('AT')) else default_stats[f]
            feature_values.append(value)
        X = np.array([feature_values])
        X = scaler.transform(X)
        probs = model.predict_proba(X)[0]
        xg1 = team_xg.get(team1, 1.0)
        xg2 = team_xg.get(team2, 1.0)
        strength_diff = xg1 - xg2
        adjustment = 0.9 * (1 / (1 + np.exp(-strength_diff)) - 0.5)
        idx_H = list(model.classes_).index(label_encoder.transform(['H'])[0])
        idx_A = list(model.classes_).index(label_encoder.transform(['A'])[0])
        probs[idx_H] += adjustment
        probs[idx_A] -= adjustment
        probs = np.clip(probs, 0, 1)
        probs /= probs.sum()
        if len(probs) != 3:
            probs = [1/3, 1/3, 1/3]
        outcome_encoded = np.random.choice(model.classes_, p=probs)
        outcome_str = label_encoder.inverse_transform([outcome_encoded])[0]
        if outcome_str == 'H':
            team_form[team1].append('W')
            team_form[team2].append('L')
        elif outcome_str == 'A':
            team_form[team1].append('L')
            team_form[team2].append('W')
        else:
            team_form[team1].append('D')
            team_form[team2].append('D')
        return outcome_encoded


    def simulate_season_with_schedule(teams, schedule, model, features, matches, scaler, team_xg):
        standings = {team: {'points': 0, 'goals_for': 0, 'goals_against': 0} for team in teams}
        team_form = {team: deque(maxlen=5) for team in teams}
        current_xg = team_xg.copy()
        weekly_results = []
        for week, week_matches in enumerate(schedule, 1):
            week_results = []
            for home_team, away_team in week_matches:
                outcome_encoded = simulate_match(home_team, away_team, model, features, matches, scaler, current_xg, team_form)
                home_goals, away_goals = estimate_score(outcome_encoded, matches, home_team, away_team, current_xg)
                outcome_str = label_encoder.inverse_transform([outcome_encoded])[0]
                if outcome_str == 'H':
                    standings[home_team]['points'] += 3
                    standings[home_team]['goals_for'] += home_goals
                    standings[home_team]['goals_against'] += away_goals
                    standings[away_team]['goals_for'] += away_goals
                    standings[away_team]['goals_against'] += home_goals
                    result = f"{home_team} {home_goals}-{away_goals} {away_team} (Home Win)"
                    # Update xG
                    current_xg[home_team] = min(3.0, current_xg[home_team] + 0.05)
                    current_xg[away_team] = max(0.5, current_xg[away_team] - 0.05)
                elif outcome_str == 'D':
                    standings[home_team]['points'] += 1
                    standings[away_team]['points'] += 1
                    standings[home_team]['goals_for'] += home_goals
                    standings[home_team]['goals_against'] += away_goals
                    standings[away_team]['goals_for'] += away_goals
                    standings[away_team]['goals_against'] += home_goals
                    result = f"{home_team} {home_goals}-{away_goals} {away_team} (Draw)"

                    gd_diff = home_goals - away_goals
                    current_xg[home_team] = max(0.5, min(3.0, current_xg[home_team] + 0.01 * gd_diff))
                    current_xg[away_team] = max(0.5, min(3.0, current_xg[away_team] - 0.01 * gd_diff))
                else:
                    standings[away_team]['points'] += 3
                    standings[away_team]['goals_for'] += away_goals
                    standings[away_team]['goals_against'] += home_goals
                    standings[home_team]['goals_for'] += home_goals
                    standings[home_team]['goals_against'] += away_goals
                    result = f"{home_team} {home_goals}-{away_goals} {away_team} (Away Win)"
                    # Update xG
                    current_xg[away_team] = min(3.0, current_xg[away_team] + 0.05)
                    current_xg[home_team] = max(0.5, current_xg[home_team] - 0.05)
                week_results.append(result)
            standings_df = pd.DataFrame([
                {
                    'Team': team,
                    'Points': data['points'],
                    'Goal Difference': data['goals_for'] - data['goals_against'],
                    'Goals Scored': data['goals_for'],
                    'Goals Conceded': data['goals_against']
                }
                for team, data in standings.items()
            ]).sort_values(by=['Points', 'Goal Difference'], ascending=False).reset_index(drop=True)
            weekly_results.append((week, week_results, standings_df))
        return weekly_results, standings


    weekly_results, final_standings = simulate_season_with_schedule(teams, schedule, model, features, epl_matches, scaler, team_xg)


    def run_multiple_simulations(n_sims, teams, schedule, model, features, matches, scaler, team_xg):
        all_standings = []
        for _ in range(n_sims):
            _, standings = simulate_season_with_schedule(teams, schedule, model, features, matches, scaler, team_xg)
            all_standings.append(standings)
        avg_standings = pd.DataFrame([
            {
                'Team': team,
                'Points': np.mean([s[team]['points'] for s in all_standings]),
                'Goal Difference': np.mean([s[team]['goals_for'] - s[team]['goals_against'] for s in all_standings]),
                'Goals Scored': np.mean([s[team]['goals_for'] for s in all_standings]),
                'Goals Conceded': np.mean([s[team]['goals_against'] for s in all_standings])
            }
            for team in teams
        ]).sort_values(by=['Points', 'Goal Difference'], ascending=False).reset_index(drop=True)
        return avg_standings

    avg_standings = run_multiple_simulations(20, teams, schedule, model, features, epl_matches, scaler, team_xg)

    return {
        "weekly_results": weekly_results,
        "final_standings": weekly_results[-1][2],
        "avg_standings": avg_standings
    }