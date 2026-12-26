"""Étape 9 : où la stratégie cesse de gagner, et à quel rythme refaire la copie."""

from functools import lru_cache
from typing import NamedTuple

import numpy as np
import pandas as pd

from charts import cents, number, percent, short
from entry import TRADE, decide
from paths import calm_variance
from replication import prepare, replicate, trading_days
from simulation import mean_and_margin
from strategy_charts import plot_rhythm, plot_thresholds

RHYTHM = "Rebalancements (par jour)"
RHYTHMS = [0.25, 0.5, 1, 2, 3, 5, 10, 21]  # le nombre de jours de bourse entre deux rebalancements


class Factor(NamedTuple):
    """Un réglage à faire varier, seul, autour de ceux de la stratégie."""

    now: float  # sa valeur dans la stratégie, telle qu'on l'affiche
    tries: dict  # pour chaque valeur essayée, ce qu'elle change dans les réglages


def around(now, setting, tries):
    """Prépare les essais d'un réglage. La valeur de la stratégie en fait toujours partie, et ne change rien."""
    changes = {value: {setting: amount} for value, amount in tries.items() if abs(value - now) > 1e-9}
    return Factor(now, dict(sorted(({now: {}} | changes).items())))


def factors(trade):
    """Tout ce qu'on fait varier, un réglage à la fois. Le gain suit presque une droite : peu d'essais suffisent."""
    expected, days = trade["volatility"], trading_days(trade["years"])
    realized = trade["realized_volatility"] or expected
    all_jumps = (realized / trade["jump_size"]) ** 2  # autant de sauts par an feraient à eux seuls toute la volatilité
    rhythms = [rhythm for rhythm in RHYTHMS if rhythm < days] + [days]  # le dernier : on ne refait jamais la copie

    def percents(values):
        return {value: value / 100 for value in values}

    def possible(volatility, jumps):
        return calm_variance(volatility, jumps, trade["jump_size"]) >= 0

    return {
        "Écart de volatilité au départ (points)": around(
            100 * (expected - trade["quote_volatility"]),
            "quote_volatility",
            {gap: expected - gap / 100 for gap in (0, 1, 2, 3, 4) if gap / 100 < expected},
        ),
        "Volatilité réalisée (% par an)": around(
            100 * realized,
            "realized_volatility",
            {
                100 * expected * share: expected * share
                for share in (0.8, 0.9, 1, 1.1, 1.2)
                if possible(expected * share, trade["jumps"])
            },
        ),
        RHYTHM: around(1 / min(trade["rhythm"], days), "rhythm", {1 / rhythm: rhythm for rhythm in rhythms}),
        "Coût des actions (% du montant)": around(100 * trade["stock_cost"], "stock_cost", percents([0, 0.1, 0.15])),
        "Fourchette de l'option (% de sa cote)": around(
            100 * trade["option_spread"], "option_spread", percents([0, 5, 10])
        ),
        "Emprunt des actions (% par an)": around(100 * trade["borrow"], "borrow", percents([0, 1, 2])),
        f"Sauts de {percent(trade['jump_size'])} (par an)": around(
            trade["jumps"],
            "jumps",
            {
                all_jumps * share: all_jumps * share
                for share in (0, 1 / 8, 1 / 4, 3 / 8, 1 / 2, 3 / 4)
                if possible(realized, all_jumps * share)
            },
        ),
    }


@lru_cache(maxsize=None)  # chaque étude passe par les réglages de la stratégie : on ne les essaie qu'une fois
def outcome(**trade):
    """Ce que donnent ces réglages, en euros pour une option : la moyenne de tous les cours inventés."""
    prices, settings = prepare(**trade)
    table = replicate(prices, **settings)
    gains = table["Total"]
    mean, margin = mean_and_margin(gains)
    spread = gains.std()
    return {
        "Gain": mean,
        "Marge": margin,
        "Incertitude": spread,  # l'ampleur habituelle des écarts d'un cours à l'autre
        "Gain / incertitude": np.nan if np.isclose(spread, 0) else mean / spread,
        "Gagnants": (gains > 0).mean(),
        "Coûts": -table["Coûts"].mean(),
        "Annoncé": decide(**trade).net,  # ce que le signal prévoit le jour de l'entrée
    }


def sweep(factor, **trade):
    """Le résultat de la stratégie pour chaque valeur essayée d'un réglage."""
    return pd.DataFrame.from_dict({value: outcome(**trade | change) for value, change in factor.tries.items()}, "index")


def breakeven(values, gains):
    """La valeur où le gain passe par zéro, en ligne droite d'un essai à l'autre. None s'il n'y passe pas."""
    points = sorted(zip(values, gains))
    for (value, gain), (next_value, next_gain) in zip(points, points[1:]):
        if gain * next_gain <= 0 and gain != next_gain:
            return value + (next_value - value) * gain / (gain - next_gain)
    return None


def threshold(name, table):
    """Le seuil d'un réglage d'après la simulation, et sa marge d'erreur, qui vient de celle du gain."""
    # Quatre fois plus de rebalancements ne coûtent que deux fois plus : la ligne est droite selon la racine carrée
    values = np.sqrt(table.index) if name == RHYTHM else table.index
    limits = [breakeven(values, table["Gain"] + move * table["Marge"]) for move in (0, -1, 1)]
    if name == RHYTHM:
        limits = [limit if limit is None else limit**2 for limit in limits]
    limit, one_side, other_side = limits
    return limit, None if None in limits else abs(one_side - other_side) / 2


def where_it_wins(table):
    """De quel côté du seuil la stratégie gagne-t-elle ?"""
    gains = table["Gain"].sort_index()
    if (gains > 0).all():
        return "dans tous les essais"
    if (gains <= 0).all():
        return "dans aucun essai"
    return "au-dessus" if gains.iloc[-1] > gains.iloc[0] else "en dessous"


def best_rhythm(table):
    """Le rythme où le gain moyen est le plus grand par rapport à son incertitude. None si aucun ne gagne."""
    ratios = table["Gain / incertitude"][table["Gain"] > 0].dropna()
    return None if ratios.empty else ratios.idxmax()


def say_rhythm(per_day, days):
    """Écrit un rythme avec des mots, à partir du nombre de fois par jour."""
    gap = 1 / per_day
    if gap >= days:
        return "jamais"
    if per_day > 1:
        return f"{short(per_day)} fois par jour"
    return "tous les jours" if gap == 1 else f"tous les {short(gap)} jours"


def main(trade=TRADE):
    days = trading_days(trade["years"])
    studies = {name: (factor, sweep(factor, **trade)) for name, factor in factors(trade).items()}

    _, table = studies[RHYTHM]
    table = table.iloc[::-1]  # du plus souvent au plus rarement
    best = best_rhythm(table)
    print("Selon le rythme, pour une option, en centimes :\n")
    print(f"{'On refait la copie':<20}{'Coûts':>7}{'Incertitude':>13}{'Gain net':>10}{'Gain / incertitude':>20}")
    for per_day, row in table.iterrows():
        cells = f"{number(100 * row['Coûts'], 1):>7}{number(100 * row['Incertitude'], 1):>13}{cents(row['Gain']):>10}"
        print(f"{say_rhythm(per_day, days):<20}{cells}{number(row['Gain / incertitude'], 2):>20}")
    print(f"\nMeilleur rythme : {say_rhythm(best, days) if best else 'aucun ne gagne'}")
    names = [say_rhythm(per_day, days) for per_day in table.index]
    title = "Refaire la copie plus souvent : plus sûr, mais plus cher"
    plot_rhythm(names, table, None if best is None else say_rhythm(best, days), title, "etape_9_rythme.png")

    print(f"\n{'Un réglage à la fois':<40}{'Exemple':>9}{'Seuil':>9}{'Marge':>10}{'Annoncé par le signal':>24}")
    panels, limits = {}, {}
    for name, (factor, table) in studies.items():
        limit, margin = threshold(name, table)
        announced, _ = threshold(name, table.assign(Gain=table["Annoncé"]))
        limits[name] = {"Exemple": factor.now, "Seuil": limit, "Marge": margin, "Gagne": where_it_wins(table)}
        about = "" if margin is None else f"± {short(margin, digits=1)}"
        print(f"{name:<40}{short(factor.now):>9}{short(limit):>9}{about:>10}{short(announced):>24}")
        if name != RHYTHM:
            panels[name] = (table["Gain"], factor.now, limit)
    title = "Où la stratégie cesse de gagner, un réglage à la fois"
    plot_thresholds(panels, title, "etape_9_seuils.png")
    return {"Rythmes": studies[RHYTHM][1], "Meilleur": best, "Seuils": limits}


if __name__ == "__main__":
    main()
