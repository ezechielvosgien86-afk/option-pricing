"""Étape 4 : le prix de l'option avec un grand nombre de tirages au hasard (méthode de Monte-Carlo)."""

import numpy as np

from black_scholes import black_scholes_price
from charts import about, cents, euros, number, percent, plot_ends
from option import EXAMPLE, check, payoff

SEED = 2026  # le point de départ du hasard : le même nombre redonne les mêmes tirages


def final_prices(stock, years, rate, volatility, luck):
    """Le prix de l'action le dernier jour, selon la chance tirée au hasard.

    luck : la chance de chaque tirage, égale à 0 en moyenne et le plus souvent entre -1 et 1

    On imagine un monde où l'action rapporte en moyenne autant que l'argent sans risque. Là, le prix de l'option est
    simplement la moyenne de ce qu'elle rapporte. On a le droit de s'y placer, car l'arbre l'a montré : pour copier
    l'option, on n'a pas besoin de savoir si l'action a beaucoup ou peu de chances de monter.
    """
    spread = volatility * np.sqrt(years)  # l'ampleur habituelle des mouvements de l'action jusqu'au dernier jour
    # Une forte hausse ajoute plus d'euros qu'une forte baisse n'en retire : « - spread**2 / 2 » compense cet écart
    return stock * np.exp(rate * years - spread**2 / 2 + spread * luck)


def gains_today(stock, strike, years, rate, volatility, draws, seed=SEED):
    """Ce que l'option rapporte à chaque tirage, en euros d'aujourd'hui."""
    check(stock=stock, strike=strike, years=years, volatility=volatility, draws=draws)
    luck = np.random.default_rng(seed).standard_normal(draws)
    ends = final_prices(stock, years, rate, volatility, luck)
    return payoff(ends, strike) * np.exp(-rate * years)  # 1 € reçu à la fin vaut un peu moins aujourd'hui


def mean_and_margin(values):
    """La moyenne des tirages, et sa marge d'erreur : 9 fois sur 10, le hasard seul crée un écart plus petit qu'elle."""
    if len(values) < 2:
        raise ValueError("Il faut au moins deux tirages pour mesurer la marge d'erreur")
    # 1,645 vient de la courbe en cloche : 90 % des cas tombent à moins de 1,645 fois l'écart habituel
    return values.mean(), 1.645 * values.std(ddof=1) / np.sqrt(len(values))


def simulated_price(stock, strike, years, rate, volatility, draws, seed=SEED):
    """Le prix de l'option aujourd'hui, avec `draws` tirages au hasard, et sa marge d'erreur."""
    return mean_and_margin(gains_today(stock, strike, years, rate, volatility, draws, seed))


def main():
    formula = black_scholes_price(**EXAMPLE)
    print(f"Prix de la formule : {euros(formula, 2)}. La marge et l'écart sont en centimes.\n")
    print("Nombre de tirages   Prix de l'option   Marge d'erreur   Écart avec la formule")
    for draws in [100, 10_000, 1_000_000]:
        price, margin = simulated_price(**EXAMPLE, draws=draws)
        cells = f"{euros(price, 2):>16}   {about(margin):>14}   {cents(price - formula):>21}"
        print(f"{number(draws):>17}   {cells}")

    strike = EXAMPLE["strike"]
    luck = np.random.default_rng(SEED).standard_normal(1_000_000)  # les mêmes tirages que la dernière ligne du tableau
    ends = final_prices(EXAMPLE["stock"], EXAMPLE["years"], EXAMPLE["rate"], EXAMPLE["volatility"], luck)
    used = ends > strike  # les tirages où l'on se sert de l'option
    gain = payoff(ends[used], strike).mean()
    below = f"{percent(1 - used.mean())} des tirages :\nl'option rapporte 0 €"
    above = f"{percent(used.mean())} des tirages :\nl'option rapporte {euros(gain, 2)} en moyenne"
    title = "Un million de fins possibles pour l'action, tirées au hasard"
    plot_ends(ends, strike, below, above, title, "etape_4_tirages.png")


if __name__ == "__main__":
    main()
