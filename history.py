"""Étape 10 : la même stratégie sur de vrais cours, avec des cotes d'options inventées.

La première moitié du siècle sert à choisir comment prévoir la volatilité. La seconde sert seulement à vérifier.
"""

from pathlib import Path
from typing import NamedTuple

import numpy as np
import pandas as pd

from black_scholes import black_scholes_price
from charts import about, cents, euros, number, percent
from entry import COSTS, TRADE, signal
from greeks import DAYS
from replication import replicate
from simulation import mean_and_margin
from strategy_charts import plot_history
from thresholds import threshold

# Les rendements du marché américain, téléchargés par le projet 1. On les lit sans y toucher, et on ne les publie pas
DATA = Path(__file__).parent.parent / "trend-following-backtest" / "data" / "market.csv"
HALVES = {"first": ("1926", "1975"), "second": ("1976", "2025")}
WINDOWS = [21, 63, 126, 252]  # les façons de prévoir la volatilité : celle des 1, 3, 6 ou 12 derniers mois
RHYTHMS = [1, 2, 3, 5, 10, 21]  # avec un seul prix par jour, on ne peut pas refaire la copie plus souvent
STRIKES = [0.90, 0.95, 1, 1.05, 1.10]  # les autres prix fixés, par rapport au prix de l'action


class Options(NamedTuple):
    """Des options achetées l'une après l'autre. Chaque ligne en est une, et chaque colonne un jour de sa vie."""

    dates: pd.DatetimeIndex  # le jour de l'achat
    prices: np.ndarray  # les cours, ramenés au même départ
    volatility: np.ndarray  # la volatilité prévue chaque jour, d'après les seuls jours passés
    rate: np.ndarray  # le taux sans risque le jour de l'achat, par an
    realized: np.ndarray  # la volatilité réalisée. Elle sert à comprendre après coup, jamais à décider


def whole_days(years):
    """La durée de l'option en jours de bourse entiers : ici, il n'y a qu'un prix par jour."""
    return round(years * DAYS)


def load_market(path=None, years=TRADE["years"]):
    """Relit les rendements de chaque jour : ceux du marché, et ceux de l'argent placé sans risque.

    years : la durée d'une option. Il faut assez de cours pour en acheter au moins une dans chaque moitié du siècle
    """
    path = path or DATA
    if not path.is_file():
        raise FileNotFoundError(f"Le fichier {path.name} manque. Lance d'abord le projet 1, qui le télécharge.")
    try:
        returns = pd.read_csv(path, index_col=0, parse_dates=True)
    except ValueError:  # ce n'est même pas un tableau
        returns = pd.DataFrame()
    numbers = returns.select_dtypes("number")
    dated = isinstance(returns.index, pd.DatetimeIndex) and returns.index.is_monotonic_increasing
    if not dated or list(numbers) != ["market", "cash"] or not np.isfinite(numbers).all(axis=None):
        shape = "date, market et cash, dans l'ordre et sans trou"
        raise ValueError(f"Le fichier {path.name} n'a pas la forme attendue : {shape}.")

    days = whole_days(years)
    if any(options(returns, max(WINDOWS), days, part).dates.empty for part in HALVES):
        needed = f"une option de {days} jours doit tenir avant {HALVES['second'][0]}, et une autre après"
        raise ValueError(f"Le fichier {path.name} est trop court : {needed}.")
    return returns


def known_volatility(moves, window):
    """La volatilité des `window` derniers jours, celui du jour compris, ramenée à un an."""
    return moves.rolling(window).std() * DAYS**0.5


def options(returns, window, days, part, stock=100):
    """Achète une option tous les `days` jours de bourse, dans une moitié du siècle. Aucune n'en chevauche une autre."""
    start, end = HALVES[part]
    known = known_volatility(returns["market"], window).to_numpy()
    growth = (1 + returns["market"]).cumprod().to_numpy()
    rate = np.log1p(returns["cash"].to_numpy()) * DAYS

    # Il faut d'abord assez de passé pour la plus longue fenêtre : toutes sont ainsi comparées sur les mêmes options
    first = max(returns.index.searchsorted(pd.Timestamp(start)), max(WINDOWS) - 1)
    last = returns.index.searchsorted(pd.Timestamp(f"{end}-12-31"), side="right") - 1
    places = np.arange(first, last - days + 1, days)
    life = places[:, None] + np.arange(days + 1)  # pour chaque option, le numéro de tous ses jours
    prices = stock * (growth[life] / growth[places][:, None])
    realized = np.std(prices[:, 1:] / prices[:, :-1], axis=1, ddof=1) * DAYS**0.5
    return Options(returns.index[places], prices, known[life], rate[places], realized)


def forecast_errors(returns, days):
    """L'erreur typique de chaque fenêtre quand elle prévoit la volatilité, sur la première moitié du siècle."""
    errors = {}
    for window in WINDOWS:
        part = options(returns, window, days, "first")
        errors[window] = np.sqrt(np.mean((part.volatility[:, 0] - part.realized) ** 2))
    return pd.Series(errors)


def choose_window(returns, days):
    """La fenêtre qui se trompe le moins, sur la première moitié du siècle."""
    return int(forecast_errors(returns, days).idxmin())


def backtest(returns, window, part, quoted_from=None, **trade):
    """Tient la stratégie sur chaque option d'une moitié du siècle. Donne une ligne par option, achetée ou non.

    quoted_from : la fenêtre qui sert à inventer la cote. None : la même que pour notre prévision
    """
    days = whole_days(trade["years"])
    every = max(1, round(trade["rhythm"]))
    past = options(returns, window, days, part, trade["stock"])
    expected = past.volatility[:, 0]
    known = {"strike": trade["strike"], "years": trade["years"], "rate": past.rate, "kind": trade["kind"]}
    costs = {name: trade[name] for name in COSTS}

    # La cote est inventée : autant de points de volatilité sous la prévision que dans l'exemple
    gap = trade["volatility"] - trade["quote_volatility"]
    base = expected if quoted_from is None else options(returns, quoted_from, days, part).volatility[:, 0]
    quote = black_scholes_price(trade["stock"], **known, volatility=np.maximum(base - gap, 0.01))  # 1 % au moins
    decision = signal(quote, trade["stock"], **known, volatility=expected, **costs, interval=every / DAYS)
    table = replicate(past.prices, **known, volatility=past.volatility, quote=quote, every=every, **costs)
    table = table.assign(
        Cote=quote,
        Prévue=expected,
        Réalisée=past.realized,
        Annoncé=decision.net * np.exp(past.rate * trade["years"]),
        Entrée=decision.enter,
    )
    return table.set_index(past.dates)


def summary(table):
    """Le résultat des options achetées, en euros pour une option."""
    bought = table[table["Entrée"]]
    gains = bought["Total"]
    mean, margin = mean_and_margin(gains) if len(gains) > 1 else (np.nan, np.nan)
    return {
        "Options": len(bought),
        "Gain": mean,
        "Marge": margin,
        "Incertitude": gains.std(),
        "Gagnants": (gains > 0).mean(),
        "Annoncé": bought["Annoncé"].mean(),
    }


def margin_in_groups(gains, size):
    """La marge d'erreur quand les gains qui se suivent se ressemblent : on compte chaque groupe comme un seul essai."""
    gains = np.asarray(gains)
    groups = len(gains) // size
    if groups < 2:
        return np.nan
    means = gains[-groups * size :].reshape(groups, size).mean(axis=1)
    return mean_and_margin(means)[1]


def always(table):
    """Le même tableau, comme si l'on achetait toutes les options, sans écouter le signal."""
    return table.assign(Entrée=True)


def gap_needed(returns, window, part, **trade):
    """L'écart de volatilité qu'il aurait fallu au départ pour ne rien perdre en moyenne, et sa marge d'erreur."""
    lowest = options(returns, window, whole_days(trade["years"]), part).volatility[:, 0].min()
    gaps = [gap for gap in range(9) if gap / 100 < lowest]
    rows = {}
    for gap in gaps:
        table = backtest(returns, window, part, **trade | {"quote_volatility": trade["volatility"] - gap / 100})
        rows[gap] = summary(always(table))
    return threshold("Écart", pd.DataFrame.from_dict(rows, "index"))


def other_forecasts(returns, window, part, **trade):
    """Et si notre prévision n'était pas celle de la cote ? La cote suit toujours `window`, et nous une autre fenêtre.

    Le signal peut alors dire oui à certaines options, et non à d'autres.
    """
    rows = {}
    for other in WINDOWS:
        if other != window:
            table = backtest(returns, other, part, quoted_from=window, **trade)
            refused = table.loc[~table["Entrée"], "Total"].mean()
            rows[other] = summary(table) | {"Sur": len(table), "Refusées": refused}
    return pd.DataFrame.from_dict(rows, "index")


def other_strikes(returns, window, part, **trade):
    """Et avec un autre prix fixé ? La cote inventée, elle, suppose la même volatilité pour tous.

    Sous le prix de l'action, on achète un droit de vendre, et un droit d'acheter sinon : le pari est le même, et il
    demande moins d'actions.
    """
    rows = []
    for share in STRIKES:
        option = {"strike": round(share * trade["stock"], 2), "kind": "put" if share < 1 else "call"}
        result = summary(backtest(returns, window, part, **trade | option))
        rows.append({"Droit": option["kind"], "Prix fixé": option["strike"]} | result)
    return pd.DataFrame(rows)


def main(trade=TRADE, returns=None):
    returns = load_market(years=trade["years"]) if returns is None else returns
    days = whole_days(trade["years"])
    errors = forecast_errors(returns, days)
    window = choose_window(returns, days)
    print(f"Fenêtre choisie : {window} jours. Elle se trompe de {number(100 * errors[window], 1)} points en général.")

    table = backtest(returns, window, "second", **trade)
    bought, result = table[table["Entrée"]], summary(table)
    found = {"Fenêtre": window, "Erreur": errors[window], "Options": table, "Résultat": result}
    first, last = table.index[0].year, table.index[-1].year
    print(f"\nDe {first} à {last} : {len(table)} options, dont {len(bought)} achetées.")
    if len(bought) < 2:
        print("Le signal n'a presque jamais dit oui : il n'y a rien à mesurer.")
        return found

    print(f"Gain net moyen : {cents(result['Gain'])} centimes, marge d'erreur {about(result['Marge'])}")
    group = margin_in_groups(bought["Total"], int(np.ceil(window / days)))
    if np.isfinite(group):
        print(f"En regroupant les options qui se suivent, car les pertes arrivent en série : {about(group)}")
    print(f"Gain annoncé par le signal : {cents(result['Annoncé'])} centimes")
    print(f"D'une option à l'autre, le gain varie d'environ {number(100 * result['Incertitude'])} centimes.")
    print(f"Options gagnantes : {percent(result['Gagnants'])}")
    gap, margin = gap_needed(returns, window, "second", **trade)
    if gap is None:
        print("Aucun des écarts de départ essayés ne ramène le gain moyen à zéro.")
    else:
        print(f"Écart de départ qui ramène le gain moyen à zéro : {number(gap, 1)} points de volatilité")

    print(f"\n{'Jours entre deux copies':<26}{'Incertitude':>12}{'Gain net':>10}{'Marge':>8}")
    rhythms = [rhythm for rhythm in RHYTHMS if rhythm < days] + [days]  # le dernier : on ne refait jamais la copie
    rows = {rhythm: summary(backtest(returns, window, "second", **trade | {"rhythm": rhythm})) for rhythm in rhythms}
    for rhythm, row in rows.items():
        spread, margin_of_row = number(100 * row["Incertitude"]), number(100 * row["Marge"], 1)
        print(f"{rhythm:<26}{spread:>12}{cents(row['Gain']):>10}{margin_of_row:>8}")

    print(f"\nRegardé après coup. La cote suit toujours les {window} derniers jours, et nous une autre fenêtre :\n")
    print(f"{'Notre prévision':<20}{'Choisies':>10}{'Gain net':>10}{'Marge':>8}{'Refusées':>10}")
    others = other_forecasts(returns, window, "second", **trade)
    for other, row in others.iterrows():
        cells = f"{cents(row['Gain']):>10}{number(100 * row['Marge'], 1):>8}{cents(row['Refusées']):>10}"
        print(f"{f'{other} derniers jours':<20}{number(row['Options']):>10}{cells}")
    print("\nRegardé après coup aussi. Avec un autre prix fixé, et la même volatilité dans la cote :\n")
    print(f"{'Option':<20}{'Achetées':>10}{'Gain net':>10}{'Marge':>8}")
    strikes = other_strikes(returns, window, "second", **trade)
    for _, row in strikes.iterrows():
        cells = f"{number(row['Options']):>10}{cents(row['Gain']):>10}{number(100 * row['Marge'], 1):>8}"
        print(f"{row['Droit'] + ' à ' + euros(row['Prix fixé'], 2):<20}{cells}")

    title = f"{len(bought)} options sur le marché américain, l'une après l'autre"
    plot_history(bought, days, title, "etape_10_vrais_cours.png")
    return found | {
        "Marge groupée": group,
        "Écart nécessaire": (gap, margin),
        "Rythmes": pd.DataFrame.from_dict(rows, "index"),
        "Autres prévisions": others,
        "Autres prix fixés": strikes,
    }


if __name__ == "__main__":
    main()
