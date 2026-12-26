"""Des cours d'action inventés, date après date, avec ou sans sauts."""

import numpy as np

from option import check, check_costs
from simulation import SEED, final_prices


def calm_variance(volatility, jumps, jump_size):
    """Ce que les sauts laissent aux mouvements de tous les jours, au carré. Négatif quand il y a trop de sauts."""
    return volatility**2 - jumps * (jump_size**2 + jump_size**4 / 4)


def price_paths(stock, years, steps, drift, volatility, draws, jumps=0, jump_size=0.10, seed=SEED):
    """Tire au hasard des cours complets : un par ligne, une date par colonne. La première colonne est aujourd'hui.

    drift      : la hausse moyenne de l'action, par an (0.05 = 5 %)
    volatility : l'ampleur totale des mouvements par an, sauts compris
    jumps      : le nombre moyen de sauts par an. Un saut change le prix d'un coup, vers le haut ou vers le bas
    jump_size  : l'ampleur habituelle d'un saut (0.10 = 10 %)
    """
    check(stock=stock, years=years, steps=steps, volatility=volatility, draws=draws, jump_size=jump_size)
    check_costs(jumps=jumps)
    calm = calm_variance(volatility, jumps, jump_size)
    if calm < 0:
        raise ValueError("Trop de sauts : à eux seuls, ils bougent l'action plus que la volatilité demandée")

    step, shape = years / steps, (draws, steps)
    random = np.random.default_rng(seed)
    moves = final_prices(1, step, drift, np.sqrt(calm), random.standard_normal(shape))  # ce que devient 1 € d'action
    if jumps:
        count = random.poisson(jumps * step, shape)  # le nombre de sauts de chaque pas : presque toujours 0
        moves *= final_prices(1, count, 0, jump_size, random.standard_normal(shape))
    return stock * np.cumprod(np.column_stack([np.ones(draws), moves]), axis=1)
