"""Étape 5 : comparer les trois prix, pour l'exemple puis avec d'autres réglages."""

import numpy as np
import pandas as pd

import black_scholes
import option
import simulation
import tree
from black_scholes import black_scholes_price
from charts import about, cents, euros, number, plot_convergence
from option import EXAMPLE
from simulation import gains_today, mean_and_margin, simulated_price
from tree import tree_price

STEPS, DRAWS = 1_000, 1_000_000

# Un seul réglage change à la fois, par rapport à l'exemple
CHANGES = {
    "L'exemple": {},
    "Durée de 3 mois": {"years": 0.25},
    "Durée de 2 ans": {"years": 2},
    "Volatilité de 10 %": {"volatility": 0.10},
    "Volatilité de 40 %": {"volatility": 0.40},
    "Prix fixé à 80 €": {"strike": 80},
    "Prix fixé à 120 €": {"strike": 120},
}


def compare(changes):
    """Les trois prix pour chaque réglage, et la marge d'erreur des tirages, en euros."""
    rows = {}
    for name, change in changes.items():
        settings = EXAMPLE | change
        mean, margin = simulated_price(**settings, draws=DRAWS)
        rows[name] = {
            "Formule": black_scholes_price(**settings),
            "Arbre": tree_price(**settings, steps=STEPS),
            "Tirages": mean,
            "Marge": margin,
        }
    return pd.DataFrame.from_dict(rows, orient="index")


def show(prices):
    """Met le tableau en forme : les prix en euros, puis les écarts avec la formule et la marge en centimes."""
    table = prices[["Formule", "Arbre", "Tirages"]].map(lambda price: euros(price, 2))
    table["Écart arbre"] = (prices["Arbre"] - prices["Formule"]).map(cents)
    table["Écart tirages"] = (prices["Tirages"] - prices["Formule"]).map(cents)
    table["Marge"] = prices["Marge"].map(about)
    return table


def main():
    for step in [option, tree, black_scholes, simulation]:
        print(f"\n{step.__doc__}\n")  # la phrase écrite tout en haut du fichier de l'étape
        step.main()

    print(f"\n{__doc__}\n")
    print(f"Arbre de {number(STEPS)} pas, et {number(DRAWS)} de tirages.")
    print("Les écarts avec la formule et la marge d'erreur des tirages sont en centimes.\n")
    prices = compare(CHANGES)
    print(show(prices).to_string())
    gaps = prices[["Arbre", "Tirages"]].sub(prices["Formule"], axis=0).abs()
    tree_gap, draw_gap = (number(100 * gap, 1) for gap in gaps.max())
    print(f"\nPlus grand écart avec la formule, en centimes : {tree_gap} pour l'arbre, {draw_gap} pour les tirages")
    inside = (gaps["Tirages"] <= prices["Marge"]).sum()
    print(f"Écart des tirages plus petit que leur marge d'erreur : {inside} fois sur {len(prices)}")

    # L'exemple, avec de plus en plus de pas, puis de plus en plus de tirages
    steps = np.arange(1, 51)
    trees = [tree_price(**EXAMPLE, steps=count) for count in steps]
    draws = np.geomspace(1_000, DRAWS, 200).round().astype(int)
    gains = gains_today(**EXAMPLE, draws=DRAWS)
    means, margins = np.transpose([mean_and_margin(gains[:count]) for count in draws])
    title = "Plus on calcule, plus l'arbre et les tirages s'approchent de la formule"
    plot_convergence(steps, trees, draws, means, margins, prices["Formule"].iloc[0], title, "etape_5_comparaison.png")


if __name__ == "__main__":
    main()
