const $ = (id) => document.getElementById(id);
const sum = (list) => list.reduce((a, b) => a + b, 0);

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function percent(p) {
  if (p === 0) return "–";
  if (p < 0.01) return "<1%";
  if (p > 0.99 && p < 1) return ">99%";
  return `${Math.round(p * 100)}%`;
}

function ordinal(n) {
  const teen = n % 100 > 10 && n % 100 < 14;
  return n + ((!teen && { 1: "st", 2: "nd", 3: "rd" }[n % 10]) || "th");
}

const format = (options) => {
  const formatter = new Intl.DateTimeFormat("en-GB", options);
  return (iso) => formatter.format(new Date(iso));
};
const dayName = format({ weekday: "long", day: "numeric", month: "long" });
const shortDay = format({ day: "numeric", month: "short" });
const clock = format({ hour: "2-digit", minute: "2-digit" });
const stamp = format({ day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit" });

function chancesBar(chances) {
  const bar = el("div", "chances");
  [["home", "Home win"], ["draw", "Draw"], ["away", "Away win"]].forEach(([name, label], i) => {
    const part = el("span", name);
    part.style.flexGrow = chances[i];
    part.style.flexBasis = 0;
    part.title = `${label}: ${percent(chances[i])}`;
    part.append(el("span", "sr", `${label} `), percent(chances[i]));
    bar.append(part);
  });
  return bar;
}

function matchList(fixtures, teams, when) {
  const list = el("ul", "matches");
  for (const f of fixtures) {
    const item = el("li");
    const pair = el("div", "pair", teams[f.home].name);
    pair.append(el("span", "", " v "), teams[f.away].name);
    item.append(el("div", "time", f.kickoff ? when(f.kickoff) : "Date to be set"), pair, chancesBar(f.chances));
    list.append(item);
  }
  return list;
}

function showIntro({ teams, sims }) {
  const [first, second] = [...teams].sort((a, b) => b.positions[0] - a.positions[0]);
  $("intro").textContent = first.positions[0] === 1
    ? `${first.name} win the title in every one of our ${sims.toLocaleString("en-GB")} simulations of the rest of the season.`
    : `We played out the rest of the season ${sims.toLocaleString("en-GB")} times. ` +
      `${first.name} win the title in ${percent(first.positions[0])} of them, ahead of ${second.name} on ${percent(second.positions[0])}.`;
}

function showTable({ teams, fixtures }) {
  const order = teams.map((_, i) => i).sort((a, b) => teams[b].expected - teams[a].expected);
  for (const i of order) {
    const team = teams[i];
    const row = el("tr", "club");
    row.append(el("td", "num now", team.now));

    const button = el("button", "club-button", team.name);
    button.type = "button";
    button.setAttribute("aria-expanded", "false");
    const name = el("td");
    name.append(button);
    if (team.deducted) name.append(el("span", "range", `${team.deducted} points deducted`));
    row.append(name, el("td", "num points", team.points));

    const strip = el("div", "strip");
    const tallest = Math.max(...team.positions);
    team.positions.forEach((p, place) => {
      const slot = el("span");
      slot.title = `${ordinal(place + 1)}: ${percent(p)}`;
      if (p > 0) {
        const bar = el("i");
        bar.style.height = `${Math.max(2, (p / tallest) * 100)}%`;
        slot.append(bar);
      }
      strip.append(slot);
    });
    const likely = team.positions.indexOf(tallest) + 1;
    strip.setAttribute("role", "img");
    strip.setAttribute("aria-label", `Most often ${ordinal(likely)}, in ${percent(tallest)} of simulations`);
    const stripCell = el("td", "strip-cell");
    stripCell.append(strip);

    const final = el("td", "num final", Math.round(team.expected));
    final.append(el("span", "range", `${team.low} to ${team.high}`));
    row.append(stripCell, final);
    const p = team.positions;
    for (const [label, value] of [["Title", p[0]], ["Top 4", sum(p.slice(0, 4))], ["Down", sum(p.slice(17))]]) {
      const cell = el("td", "num chance", percent(Math.min(1, value)));
      cell.dataset.label = label;
      row.append(cell);
    }

    let detail = null;
    row.addEventListener("click", () => {
      if (!detail) {
        detail = el("tr", "detail");
        detail.hidden = true;
        const cell = el("td");
        cell.colSpan = 8;
        const games = fixtures.filter((f) => f.home === i || f.away === i);
        cell.append(el("h3", "", games.length ? `${team.name}'s remaining matches` : `${team.name} have finished their season`));
        cell.append(matchList(games, teams, shortDay));
        detail.append(cell);
        row.after(detail);
      }
      detail.hidden = !detail.hidden;
      row.classList.toggle("open", !detail.hidden);
      button.setAttribute("aria-expanded", String(!detail.hidden));
    });
    $("rows").append(row);
  }
}

function showMatches({ teams, fixtures }) {
  const dated = fixtures.filter((f) => f.kickoff);
  let shown = 0;
  const more = el("button", "more", "Show more matches");
  more.type = "button";
  const show = () => {
    // Add whole days until at least ten more matches are on the page.
    const target = shown + 10;
    while (shown < dated.length && shown < target) {
      const day = dayName(dated[shown].kickoff);
      const games = [];
      while (shown < dated.length && dayName(dated[shown].kickoff) === day) games.push(dated[shown++]);
      $("days").append(el("h3", "", day), matchList(games, teams, clock));
    }
    if (shown >= dated.length) more.remove();
  };
  if (!dated.length) {
    $("days").append(el("p", "note", "No matches are scheduled right now."));
    return;
  }
  $("days").after(more);
  show();
  more.addEventListener("click", show);
}

function poisson(rate) {
  const chances = [Math.exp(-rate)];
  for (let goals = 1; goals < 16; goals++) chances.push((chances[goals - 1] * rate) / goals);
  return chances;
}

function showComparison({ teams, log_home, log_away }) {
  const home = $("pick-home");
  const away = $("pick-away");
  teams.forEach((team, i) => {
    home.add(new Option(team.name, i));
    away.add(new Option(team.name, i));
  });
  const [first, second] = teams.map((_, i) => i).sort((a, b) => teams[b].expected - teams[a].expected);
  home.value = first;
  away.value = second;

  const update = () => {
    const result = $("result");
    result.replaceChildren();
    if (home.value === away.value) {
      result.append(el("p", "", "Choose two different clubs."));
      return;
    }
    const h = teams[home.value];
    const a = teams[away.value];
    const homeGoals = poisson(Math.exp(log_home + h.attack - a.defence));
    const awayGoals = poisson(Math.exp(log_away + a.attack - h.defence));
    const chances = [0, 0, 0];
    const scores = [];
    homeGoals.forEach((p, x) => awayGoals.forEach((q, y) => {
      chances[x > y ? 0 : x === y ? 1 : 2] += p * q;
      scores.push([p * q, `${x}-${y}`]);
    }));
    scores.sort((x, y) => y[0] - x[0]);
    const total = sum(chances);
    const key = el("p", "key");
    key.append(el("span", "home", `${h.name} win`), el("span", "draw", "Draw"), el("span", "away", `${a.name} win`));
    result.append(chancesBar(chances.map((c) => c / total)), key);
    const likely = scores.slice(0, 3).map(([p, score]) => `${score} (${percent(p)})`);
    result.append(el("p", "", `Most likely scores: ${likely.join(", ")}`));
  };
  home.addEventListener("change", update);
  away.addEventListener("change", update);
  update();
}

fetch("data.json", { cache: "no-cache" })
  .then((response) => {
    if (!response.ok) throw new Error(`data.json: ${response.status}`);
    return response.json();
  })
  .then((data) => {
    document.title = `Premier League ${data.season} forecast`;
    showIntro(data);
    showTable(data);
    showMatches(data);
    showComparison(data);
    $("updated").textContent = `Forecast updated ${stamp(data.generated)}, your local time.`;
    $("main").hidden = false;
    if (location.hash) document.querySelector(location.hash)?.scrollIntoView();
  })
  .catch((error) => {
    console.error(error);
    $("intro").textContent = "The forecast did not load. Check your connection and refresh the page.";
  });
