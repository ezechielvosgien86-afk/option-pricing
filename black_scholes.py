"""Étape 3 : le prix de l'option en un seul calcul, avec la formule de Black-Scholes."""

from math import erfc, sqrt

import numpy as np

from charts import cents, euros, number, plot_value
from option import EXAMPLE, check, payoff, side
from tree import tree_price

ERFC = np.frompyfunc(erfc, 1, 1)  # une fonction de Python, appliquée d'un coup à tout un tableau


def bell(x):
    """La courbe en cloche : la part des cas qui tombent sous x, pour un nombre ou tout un tableau."""
    return np.asarray(ERFC(-np.asarray(x) / sqrt(2)), dtype=float) / 2


def distances(stock, strike, years, rate, volatility):
    """Les deux nombres à chercher dans la courbe en cloche. Dans le métier, on les appelle d1 et d2."""
    check(stock=stock, strike=strike, years=years, volatility=volatility)
    spread = volatility * np.sqrt(years)  # l'ampleur habituelle des mouvements de l'action jusqu'au dernier jour
    d1 = np.log(stock / (strike * np.exp(-rate * years))) / spread + spread / 2
    return d1, d1 - spread


def copy_today(stock, strike, years, rate, volatility, kind="call"):
    """La copie de l'option, comme dans l'arbre : le nombre d'actions à acheter, et l'argent à emprunter.

    Pour un put, les deux nombres sont négatifs : la copie vend des actions, et place de l'argent.
    """
    way = side(kind)
    d1, d2 = distances(stock, strike, years, rate, volatility)
    strike_today = strike * np.exp(-rate * years)  # placée sans risque, cette somme devient le prix fixé
    return way * bell(way * d1), way * strike_today * bell(way * d2)


def black_scholes_price(stock, strike, years, rate, volatility, kind="call"):
    """Le prix de l'option aujourd'hui : ce que coûte sa copie."""
    shares, loan = copy_today(stock, strike, years, rate, volatility, kind)
    return shares * stock - loan


def main():
    price = black_scholes_price(**EXAMPLE)
    shares, loan = copy_today(**EXAMPLE)
    print(f"Prix de l'option : {euros(price, 2)}")
    print(f"Copie à faire    : {number(shares, 4)} action et {euros(loan, 2)} empruntés")

    print("\nL'arbre s'approche de la formule quand il a plus de pas :\n")
    print("Nombre de pas   Prix de l'arbre   Écart en centimes")
    for steps in [1, 10, 100, 1_000]:
        value = tree_price(**EXAMPLE, steps=steps)
        print(f"{number(steps):>13}   {euros(value, 2):>15}   {cents(value - price):>17}")

    strike = EXAMPLE["strike"]
    stock = np.arange(60, 141)
    today = [black_scholes_price(**EXAMPLE | {"stock": value}) for value in stock]
    title = "Un an avant la fin, l'option vaut plus que ce qu'elle rapporterait tout de suite"
    example = (EXAMPLE["stock"], price)
    plot_value(stock, today, payoff(stock, strike), strike, example, "Un an avant", title, "etape_3_formule.png")


if __name__ == "__main__":
    main()
