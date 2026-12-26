"""Étape 2 : le prix de l'option avec un arbre, où l'action monte ou baisse à chaque pas."""

from math import exp, sqrt

import numpy as np

from charts import euros, number, plot_tree
from option import EXAMPLE, check, payoff


def copy_option(stock_up, stock_down, value_up, value_down, growth=1):
    """Copie l'option sur un pas. Donne le nombre d'actions à acheter, et l'argent à emprunter.

    Après ce pas, la copie vaut autant que l'option, que l'action monte ou qu'elle baisse.
    growth : ce qu'il faut rendre à la fin du pas pour 1 € emprunté
    """
    shares = (value_up - value_down) / (stock_up - stock_down)
    loan = (shares * stock_down - value_down) / growth
    return shares, loan


def tree(stock, strike, years, rate, volatility, steps):
    """Remplit l'arbre en partant de la fin : donne les prix de l'action et de l'option le dernier jour,
    puis un pas plus tôt, et ainsi de suite jusqu'à aujourd'hui.
    """
    check(stock=stock, strike=strike, years=years, volatility=volatility, steps=steps)
    step = years / steps  # la durée d'un pas, en années
    rise = exp(volatility * sqrt(step))  # une hausse multiplie le prix de l'action par ce nombre, une baisse le divise
    growth = exp(rate * step)  # ce que devient 1 € placé sans risque pendant un pas
    if not 1 / rise < growth < rise:
        raise ValueError("Il faut plus de pas : ici, l'argent sans risque sort de ce que l'action peut faire en un pas")

    # Le dernier jour, l'action a monté 0, 1, 2... ou `steps` fois : un prix pour chaque cas, du plus bas au plus haut
    stocks = stock * rise ** np.arange(-steps, steps + 1, 2.0)
    values = payoff(stocks, strike)
    yield stocks, values
    for _ in range(steps):
        shares, loan = copy_option(stocks[1:], stocks[:-1], values[1:], values[:-1], growth)
        stocks = stocks[1:] / rise  # le prix de l'action avant ce pas
        values = shares * stocks - loan  # ce que coûte la copie : c'est le prix de l'option
        yield stocks, values


def tree_price(stock, strike, years, rate, volatility, steps):
    """Le prix de l'option aujourd'hui, avec un arbre de `steps` pas."""
    for _, values in tree(stock, strike, years, rate, volatility, steps):
        pass  # on ne garde que la dernière date calculée : aujourd'hui
    return values[0]


def main():
    print("Un seul pas, sans intérêts : l'action passe de 100 € à 120 € ou à 80 €.")
    shares, loan = copy_option(stock_up=120, stock_down=80, value_up=20, value_down=0)
    print(f"Copie de l'option : {number(shares, 1)} action et {euros(loan)} empruntés")
    print(f"Prix de l'option  : {euros(shares * 100 - loan)}")

    print("\nL'exemple du projet, avec des pas de plus en plus petits :\n")
    print("Nombre de pas   Prix de l'option")
    for steps in [1, 3, 10, 100, 1_000]:
        print(f"{number(steps):>13}   {euros(tree_price(**EXAMPLE, steps=steps), 2):>16}")

    dates = list(tree(**EXAMPLE, steps=3))[::-1]  # remis dans l'ordre du temps
    price = dates[0][1][0]
    names = ["Aujourd'hui", "Dans 4 mois", "Dans 8 mois", "Le dernier jour"]
    title = f"Un arbre de trois pas : l'option vaut {euros(price, 2)} aujourd'hui"
    plot_tree(dates, names, title, "etape_2_arbre.png")


if __name__ == "__main__":
    main()
