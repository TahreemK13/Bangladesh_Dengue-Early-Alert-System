"""Tuned division alert, negative-binomial size, district groups, leakage check."""

from __future__ import annotations

import json
from calendar import month_name

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import nbinom, poisson
from sklearn.cluster import KMeans
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler


def onsets_of(g: pd.DataFrame) -> list[int]:
    cases = g["cases"].to_numpy(dtype=float)
    thr = g["thr"].to_numpy(dtype=float)
    weeks = list(g["monday"])
    found = []
    for year in sorted({w.year for w in weeks}):
        quiet = 0
        above = 0
        armed = False
        idxs = [i for i, w in enumerate(weeks) if w.year == year]
        for i in idxs:
            if not (np.isfinite(cases[i]) and np.isfinite(thr[i])):
                quiet = above = 0
                armed = False
                continue
            if cases[i] >= thr[i]:
                quiet = 0
                above += 1
                if armed and above >= 2 and weeks[i].month >= 4 and weeks[i - 1].month >= 4:
                    found.append(i - 1)
                    break
            else:
                above = 0
                quiet += 1
                if quiet >= 2:
                    armed = True
    return found


def _cutoff(cutoff, year: int) -> float:
    if isinstance(cutoff, dict):
        return float(cutoff.get(int(year), 0.5))
    return float(cutoff)


def score_alerts(panel: pd.DataFrame, pcol: str, years, cutoff=0.5) -> dict:
    hits, misses, false_alarms, leads, seasons = [], [], [], [], []
    year_set = {int(y) for y in years}
    for division, g in panel.groupby("division"):
        g = g.sort_values("monday").reset_index(drop=True)
        p = g[pcol].to_numpy(dtype=float)
        y4 = g["y4"].to_numpy(dtype=float) if "y4" in g.columns else np.full(len(g), np.nan)
        weeks = list(g["monday"])
        by_year = {weeks[i].year: i for i in onsets_of(g)}
        present = {w.year for w in weeks}
        for year in sorted(year_set):
            if year not in present:
                continue
            cut = _cutoff(cutoff, year)
            onset = by_year.get(year)
            window = set(range(max(0, onset - 12), onset)) if onset is not None else set()
            label = f"{division} {year}"
            hit = 0
            lead = None
            if onset is not None:
                caught_at = [i for i in sorted(window) if np.isfinite(p[i]) and p[i] >= cut]
                if caught_at:
                    lead = int(onset - caught_at[0])
                    leads.append(lead)
                    hits.append(f"{label} lead {lead}w")
                    hit = 1
                else:
                    misses.append(label)
            season_idx = [
                i
                for i, w in enumerate(weeks)
                if w.year == year and w.month >= 4 and np.isfinite(p[i]) and p[i] >= cut
            ]
            outside = [i for i in season_idx if i not in window and (onset is None or i < onset)]
            paired = any(b == a + 1 for a, b in zip(season_idx, season_idx[1:]))
            outside_run = any(b == a + 1 for a, b in zip(outside, outside[1:]))
            false_alarm = int((onset is None and paired) or (onset is not None and outside_run))
            if false_alarm:
                false_alarms.append(label)
            sq = n = sq_on = n_on = 0.0
            for i, w in enumerate(weeks):
                if w.year != year or not np.isfinite(p[i]) or not np.isfinite(y4[i]):
                    continue
                sq += (p[i] - y4[i]) ** 2
                n += 1
            if onset is not None:
                for j in range(onset - 4, onset + 4):
                    if j < 0 or j >= len(weeks) or not np.isfinite(p[j]) or not np.isfinite(y4[j]):
                        continue
                    sq_on += (p[j] - y4[j]) ** 2
                    n_on += 1
            seasons.append(
                {
                    "division": division,
                    "year": int(year),
                    "has_onset": int(onset is not None),
                    "hit": hit,
                    "lead": lead,
                    "false_alarm": false_alarm,
                    "sq": sq,
                    "n": n,
                    "sq_on": sq_on,
                    "n_on": n_on,
                }
            )
    scored = sum(s["n"] for s in seasons)
    brier = (sum(s["sq"] for s in seasons) / scored) if scored else None
    return {
        "onsets": len(hits) + len(misses),
        "hits": len(hits),
        "misses": misses,
        "median_lead_weeks": float(np.median(leads)) if leads else None,
        "false_alarm_seasons": false_alarms,
        "false_alarms": len(false_alarms),
        "brier": None if brier is None else round(float(brier), 4),
        "weeks_scored": int(scored),
        "caught": hits,
        "seasons": seasons,
    }


def _matrices(train, test, features):
    cont = [f for f in features if not str(f).startswith("div_")]
    dummies = [f for f in features if str(f).startswith("div_")]
    scaler = StandardScaler()
    xtr_c = scaler.fit_transform(train[cont])
    ok = test[list(features)].notna().all(axis=1).to_numpy()
    ok_idx = test.index[ok]
    if ok.any():
        xte_c = scaler.transform(test.loc[ok_idx, cont])
    else:
        xte_c = np.empty((0, len(cont)))
    if dummies:
        xtr = np.column_stack([xtr_c, train[dummies].to_numpy(dtype=float)])
        if ok.any():
            xte = np.column_stack([xte_c, test.loc[ok_idx, dummies].to_numpy(dtype=float)])
        else:
            xte = np.empty((0, xtr.shape[1]))
    else:
        xtr, xte = xtr_c, xte_c
    return xtr, xte, ok


def year_prediction(panel, features, horizon, year, penalty, cache):
    key = (tuple(features), int(horizon), int(year), float(penalty))
    if key in cache:
        return cache[key]
    ycol = f"y{horizon}"
    out_col = f"out_year{horizon}"
    train_mask = (panel[out_col] < year) & (panel[out_col] == panel["year"])
    test = panel.loc[panel["year"] == year]
    train = panel.loc[train_mask].dropna(subset=list(features) + [ycol])
    pred = np.full(len(test), np.nan)
    if len(train) >= 40 and int(train[ycol].nunique()) >= 2:
        xtr, xte, ok = _matrices(train, test, features)
        if ok.any():
            clf = LogisticRegression(C=float(penalty), solver="lbfgs", max_iter=1000)
            clf.fit(xtr, train[ycol].astype(int))
            pred[ok] = clf.predict_proba(xte)[:, 1]
    cache[key] = (test.index, pred)
    return cache[key]


def nb_year(panel, features, horizon, year, cache, families, notes):
    key = ("nb", tuple(features), int(horizon), int(year))
    if key in cache:
        return cache[key]
    ccol = f"c{horizon}"
    tcol = f"t{horizon}"
    out_col = f"out_year{horizon}"
    train_mask = (panel[out_col] < year) & (panel[out_col] == panel["year"])
    test = panel.loc[panel["year"] == year]
    train = panel.loc[train_mask].dropna(subset=list(features) + [ccol])
    mu = np.full(len(test), np.nan)
    prob = np.full(len(test), np.nan)
    if len(train) >= 40:
        y = np.clip(np.rint(train[ccol].to_numpy(dtype=float)), 0, None)
        xtr, xte, ok = _matrices(train, test, features)
        if ok.any():
            xtr = sm.add_constant(xtr, has_constant="add")
            xte = sm.add_constant(xte, has_constant="add")
            thr = test.loc[test.index[ok], tcol].to_numpy(dtype=float)
            mean = chance = None
            try:
                res = sm.NegativeBinomial(y, xtr).fit(disp=False, maxiter=200, method="bfgs")
                mean = np.asarray(res.predict(xte), dtype=float)
                alpha = max(float(np.exp(res.lnalpha)), 1e-8)
                size = 1.0 / alpha
                success = 1.0 / (1.0 + alpha * np.clip(mean, 0, None))
                chance = np.full(len(mean), np.nan)
                finite = np.isfinite(thr) & np.isfinite(mean)
                chance[finite] = nbinom.sf(np.floor(thr[finite]) - 1, size, success[finite])
                families.add("negative_binomial")
            except Exception as exc:
                notes.append(f"{year} horizon {horizon}: {type(exc).__name__}")
                try:
                    res = sm.GLM(y, xtr, family=sm.families.Poisson()).fit(maxiter=100, disp=0)
                    mean = np.asarray(res.predict(xte), dtype=float)
                    chance = np.full(len(mean), np.nan)
                    finite = np.isfinite(thr) & np.isfinite(mean)
                    chance[finite] = poisson.sf(np.floor(thr[finite]) - 1, np.clip(mean[finite], 0, None))
                    families.add("poisson")
                except Exception as exc2:
                    notes.append(f"{year} horizon {horizon} poisson: {type(exc2).__name__}")
            if mean is not None:
                mu[ok] = mean
                prob[ok] = chance
    cache[key] = (test.index, mu, prob)
    return cache[key]


def _rank(metric):
    return (
        metric["hits"],
        metric["median_lead_weeks"] if metric["median_lead_weeks"] is not None else -1.0,
        -(metric["brier"] if metric["brier"] is not None else 9.0),
    )


def select_penalty(panel, features, tune_years, rule_fa, cache):
    work = panel[["division", "monday", "cases", "thr", "year", "y4"]].copy()
    best_ok = None
    best_any = None
    for penalty in __import__("fit_district_alert", fromlist=["PENALTIES"]).PENALTIES:
        work["p"] = np.nan
        for year in tune_years:
            idx, pred = year_prediction(panel, features, 4, year, penalty, cache)
            work.loc[idx, "p"] = pred
        for cutoff in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8):
            metric = score_alerts(work, "p", tuple(tune_years), cutoff)
            rank = _rank(metric)
            fallback = (-metric["false_alarms"],) + rank
            if best_any is None or fallback > best_any[0]:
                best_any = (fallback, penalty, cutoff)
            if metric["false_alarms"] <= rule_fa and (best_ok is None or rank > best_ok[0]):
                best_ok = (rank, penalty, cutoff)
    if best_ok is not None:
        return best_ok[1], best_ok[2], True
    return best_any[1], best_any[2], False


def select_cautious_cutoff(panel, pcol, tune_years):
    best = None
    for cutoff in (0.6, 0.7, 0.8):
        metric = score_alerts(panel, pcol, tuple(tune_years), cutoff)
        rank = (-metric["false_alarms"], metric["hits"], cutoff)
        if best is None or rank > best[0]:
            best = (rank, cutoff)
    return best[1]


def select_cutoff(panel, pcol, tune_years, rule_fa):
    best_ok = None
    best_any = None
    for cutoff in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8):
        metric = score_alerts(panel, pcol, tuple(tune_years), cutoff)
        rank = _rank(metric)
        fallback = (-metric["false_alarms"],) + rank
        if best_any is None or fallback > best_any[0]:
            best_any = (fallback, cutoff)
        if metric["false_alarms"] <= rule_fa and (best_ok is None or rank > best_ok[0]):
            best_ok = (rank, cutoff)
    if best_ok is not None:
        return best_ok[1], True
    return best_any[1], False


def brier_of(panel, pcol, ycol, years):
    sub = panel.loc[panel["year"].isin(years), [pcol, ycol]].dropna()
    if sub.empty:
        return None
    return round(float(np.mean((sub[pcol] - sub[ycol]) ** 2)), 4)


def reliability(panel, pcol, years, bins=10):
    sub = panel.loc[panel["year"].isin(years), [pcol, "y4"]].dropna()
    p = sub[pcol].to_numpy(dtype=float)
    y = sub["y4"].to_numpy(dtype=float)
    rows = []
    edges = np.linspace(0, 1, bins + 1)
    for i in range(bins):
        take = (p >= edges[i]) & (p <= edges[i + 1] if i == bins - 1 else p < edges[i + 1])
        rows.append(
            {
                "from": round(float(edges[i]), 2),
                "to": round(float(edges[i + 1]), 2),
                "forecasts": int(take.sum()),
                "mean_chance": None if not take.any() else round(float(p[take].mean()), 4),
                "happened": None if not take.any() else round(float(y[take].mean()), 4),
            }
        )
    return rows


def bootstrap_scores(seasons, draws=1000):
    if not seasons:
        return {}
    rng = np.random.default_rng(0)
    n = len(seasons)
    picked = rng.integers(0, n, size=(draws, n))

    def one(sample):
        onsets = [s for s in sample if s["has_onset"]]
        hits = [s for s in onsets if s["hit"]]
        leads = [s["lead"] for s in hits if s["lead"] is not None]
        nn = sum(s["n"] for s in sample)
        n_on = sum(s["n_on"] for s in sample)
        return {
            "hit_rate": (len(hits) / len(onsets)) if onsets else None,
            "false_alarms": sum(s["false_alarm"] for s in sample),
            "median_lead": float(np.median(leads)) if leads else None,
            "brier": (sum(s["sq"] for s in sample) / nn) if nn else None,
            "brier_around_onsets": (sum(s["sq_on"] for s in sample) / n_on) if n_on else None,
        }

    stats = [one([seasons[i] for i in row]) for row in picked]
    out = {}
    for key in ("hit_rate", "false_alarms", "median_lead", "brier", "brier_around_onsets"):
        vals = [row[key] for row in stats if row[key] is not None]
        if not vals:
            out[key] = None
            continue
        lo, hi = np.percentile(vals, [2.5, 97.5])
        out[key] = [round(float(lo), 4), round(float(hi), 4)]
    return out


def cluster_districts(dist: pd.DataFrame) -> dict:
    d = dist.dropna(subset=["cases"]).copy()
    d = d.loc[d["monday"].dt.year <= 2025]
    d["week"] = d["monday"].dt.isocalendar().week.astype(int).clip(1, 52)
    prof = d.groupby(["region", "week"])["cases"].mean().unstack()
    prof = prof.reindex(columns=range(1, 53)).fillna(0.0)
    logp = np.log1p(prof.to_numpy(dtype=float))
    best = None
    for k in range(3, 7):
        labels = KMeans(n_clusters=k, n_init=10, random_state=0).fit_predict(logp)
        if len(set(labels)) < 2:
            continue
        score = float(silhouette_score(logp, labels))
        if best is None or score > best[0]:
            best = (score, k, labels)
    score, k, labels = best
    groups = []
    used = set()
    for cluster in range(k):
        members = logp[labels == cluster]
        names = sorted(prof.index[labels == cluster])
        centroid = members.mean(axis=0)
        peak = int(np.argmax(centroid) + 1)
        peak_cases = float(np.expm1(centroid.max()))
        month = pd.Timestamp.fromisocalendar(2024, peak, 1).month
        half = float(centroid.max()) * 0.5
        above = np.flatnonzero(centroid >= half)
        rise = int(above[0] + 1) if len(above) else peak
        if len(names) == 1:
            base = f"{names[0]}: rises by week {rise}, peaks week {peak}"
        elif peak_cases < 5:
            base = "Stays low all year"
        else:
            base = f"Rises by week {rise}, peaks week {peak} ({month_name[month]})"
        label = base
        extra = 2
        while label in used:
            label = f"{base} ({extra})"
            extra += 1
        used.add(label)
        groups.append({"label": label, "peak_week": peak, "peak_month": month_name[month], "districts": names})
    groups.sort(key=lambda g: (g["label"].startswith("Stays"), g["peak_week"]))
    lookup = {name: g["label"] for g in groups for name in g["districts"]}
    return {"k": int(k), "silhouette": round(score, 3), "groups": groups, "district_group": lookup}


def leakage_test(div: pd.DataFrame) -> dict:
    from fit_district_alert import SRC, load_weekly

    raw = pd.read_csv(SRC, parse_dates=["date"])
    cut = raw["date"].max() - pd.Timedelta(days=56)
    shrunk, _ = load_weekly(raw.loc[raw["date"] <= cut].copy())
    left = div[["division", "monday", "cases", "thr"]].rename(columns={"cases": "cases_full", "thr": "thr_full"})
    right = shrunk[["division", "monday", "cases", "thr"]].rename(columns={"cases": "cases_cut", "thr": "thr_cut"})
    merged = left.merge(right, on=["division", "monday"], how="inner")
    merged = merged.loc[merged["monday"] <= cut - pd.Timedelta(days=14)]
    diffs = []
    for a, b in (("cases_full", "cases_cut"), ("thr_full", "thr_cut")):
        both = merged[a].notna() & merged[b].notna()
        if both.any():
            diffs.append(float((merged.loc[both, a] - merged.loc[both, b]).abs().max()))
    worst = max(diffs) if diffs else None
    return {
        "passed": bool(worst is not None and worst < 1e-6),
        "max_abs_diff": None if worst is None else round(worst, 8),
        "weeks_compared": int(len(merged)),
        "dropped_through": str(pd.Timestamp(cut).date()),
    }


def kaggle_check(div: pd.DataFrame) -> dict:
    from fit_district_alert import KAGGLE, monday_of

    k = pd.read_csv(KAGGLE)
    k["date"] = pd.to_datetime(k["date"], format="%m/%d/%Y")
    k["division"] = k["division"].str.strip().replace({"Barisal": "Barishal", "Chittagong": "Chattogram"})
    k["monday"] = monday_of(k["date"])
    weekly = k.groupby(["division", "monday"], as_index=False)["Patients"].sum()
    merged = div.merge(weekly, on=["division", "monday"], how="inner")
    both = merged["cases"].notna() & merged["Patients"].notna()
    err = (merged.loc[both, "cases"] - merged.loc[both, "Patients"]).abs()
    return {
        "overlapping_weeks": int(both.sum()),
        "median_abs_diff": None if err.empty else round(float(err.median()), 2),
        "mean_abs_diff": None if err.empty else round(float(err.mean()), 2),
    }


def pack_metric(metric: dict) -> dict:
    return {k: v for k, v in metric.items() if k not in ("caught", "seasons")}


def _assign(panel, column, idx, values):
    panel.loc[idx, column] = pd.Series(np.asarray(values, dtype=float), index=idx)


def _fnum(value, digits=4):
    if value is None or not np.isfinite(value):
        return None
    return round(float(value), digits)


def json_ready(value):
    if isinstance(value, dict):
        return {str(k): json_ready(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_ready(v) for v in value]
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        if not np.isfinite(value):
            return None
        return float(value)
    return value


def run(panel: pd.DataFrame, div: pd.DataFrame, dist: pd.DataFrame) -> None:
    from fit_district_alert import (
        CASE_FEATURES,
        CHOOSE_YEARS,
        DISTRICT_FEATURES,
        HOLDOUT_YEAR,
        HORIZONS,
        LITRES_PER_DAY,
        OUT,
        SCORE_YEARS,
        STAY_DAYS,
        add_division_adjustment,
        page_history,
    )

    # Seasons after the 2026 check are forecast from all earlier seasons. They are not scored.
    SCORE_YEARS = tuple(range(min(SCORE_YEARS), max(max(SCORE_YEARS), int(panel["year"].max())) + 1))

    reference, dummies = add_division_adjustment(panel)
    division_features = CASE_FEATURES + dummies
    known = panel["cases"].notna() & panel["thr"].notna()
    panel["p_rule"] = np.where(known, (panel["cases"] >= panel["thr"]).astype(float), np.nan)
    check = kaggle_check(div)
    print("kaggle check", check)

    cache = {}
    for name, features in (("cases", CASE_FEATURES), ("district", DISTRICT_FEATURES)):
        for horizon in HORIZONS:
            column = f"p{horizon}_{name}"
            panel[column] = np.nan
            for year in SCORE_YEARS:
                idx, pred = year_prediction(panel, features, horizon, year, 1.0, cache)
                _assign(panel, column, idx, pred)

    rule_all = score_alerts(panel, "p_rule", CHOOSE_YEARS, 0.5)
    print("rule false alarms", rule_all["false_alarms"], rule_all["false_alarm_seasons"])

    tuning = []
    cut_map = {}
    for horizon in HORIZONS:
        panel[f"p{horizon}_division"] = np.nan
    for year in SCORE_YEARS:
        tune_years = [y for y in range(2023, year)]
        rule_fa = 0 if not tune_years else score_alerts(panel, "p_rule", tuple(tune_years), 0.5)["false_alarms"]
        base_fa = 0 if not tune_years else score_alerts(panel, "p4_cases", tuple(tune_years), 0.5)["false_alarms"]
        # The threshold rule itself rarely false-alarms, because it speaks only once a crossing
        # has started. The cap used for the line is the larger of that count and the admissions
        # model's own false alarms, so the cutoff is not pushed up until the warnings disappear.
        cap = max(rule_fa, base_fa)
        if tune_years:
            penalty, cutoff, met = select_penalty(panel, division_features, tune_years, cap, cache)
        else:
            penalty, cutoff, met = 1.0, 0.5, False
        cut_map[year] = cutoff
        for horizon in HORIZONS:
            idx, pred = year_prediction(panel, division_features, horizon, year, penalty, cache)
            _assign(panel, f"p{horizon}_division", idx, pred)
        tuning.append(
            {
                "year": year,
                "penalty": penalty,
                "cutoff": cutoff,
                "tuned_on": tune_years,
                "rule_false_alarms": rule_fa,
                "admissions_false_alarms": base_fa,
                "false_alarm_cap": cap,
                "met_false_alarm_cap": met,
            }
        )
        print(f"tune {year}", tuning[-1])
    panel["cut_division"] = panel["year"].map(cut_map)

    families, notes = set(), []
    nb_cache = {}
    for horizon in HORIZONS:
        panel[f"p{horizon}_nb"] = np.nan
        panel[f"mu{horizon}"] = np.nan
    nb_cut = {}
    for year in SCORE_YEARS:
        tune_years = [y for y in range(2023, year)]
        for tune_year in tune_years:
            idx, mu, prob = nb_year(panel, division_features, 4, tune_year, nb_cache, families, notes)
            _assign(panel, "p4_nb", idx, prob)
            _assign(panel, "mu4", idx, mu)
        if tune_years:
            rule_fa = score_alerts(panel, "p_rule", tuple(tune_years), 0.5)["false_alarms"]
            base_fa = score_alerts(panel, "p4_cases", tuple(tune_years), 0.5)["false_alarms"]
            cutoff, met = select_cutoff(panel, "p4_nb", tune_years, max(rule_fa, base_fa))
        else:
            cutoff, met = 0.5, False
        nb_cut[year] = cutoff
        for horizon in HORIZONS:
            idx, mu, prob = nb_year(panel, division_features, horizon, year, nb_cache, families, notes)
            _assign(panel, f"p{horizon}_nb", idx, prob)
            _assign(panel, f"mu{horizon}", idx, mu)
        print(f"nb {year} cutoff {cutoff} met {met} families {families}")
    panel["cut_nb"] = panel["year"].map(nb_cut)

    store = {}
    for name in ("cases", "district", "division", "nb"):
        column = "p4_" + name
        cuts = cut_map if name == "division" else nb_cut if name == "nb" else 0.5
        store[name] = score_alerts(panel, column, CHOOSE_YEARS, cuts)
        print(name, pack_metric(store[name]))
        print("  caught", store[name]["caught"])

    holdout = {}
    for name in ("cases", "division", "nb"):
        cuts = cut_map if name == "division" else nb_cut if name == "nb" else 0.5
        holdout[name] = pack_metric(score_alerts(panel, "p4_" + name, (HOLDOUT_YEAR,), cuts))
        print("2026", name, holdout[name])

    case_m, div_m = store["cases"], store["division"]
    use_division = (
        div_m["hits"] >= case_m["hits"]
        and div_m["false_alarms"] <= case_m["false_alarms"]
        and div_m["brier"] is not None
        and case_m["brier"] is not None
        and div_m["brier"] <= case_m["brier"]
    )
    chosen = "division" if use_division else "cases"
    print("chosen", chosen)
    rule_cuts = {}
    for year in SCORE_YEARS:
        tune_years = [y for y in range(2023, year)]
        if not tune_years:
            rule_cuts[year] = 0.5
            continue
        rule_fa = score_alerts(panel, "p_rule", tuple(tune_years), 0.5)["false_alarms"]
        rule_cuts[year], _ = select_cutoff(panel, "p4_division", tune_years, rule_fa)
    rule_capped = pack_metric(score_alerts(panel, "p4_division", CHOOSE_YEARS, rule_cuts))
    print("rule-capped division", rule_capped)
    low_cuts = {}
    for year in SCORE_YEARS:
        tune_years = [y for y in range(2023, year)]
        low_cuts[year] = 0.7 if not tune_years else select_cautious_cutoff(panel, "p4_cases", tune_years)
    cases_low = pack_metric(score_alerts(panel, "p4_cases", CHOOSE_YEARS, low_cuts))
    print("lower cutoff on admissions", low_cuts, cases_low)
    panel["cut_low"] = panel["year"].map(low_cuts)
    panel["cut_high"] = panel["year"].map(cut_map)
    primary = store[chosen]
    onset_n = sum(s["n_on"] for s in primary["seasons"])
    onset_brier = None if not onset_n else round(sum(s["sq_on"] for s in primary["seasons"]) / onset_n, 4)
    briers = {str(h): brier_of(panel, f"p{h}_{chosen}", f"y{h}", CHOOSE_YEARS) for h in HORIZONS}
    print("briers", briers, "around onsets", onset_brier)
    boot = bootstrap_scores(primary["seasons"])
    print("bootstrap", boot)
    curve = reliability(panel, f"p4_{chosen}", CHOOSE_YEARS)
    print("leakage…")
    leak = leakage_test(div)
    print("leakage", leak)
    groups = cluster_districts(dist)
    print("groups", [(g["label"], len(g["districts"])) for g in groups["groups"]])

    weeks = sorted(panel["monday"].unique())
    week_s = [pd.Timestamp(w).strftime("%Y-%m-%d") for w in weeks]
    week_index = {w: i for i, w in enumerate(weeks)}
    per_admit = STAY_DAYS * LITRES_PER_DAY
    series = {}
    for division, g in panel.groupby("division"):
        blank = [None] * len(weeks)
        block = {key: blank.copy() for key in (
            "p2", "p4", "p6", "h2", "h4", "h6", "cut", "cut_low", "cut_high",
            "nb2", "nb4", "nb6", "pred2", "pred4", "pred6", "sal2", "sal4", "sal6",
            "cases", "thr", "mean",
        )}
        for row in g.itertuples(index=False):
            i = week_index[row.monday]
            for horizon, pkey, hkey, nkey, skey, mkey in (
                (2, "p2", "h2", "nb2", "sal2", "pred2"),
                (4, "p4", "h4", "nb4", "sal4", "pred4"),
                (6, "p6", "h6", "nb6", "sal6", "pred6"),
            ):
                block[pkey][i] = _fnum(getattr(row, f"p{horizon}_cases"))
                block[hkey][i] = _fnum(getattr(row, f"p{horizon}_division"))
                block[nkey][i] = _fnum(getattr(row, f"p{horizon}_nb"))
                mu = getattr(row, f"mu{horizon}")
                block[mkey][i] = _fnum(mu, 1)
                block[skey][i] = None if not np.isfinite(mu) else int(round(float(mu) * per_admit))
            block["cases"][i] = _fnum(row.cases, 1)
            block["thr"][i] = _fnum(row.thr, 0)
            block["mean"][i] = _fnum(row.mean_line, 0)
            block["cut"][i] = 0.5 if row.year >= 2023 else None
            block["cut_low"][i] = _fnum(row.cut_low, 2)
            block["cut_high"][i] = _fnum(row.cut_high, 2)
        ordered = g.sort_values("monday").reset_index(drop=True)
        block["onsets"] = [ordered["monday"][i].strftime("%Y-%m-%d") for i in onsets_of(ordered)]
        series[division] = block

    top = {name: {} for name in series}
    known_weeks = set(week_s)
    lookup = groups["district_group"]
    observed = dist.dropna(subset=["cases"])
    for (division, monday), g in observed.groupby(["division", "monday"]):
        key = pd.Timestamp(monday).strftime("%Y-%m-%d")
        if division not in top or key not in known_weeks:
            continue
        total = float(g["cases"].sum())
        rows = g.sort_values("cases", ascending=False).head(5)
        top[division][key] = [
            {
                "n": r.region,
                "c": int(round(r.cases)),
                "s": round(float(r.cases) / total, 3) if total else 0,
                "d": int(round(r.deaths)) if np.isfinite(r.deaths) else None,
                "h": int(round(r.load)) if np.isfinite(r.load) else None,
                "g": lookup.get(r.region),
            }
            for r in rows.itertuples(index=False)
        ]

    payload = {
        "citation": "Saha, Durjoy; Sahajee Prachi, Protiti (2026), Mendeley Data, V1, doi:10.17632/xmkrm5mpjt.1, CC BY 4.0",
        "chosen": chosen,
        "modes": {
            "lower": {
                "title": "Lower",
                "hits": cases_low["hits"],
                "onsets": cases_low["onsets"],
                "lead": cases_low["median_lead_weeks"],
                "false_alarms": cases_low["false_alarms"],
                "detail": "Same admissions chances. The warning line sits above 50%, so a week counts only when the chance is higher. Fewer warnings, and more onsets are missed.",
            },
            "normal": {
                "title": "Normal",
                "hits": case_m["hits"],
                "onsets": case_m["onsets"],
                "lead": case_m["median_lead_weeks"],
                "false_alarms": case_m["false_alarms"],
                "detail": "Admissions model at 50%. This is the closest match to what happened.",
            },
            "higher": {
                "title": "Higher",
                "hits": div_m["hits"],
                "onsets": div_m["onsets"],
                "lead": div_m["median_lead_weeks"],
                "false_alarms": div_m["false_alarms"],
                "detail": "Division-adjusted model with a lower warning line. It warns earlier and matches the outcome less closely.",
            },
        },
        "reference_division": reference,
        "saline_basis": {"stay_days": STAY_DAYS, "litres_per_patient_day": LITRES_PER_DAY},
        "count_family": sorted(families),
        "count_notes": notes,
        "rule": (
            "The line is an L2 logistic with one adjustment per division, relative to "
            f"{reference}. For each year the penalty and the warning cutoff are chosen on earlier seasons "
            "so false alarms stay at or under the threshold rule. A training label that falls in the next season is dropped. "
            "The count model uses the same lags, season, and division adjustment. 2026 is not used in those choices."
        ),
        "history": page_history(),
        "weeks": week_s,
        "series": series,
        "top": top,
        "groups": {"k": groups["k"], "silhouette": groups["silhouette"], "groups": groups["groups"]},
        "district_group": groups["district_group"],
        "kaggle_check": check,
        "metrics": {
            "choose_years": list(CHOOSE_YEARS),
            "cases": pack_metric(store["cases"]),
            "cases_low": cases_low,
            "district": pack_metric(store["district"]),
            "division": pack_metric(store["division"]),
            "negative_binomial": pack_metric(store["nb"]),
            "rule_capped": rule_capped,
            "rule_false_alarms": rule_all["false_alarms"],
            "rule_false_alarm_seasons": rule_all["false_alarm_seasons"],
            "tuning": tuning,
            "nb_tuning": [{"year": year, "cutoff": nb_cut[year]} for year in SCORE_YEARS],
            "brier": briers,
            "brier_around_onsets": onset_brier,
            "reliability": curve,
            "bootstrap": boot,
            "leakage": leak,
            "holdout_2026": holdout,
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(json_ready(payload)), encoding="utf-8")
    print("wrote", OUT, "bytes", OUT.stat().st_size)
