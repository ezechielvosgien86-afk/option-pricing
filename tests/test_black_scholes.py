"""Tests de l'étape 3, sur un exemple calculé à la main avec une table de la courbe en cloche.

L'action et le prix fixé sont à 100 €, pour un an, avec un taux de 5 % et une volatilité de 20 %.
  Pour payer 100 € dans un an, il suffit de placer 95,12 € aujourd'hui.
  d1 = 0,05 / 0,20 + 0,20 / 2 = 0,35 et d2 = 0,35 - 0,20 = 0,15
  La table donne 0,6368 pour 0,35 et 0,5596 pour 0,15.
  Prix = 100 x 0,6368 - 95,12 x 0,5596 = 63,68 - 53,23 = 10,45 €

Le droit de vendre (put), avec les mêmes nombres : la table donne 0,3632 pour -0,35 et 0,4404 pour -0,15.
  Sa copie vend 0,3632 action et place 95,12 x 0,4404 = 41,89 €. Prix = 41,89 - 36,32 = 5,57 €
"""

import numpy as np
import pytest

from black_scholes import black_scholes_price, copy_today, main
from option import payoff
from tree import copy_option, tree, tree_price

SETTINGS = {"stock": 100, "strike": 100, "years": 1, "rate": 0.05, "volatility": 0.20}


def test_the_formula_matches_the_example_done_by_hand():
    shares, loan = copy_today(**SETTINGS)
    assert (shares, loan) == (pytest.approx(0.6368, abs=0.0001), pytest.approx(53.23, abs=0.005))
    assert black_scholes_price(**SETTINGS) == pytest.approx(10.45, abs=0.005)


def test_the_formula_matches_a_published_example():
    # Le mode d'emploi de la calculatrice HP 12c Platinum, page 201 : une action à 42 $, un prix fixé à 40 $,
    # six mois, un taux de 10 % et une volatilité de 20 % -> 4,76 $
    price = black_scholes_price(stock=42, strike=40, years=0.5, rate=0.10, volatility=0.20)
    assert price == pytest.approx(4.76, abs=0.005)


def test_the_copy_of_a_put_sells_shares_and_lends_money():
    shares, loan = copy_today(**SETTINGS, kind="put")
    assert (shares, loan) == (pytest.approx(-0.3632, abs=0.0001), pytest.approx(-41.89, abs=0.005))
    assert black_scholes_price(**SETTINGS, kind="put") == pytest.approx(5.57, abs=0.005)


@pytest.mark.parametrize("kind", ["call", "put"])
def test_many_prices_at_once_are_the_same_as_one_by_one(kind):
    stocks, volatilities = np.array([60, 100, 140]), np.array([0.10, 0.20, 0.40])
    together = black_scholes_price(**SETTINGS | {"stock": stocks, "volatility": volatilities}, kind=kind)
    apart = [
        black_scholes_price(**SETTINGS | {"stock": stock, "volatility": volatility}, kind=kind)
        for stock, volatility in zip(stocks, volatilities)
    ]
    assert together.tolist() == apart


def test_the_formula_buys_as_many_shares_as_the_tree():
    *_, (stocks, values), _ = tree(**SETTINGS, steps=1_000)  # la date juste après aujourd'hui : deux cases
    shares, _ = copy_option(stocks[1], stocks[0], values[1], values[0])
    assert shares == pytest.approx(copy_today(**SETTINGS)[0], abs=0.001)


def test_the_tree_gets_closer_with_more_steps():
    gaps = [abs(tree_price(**SETTINGS, steps=steps) - black_scholes_price(**SETTINGS)) for steps in [1, 10, 100, 1_000]]
    assert gaps == sorted(gaps, reverse=True)
    assert gaps[-1] < 0.01  # moins d'un centime


@pytest.mark.parametrize("change", [{"years": 2}, {"volatility": 0.30}, {"rate": 0.08}, {"stock": 110}, {"strike": 90}])
def test_what_makes_the_option_more_expensive(change):
    assert black_scholes_price(**SETTINGS | change) > black_scholes_price(**SETTINGS)


@pytest.mark.parametrize("stock", [1, 50, 100, 200, 10_000])
def test_the_price_stays_between_its_two_limits(stock):
    # Avec un taux positif, l'option vaut au moins ce qu'elle rapporterait tout de suite, et jamais plus que l'action
    price = black_scholes_price(**SETTINGS | {"stock": stock})
    assert payoff(stock, strike=100) <= price <= stock


def test_the_price_at_the_very_end_is_the_payoff():
    # Une minute avant la fin, il ne reste presque plus rien à attendre
    minute = 1 / (365 * 24 * 60)
    for stock, gain in [(90, 0), (120, 20)]:
        assert black_scholes_price(**SETTINGS | {"stock": stock, "years": minute}) == pytest.approx(gain, abs=0.001)


def test_a_stock_that_never_moves_gives_a_clear_message():
    with pytest.raises(ValueError, match="volatility doit être plus grand que 0"):
        black_scholes_price(**SETTINGS | {"volatility": 0})


def test_the_program_prints_the_price_and_the_gap_of_the_tree(tmp_path, capsys):
    main()
    lines = [" ".join(line.split()) for line in capsys.readouterr().out.splitlines()]
    assert "Prix de l'option : 10,45 €" in lines
    assert "Copie à faire : 0,6368 action et 53,23 € empruntés" in lines  # 63,68 - 53,23 = 10,45 €
    assert "1 12,16 € +171,2" in lines  # un seul pas : 1,71 € de trop
    assert "1 000 10,45 € -0,2" in lines
    assert (tmp_path / "figures" / "etape_3_formule.png").exists()


def test_the_chart_shows_the_price_today_and_the_payoff(drawn):
    main()
    [axis] = drawn[0].axes
    today, last_day, point = (dict(line.get_xydata().tolist()) for line in axis.lines)
    assert today[100] == pytest.approx(10.45, abs=0.005)
    assert today[140] == pytest.approx(black_scholes_price(**SETTINGS | {"stock": 140}))
    assert (last_day[90], last_day[120]) == (0, 20)
    assert point == {100: today[100]}
