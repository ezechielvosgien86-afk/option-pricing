"""Étape 1 : ce que rapporte une option le dernier jour."""

import numpy as np

from charts import euros, plot_payoff

# L'exemple suivi dans tout le projet. Les nombres sont inventés.
EXAMPLE = {
    "stock": 100,  # le prix de l'action aujourd'hui, en euros
    "strike": 100,  # le prix fixé d'avance, auquel on a le droit d'acheter
    "years": 1,  # la durée de l'option, en années
    "rate": 0.05,  # ce que rapporte l'argent placé sans risque : 5 % par an
    "volatility": 0.20,  # l'ampleur habituelle des hausses et des baisses de l'action : 20 % par an
}


def side(kind):
    """Le sens de l'option : 1 pour le droit d'acheter (call), -1 pour le droit de vendre (put)."""
    if kind not in ("call", "put"):
        raise ValueError(f"kind doit être call ou put, et non {kind}")
    return 1 if kind == "call" else -1


def payoff(stock, strike, kind="call"):
    """Ce que rapporte l'option le dernier jour, en euros, sans compter le prix payé pour l'avoir.

    stock  : le prix de l'action ce jour-là, ou plusieurs prix possibles
    strike : le prix fixé d'avance, auquel on a le droit d'acheter
    kind   : "call" pour le droit d'acheter, "put" pour le droit de vendre
    """
    # Au-dessus du prix fixé, on gagne l'écart. En dessous, on ne se sert pas de l'option : 0, jamais moins.
    return np.maximum(side(kind) * (stock - strike), 0)


def check(**numbers):
    """Refuse un nombre nul ou négatif : mieux vaut un message clair qu'un prix faux."""
    for name, value in numbers.items():
        if not np.all(np.asarray(value) > 0):  # un nombre, ou tout un tableau
            raise ValueError(f"{name} doit être plus grand que 0, et non {value}")


def check_costs(**numbers):
    """Refuse un nombre négatif. Zéro est permis : une opération peut être gratuite."""
    for name, value in numbers.items():
        if not np.all(np.asarray(value) >= 0):
            raise ValueError(f"{name} doit valoir 0 ou plus, et non {value}")


def main():
    strike = EXAMPLE["strike"]
    print(f"On a le droit d'acheter l'action à {euros(strike)}. Le dernier jour :\n")
    print("Prix de l'action   L'option rapporte")
    for stock in [80, 90, 100, 110, 120]:
        print(f"{euros(stock):>16}   {euros(payoff(stock, strike)):>17}")

    stock = np.arange(60, 141)  # tous les prix de 60 à 140 €, un par euro
    examples = {price: payoff(price, strike) for price in [90, 120]}
    title = "Ce que rapporte l'option le dernier jour"
    plot_payoff(stock, payoff(stock, strike), strike, examples, title, "etape_1_option.png")


if __name__ == "__main__":
    main()
