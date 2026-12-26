"""Étape 6 : ce qui fait bouger le prix de l'option (les « grecques »), et la volatilité que ce prix suppose."""

from typing import NamedTuple

import numpy as np

from black_scholes import black_scholes_price, copy_today, distances
from charts import euros, number, short_euros
from option import EXAMPLE, check, side
from strategy_charts import plot_greeks

DAYS = 252  # le nombre habituel de jours de bourse dans une année
OPTION = EXAMPLE | {"years": 0.25}  # l'option de la stratégie : celle du projet, mais sur trois mois


class Greeks(NamedTuple):
    """Le prix de l'option, et de combien il change quand une seule chose bouge un peu."""

    price: float
    delta: float  # quand l'action monte de 1 €. C'est aussi le nombre d'actions de la copie
    gamma: float  # de combien delta change quand l'action monte de 1 € : la copie est alors à refaire
    theta: float  # quand un an passe. Négatif le plus souvent : l'option s'use avec le temps
    vega: float  # quand la volatilité monte de 1, donc de 100 points
    rho: float  # quand le taux monte de 1, donc de 100 points


def greeks(stock, strike, years, rate, volatility, kind="call"):
    """Le prix de l'option et ses grecques, avec la formule de Black-Scholes."""
    shares, loan = copy_today(stock, strike, years, rate, volatility, kind)
    d1, _ = distances(stock, strike, years, rate, volatility)
    height = np.exp(-(d1**2) / 2) / np.sqrt(2 * np.pi)  # la hauteur de la courbe en cloche en d1
    gamma = height / (stock * volatility * np.sqrt(years))
    # Ce que les mouvements habituels de l'action rapportent en un an, grâce à gamma. Le temps coûte autant
    movements = gamma * stock**2 * volatility**2 / 2
    return Greeks(
        price=shares * stock - loan,
        delta=shares,
        gamma=gamma,
        theta=-movements - rate * loan,
        vega=gamma * stock**2 * volatility * years,
        rho=years * loan,
    )


def implied_volatility(price, stock, strike, years, rate, kind="call"):
    """La volatilité qui, mise dans la formule, redonne ce prix : celle que le marché suppose."""
    check(price=price, stock=stock, strike=strike, years=years)
    strike_today = strike * np.exp(-rate * years)
    lowest, highest = max(side(kind) * (stock - strike_today), 0), stock if kind == "call" else strike_today
    if not lowest < price < highest:
        limits = f"{number(lowest, 2)} et {euros(highest, 2)}"
        raise ValueError(f"Aucune volatilité ne donne ce prix : il doit être entre {limits}")

    def too_cheap(volatility):
        return black_scholes_price(stock, strike, years, rate, volatility, kind) < price

    low, high = 0, 1
    while too_cheap(high):
        high *= 2
    for _ in range(60):  # le prix monte avec la volatilité : on coupe l'intervalle en deux, encore et encore
        middle = (low + high) / 2
        low, high = (middle, high) if too_cheap(middle) else (low, middle)
    return high


def draw(stock, strike, years, rate, volatility, kind="call"):
    """Trace les grecques d'une option selon le prix de l'action, de la moitié à une fois et demie son prix du jour."""
    stocks = stock * np.arange(50, 151) / 100
    curves = greeks(stocks, strike, years, rate, volatility, kind)
    panels = {
        "Delta : {} action dans la copie": curves.delta,
        "Gamma : delta change de {} pour 1 €": curves.gamma,
        "Thêta : {} € par jour de bourse": curves.theta / DAYS,
        "Vega : {} € par point de volatilité": curves.vega / 100,
    }
    right = "d'acheter" if kind == "call" else "de vendre"
    title = f"Les grecques du droit {right} à {short_euros(strike)}, à {number(years * DAYS)} jours de la fin"
    note = f"Point bleu, et nombre écrit au-dessus : l'action est à {short_euros(stock)}"
    plot_greeks(stocks, panels, stock, strike, note, title, "etape_6_grecques.png")


def main():
    call, put = (greeks(**OPTION, kind=kind) for kind in ("call", "put"))
    rows = [
        ("Prix", [euros(option.price, 2) for option in (call, put)]),
        ("Delta : actions de la copie", [number(option.delta, 4) for option in (call, put)]),
        ("Gamma : delta, si l'action prend 1 €", [number(option.gamma, 4) for option in (call, put)]),
        ("Thêta : un jour de bourse qui passe", [euros(option.theta / DAYS, 3) for option in (call, put)]),
        ("Vega : un point de volatilité en plus", [euros(option.vega / 100, 2) for option in (call, put)]),
        ("Rhô : un point de taux en plus", [euros(option.rho / 100, 2) for option in (call, put)]),
    ]
    print(f"{'':<38}{'Call':>9}{'Put':>10}")
    for name, cells in rows:
        print(f"{name:<38}{cells[0]:>9}{cells[1]:>10}")

    strike_today = OPTION["strike"] * np.exp(-OPTION["rate"] * OPTION["years"])
    gap = euros(OPTION["stock"] - strike_today, 2)
    print(f"\nCall - put : {euros(call.price - put.price, 2)}. Action - prix fixé placé aujourd'hui : {gap}")

    known = {name: value for name, value in OPTION.items() if name != "volatility"}
    quote = round(black_scholes_price(**known, volatility=0.18), 2)
    found = implied_volatility(quote, **known)
    print(f"Une option cotée {euros(quote, 2)} suppose une volatilité de {number(100 * found, 1)} %")
    draw(**OPTION)


if __name__ == "__main__":
    main()
