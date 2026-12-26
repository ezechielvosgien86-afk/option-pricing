"""Étape 7 : le signal d'entrée. L'option cote-t-elle moins cher que sa copie, coûts compris ?"""

from typing import NamedTuple

import numpy as np

from black_scholes import black_scholes_price
from charts import cents, euros, number
from greeks import DAYS, OPTION, greeks
from option import check, check_costs

# Un exemple pour essayer la stratégie, pas une mesure du marché : tous ces nombres sont inventés
QUOTE_VOLATILITY = 0.18  # l'option cote comme si l'action bougeait de 18 % par an, alors qu'on prévoit 20 %
COSTS = {
    "stock_cost": 0.0005,  # chaque achat ou vente d'actions coûte 0,05 % de son montant
    "option_spread": 0.02,  # l'écart entre le prix d'achat et le prix de vente de l'option : 2 % de sa cote
    "borrow": 0.005,  # emprunter les actions que l'on vend sans les avoir coûte 0,5 % de leur valeur par an
}
# Tous les réglages de la stratégie. Les étapes suivantes en changent un à la fois
TRADE = OPTION | COSTS | {
    "kind": "call",
    "quote_volatility": QUOTE_VOLATILITY,
    "realized_volatility": None,  # de combien l'action bougera vraiment. None : autant que prévu
    "rhythm": 1,  # on refait la copie tous les jours de bourse
    "jumps": 0,  # le nombre moyen de sauts par an, et leur ampleur habituelle
    "jump_size": 0.10,
    "catch_up": None,  # en combien de jours la cote rattrape la moitié de son retard. None : jamais
}


class Signal(NamedTuple):
    """Les nombres de la décision, en euros d'aujourd'hui, pour une option."""

    replication: float  # ce que coûte la copie
    quote: float  # la cote de l'option, au milieu de sa fourchette
    gap: float  # l'écart entre les deux
    costs: dict  # chaque coût prévu
    net: float  # ce qu'il reste de l'écart, une fois tous les coûts payés
    enter: bool  # la décision


def holding_costs(stock, strike, years, rate, volatility, kind="call", interval=1 / DAYS, stock_cost=0, borrow=0):
    """Ce que la copie coûtera encore en moyenne jusqu'à la fin, une fois en place. En euros d'aujourd'hui.

    interval : le temps entre deux rebalancements, en années
    """
    check(interval=interval)
    option = greeks(stock, strike, years, rate, volatility, kind)
    times = np.ceil(np.round(years / interval, 9)) - 1  # combien de fois on refera la copie avant la fin
    # Le mouvement moyen de l'action d'une fois à l'autre : 0,8 fois son ampleur habituelle, d'après la courbe en cloche
    move = np.sqrt(2 / np.pi) * volatility * np.sqrt(interval) * stock
    return {
        "Rebalancements": stock_cost * times * option.gamma * move * stock,
        "Dernières actions": stock_cost * abs(option.delta) * stock,
        # On n'emprunte des actions que pour en vendre : c'est le cas quand la copie en contient
        "Emprunt des actions": borrow * years * np.maximum(option.delta, 0) * stock,
    }


def expected_costs(quote, stock_cost=0, option_spread=0, borrow=0, interval=1 / DAYS, **option):
    """Tous les coûts prévus le jour de l'entrée, sans rien savoir de la suite."""
    check_costs(stock_cost=stock_cost, option_spread=option_spread, borrow=borrow)
    later = holding_costs(**option, interval=interval, stock_cost=stock_cost, borrow=borrow)
    return {
        "Fourchette de l'option": option_spread / 2 * quote,  # on achète au-dessus du milieu, d'une demi-fourchette
        "Premières actions": later["Dernières actions"],  # on en vend d'abord autant qu'on en rachètera en moyenne
        **later,
    }


def signal(quote, stock, strike, years, rate, volatility, kind="call", **costs):
    """Décide d'entrer ou non : on achète l'option et on vend sa copie si l'écart dépasse les coûts prévus."""
    option = {"stock": stock, "strike": strike, "years": years, "rate": rate, "volatility": volatility, "kind": kind}
    replication = black_scholes_price(**option)
    expected = expected_costs(quote, **costs, **option)
    gap = replication - quote
    net = gap - sum(expected.values())
    return Signal(replication, quote, gap, expected, net, net > 0)


def decide(**trade):
    """Le signal, à partir de tous les réglages de la stratégie. Il ignore ce qu'on ne sait pas encore ce jour-là."""
    option = {name: trade[name] for name in [*OPTION, "kind"]}
    costs = {name: trade[name] for name in COSTS}
    quote = black_scholes_price(**option | {"volatility": trade["quote_volatility"]})
    return signal(quote, **option, **costs, interval=trade["rhythm"] / DAYS)


def main(trade=TRADE):
    decision = decide(**trade)
    prices = f"La copie coûte {euros(decision.replication, 2)} et l'option cote {euros(decision.quote, 2)}"
    print(f"{prices}. En centimes :\n")
    print(f"{'Écart':<24}{number(100 * decision.gap, 1):>6}")
    for name, cost in decision.costs.items():
        print(f"  {name:<22}{number(100 * cost, 1):>6}")
    print(f"{'Coûts prévus':<24}{number(100 * sum(decision.costs.values()), 1):>6}")
    print(f"{'Il reste':<24}{cents(decision.net):>6}")
    choice = "on achète l'option et on vend sa copie" if decision.enter else "on ne fait rien"
    print(f"\nDécision : {choice}.")
    return decision


if __name__ == "__main__":
    main()
