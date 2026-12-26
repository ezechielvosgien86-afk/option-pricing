"""Étape 8 : tenir la position. On achète l'option, on vend sa copie, et on refait la copie de temps en temps."""

from functools import lru_cache
from typing import NamedTuple

import numpy as np
import pandas as pd

from black_scholes import black_scholes_price
from charts import about, cents, euros, number, percent
from entry import TRADE, decide, holding_costs
from greeks import DAYS, greeks
from option import check, payoff
from paths import price_paths
from simulation import SEED, mean_and_margin
from strategy_charts import plot_gain

DRAWS = 20_000  # le nombre de cours inventés
PER_DAY = 4  # le nombre de prix tirés par jour de bourse : on peut refaire la copie jusqu'à quatre fois par jour
CATCH_UP = 10  # pour montrer une sortie avant la fin : la cote rattrape la moitié de son retard en 10 jours

# Les morceaux du gain. Leur somme donne le gain total
PARTS = ["Écart initial", "Gamma", "Thêta", "Vega", "Financement", "Coûts", "Résidu"]


class State(NamedTuple):
    """La position juste après un rebalancement. Chaque tableau a une case par cours."""

    date: int  # le numéro de la colonne
    stock: np.ndarray  # le prix de l'action
    held: np.ndarray  # 1 tant qu'on a l'option, 0 ensuite
    option: np.ndarray  # ce que vaut l'option, avec la volatilité prévue
    shares: np.ndarray  # nos actions. Un nombre négatif : on les a empruntées, vendues, et il faudra les racheter
    cash: np.ndarray  # l'argent en caisse
    parts: dict  # le gain depuis le premier jour, morceau par morceau


def journal(
    prices,
    strike,
    years,
    rate,
    volatility,
    quote,
    kind="call",
    every=1,
    stock_cost=0,
    option_spread=0,
    borrow=0,
    market_volatility=None,
):
    """Tient la position du premier au dernier jour, et donne son état après chaque rebalancement.

    prices            : les cours de l'action, un par ligne et une date par colonne
    volatility        : la volatilité prévue, avec laquelle on fait la copie. Un seul nombre, ou un par date
    quote             : la cote de l'option le premier jour, au milieu de sa fourchette
    every             : on refait la copie toutes les `every` dates
    market_volatility : la volatilité à laquelle l'option cote les jours suivants. Elle permet de sortir avant la fin

    À chaque date, on ne lit que ce qui est déjà connu : la colonne du jour, et jamais les suivantes.
    """
    if every < 1 or every != int(every):
        raise ValueError(f"every doit être un nombre entier de dates, à partir de 1, et non {every}")
    last = prices.shape[1] - 1
    step = years / last  # le temps entre deux dates, en années
    volatility = np.broadcast_to(volatility, prices.shape)
    if market_volatility is not None:
        market_volatility = np.broadcast_to(market_volatility, prices.shape)

    held, shares, cash = np.ones(len(prices)), np.zeros(len(prices)), np.zeros(len(prices))
    parts = {name: np.zeros(len(prices)) for name in PARTS}

    def add(name, amount):
        parts[name] = parts[name] + amount

    previous = None
    for date in [*range(0, last, int(every)), last]:
        stock, left = prices[:, date], years - date * step
        if date < last:
            option = greeks(stock, strike, left, rate, volatility[:, date], kind)
            value = option.price
        else:
            value = payoff(stock, strike, kind)

        # 1. Ce qui s'est passé depuis la fois précédente
        if date == 0:
            add("Écart initial", value - quote)
            add("Coûts", -option_spread / 2 * quote)
            cash = cash - quote * (1 + option_spread / 2)  # on achète l'option
        else:
            before, length = previous, (date - previous_date) * step
            move = stock - prices[:, previous_date]
            change = volatility[:, date] - volatility[:, previous_date] if date < last else 0
            gains = {
                "Gamma": before.gamma * move**2 / 2,
                "Thêta": before.theta * length,
                "Vega": before.vega * change,
            }
            # L'effet de delta n'est pas un gain : les actions vendues l'annulent. Le reste échappe aux grecques
            gains["Résidu"] = value - before.price - before.delta * move - sum(gains.values())
            for name, gain in gains.items():
                add(name, held * gain)

        # 2. Faut-il sortir ? Oui, si vendre maintenant rapporte au moins autant que garder, coûts compris
        if market_volatility is not None and 0 < date < last:
            known = {"stock": stock, "strike": strike, "years": left, "rate": rate, "kind": kind}
            market = black_scholes_price(**known, volatility=market_volatility[:, date])
            later = holding_costs(
                **known, volatility=volatility[:, date], interval=every * step, stock_cost=stock_cost, borrow=borrow
            )
            sale = market * (1 - option_spread / 2) - stock_cost * abs(shares) * stock
            leaving = held * (sale >= value - sum(later.values()))
            gap = option.vega * (market_volatility[:, date] - volatility[:, date])
            add("Vega", leaving * gap)  # on comptait l'option à son juste prix, et on la vend à sa cote
            add("Résidu", leaving * (market - value - gap))
            add("Coûts", -leaving * option_spread / 2 * market)
            cash = cash + leaving * market * (1 - option_spread / 2)
            held = held - leaving

        # 3. Le dernier jour, l'option rapporte ce qu'elle doit et disparaît
        if date == last:
            cash = cash + held * value
            held = np.zeros(len(prices))

        # 4. On refait la copie : autant d'actions vendues que l'option en vaut. Sans option, on rachète tout
        target = -held * option.delta
        fee = stock_cost * abs(target - shares) * stock
        cash = cash - (target - shares) * stock - fee
        shares = target
        add("Coûts", -fee)
        yield State(date, stock, held, held * value, shares, cash, dict(parts))

        # 5. Jusqu'à la prochaine fois : la caisse rapporte des intérêts, et les actions empruntées se paient
        if date < last:
            length = (min(date + every, last) - date) * step
            financing = cash * (np.exp(rate * length) - 1) - borrow * length * np.maximum(-shares, 0) * stock
            cash = cash + financing
            add("Financement", financing)
            previous, previous_date = option, date


def replicate(prices, **settings):
    """Tient la position jusqu'au bout. Donne le gain sur chaque cours, en euros du dernier jour, et ses morceaux."""
    for state in journal(prices, **settings):
        pass  # comme pour l'arbre, on ne garde que la dernière date
    return pd.DataFrame(state.parts | {"Total": state.cash})


def trading_days(years):
    """La durée de l'option en jours de bourse, arrondie au quart de jour : on ne tire aucun prix entre deux."""
    days = round(years * DAYS * PER_DAY) / PER_DAY
    if days < 2:  # un seul jour ne suffit pas pour mesurer de combien l'action a bougé
        raise ValueError(f"years doit durer au moins 2 jours de bourse, soit {2 / DAYS:.4f}, et non {years}")
    return days


@lru_cache(maxsize=2)  # les mêmes cours servent à plusieurs essais : on ne les tire qu'une fois
def invent(*settings):
    return price_paths(*settings)


def prepare(
    stock,
    strike,
    years,
    rate,
    volatility,
    quote_volatility,
    realized_volatility,
    rhythm,
    kind,
    jumps,
    jump_size,
    catch_up,
    draws=DRAWS,
    seed=SEED,
    **costs,
):
    """Invente les cours, et traduit les réglages de la stratégie pour `journal` et `replicate`."""
    steps = round(trading_days(years) * PER_DAY)
    every = rhythm * PER_DAY
    if every < 1 or every != int(every):
        raise ValueError(f"rhythm doit être un multiple de {1 / PER_DAY} jour, et non {rhythm}")
    realized = volatility if realized_volatility is None else realized_volatility
    prices = invent(stock, years, steps, rate, realized, draws, jumps, jump_size, seed)
    settings = {"strike": strike, "years": years, "rate": rate, "volatility": volatility, "kind": kind, "every": every}
    settings["quote"] = black_scholes_price(stock, strike, years, rate, quote_volatility, kind)
    if catch_up is not None:  # le retard de la cote diminue de moitié tous les `catch_up` jours
        check(catch_up=catch_up)
        delay = (volatility - quote_volatility) * 0.5 ** (np.arange(steps + 1) / PER_DAY / catch_up)
        settings["market_volatility"] = volatility - delay
    return prices, settings | costs


class Run(NamedTuple):
    """La position tenue sur tous les cours inventés."""

    days: np.ndarray  # les jours où l'on a refait la copie
    gains: np.ndarray  # le gain cumulé : une ligne par jour, une colonne par cours
    parts: pd.DataFrame  # les morceaux du gain, le dernier jour : une ligne par cours
    kept: np.ndarray  # pendant combien de jours on a gardé l'option, sur chaque cours
    start: tuple  # nos actions et notre caisse, le premier jour


def follow(**trade):
    """Tient la position avec les réglages de la stratégie, et retient son gain à chaque date."""
    prices, settings = prepare(**trade)
    days, gains, held = [], [], []
    for state in journal(prices, **settings):
        if state.date == 0:  # le premier jour, tous les cours sont encore au même prix
            start = float(state.shares[0]), float(state.cash[0])
        days.append(state.date / PER_DAY)
        gains.append(sum(state.parts.values()))
        held.append(state.held)
    left = np.argmin(held, axis=0)  # `held` passe de 1 à 0 le jour de la sortie, au plus tard le dernier jour
    return Run(np.array(days), np.array(gains), pd.DataFrame(state.parts), np.array(days)[left], start)


def first_day(start):
    """Raconte la position du premier jour. Un nombre d'actions négatif veut dire qu'on les a vendues."""
    shares, cash = start
    action = f"et on vend {number(-shares, 4)} action" if shares < 0 else f"et {number(shares, 4)} action"
    if cash < 0:
        return f"On achète l'option {action}. Il manque {euros(-cash, 2)}, que l'on emprunte."
    return f"On achète l'option {action}. Il reste {euros(cash, 2)} en caisse, qui rapportent des intérêts."


def main(trade=TRADE):
    run = follow(**trade)
    final = run.gains[-1]
    gain, margin = mean_and_margin(final)
    parts = run.parts.mean().to_dict()
    result = {"Gain": gain, "Marge": margin, "Incertitude": final.std(), "Morceaux": parts}
    result |= {"Gagnants": (final > 0).mean(), "Jours": run.kept.mean(), "Départ": first_day(run.start)}
    print(f"Le premier jour : {result['Départ']}")
    print(f"\n{number(len(final))} cours inventés. En moyenne, pour une option, en centimes :\n")
    for name, value in parts.items():
        print(f"{name:<16}{cents(value):>8}")
    print(f"{'Gain net moyen':<16}{cents(gain):>8}   marge d'erreur {about(margin)}")
    print(f"\nEntre un cours et l'autre, le gain varie d'environ {number(100 * final.std())} centimes.")
    print(f"La position gagne de l'argent dans {percent(result['Gagnants'])} des cas.")

    if trade["catch_up"] is None:  # la cote ne bouge pas : on montre aussi ce qui se passe quand elle se corrige
        early = follow(**trade | {"catch_up": CATCH_UP})
        gain, margin = mean_and_margin(early.gains[-1])
        spread, days = early.gains[-1].std(), early.kept.mean()
        result["Sortie"] = {"Gain": gain, "Marge": margin, "Incertitude": spread, "Jours": days}
        print(f"\nSi la cote rattrapait la moitié de son retard tous les {CATCH_UP} jours, on sortirait plus tôt :")
        print(f"au bout de {number(days)} jours en moyenne, avec {cents(gain)} {about(margin)} centimes,")
        print(f"et un gain qui varie d'environ {number(100 * spread)} centimes.")

    title = f"Une option achetée {euros(decide(**trade).quote, 2)} : d'où vient le gain, et comment il évolue"
    lows, highs = np.quantile(run.gains, [0.05, 0.95], axis=1)
    plot_gain(parts, run.days, run.gains.mean(axis=1), lows, highs, title, "etape_8_gain.png")
    return result


if __name__ == "__main__":
    main()
