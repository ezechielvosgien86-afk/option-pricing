"""Tests de l'étape 4, sur quatre tirages calculés à la main.

L'option rapporte 30 €, 10 €, 0 € et 0 € : en moyenne, 40 / 4 = 10 €.
  Écarts avec la moyenne : 20, 0, -10 et -10. Leurs carrés font 400 + 0 + 100 + 100 = 600.
  Ampleur habituelle : racine de 600 / 3 = 14,14 €
  Marge d'erreur à 90 % : 1,645 x 14,14 / racine de 4 = 11,63 €
"""

import numpy as np
import pytest

from black_scholes import black_scholes_price
from simulation import final_prices, main, mean_and_margin, simulated_price

SETTINGS = {"stock": 100, "strike": 100, "years": 1, "rate": 0.05, "volatility": 0.20}


def test_the_mean_and_its_margin_done_by_hand():
    assert mean_and_margin(np.array([30, 10, 0, 0])) == (10, pytest.approx(11.63, abs=0.005))


def test_the_final_price_follows_the_luck_of_the_draw():
    # Sans chance ni malchance : 100 x exp(0,05 - 0,20² / 2) = 103,05 €. Un cran de chance ou de malchance change ce
    # prix de 0,20 dans l'exponentielle : 100 x exp(0,23) = 125,86 € et 100 x exp(-0,17) = 84,37 €.
    luck = np.array([-1, 0, 1])
    prices = final_prices(stock=100, years=1, rate=0.05, volatility=0.20, luck=luck)
    assert prices == pytest.approx([84.37, 103.05, 125.86], abs=0.005)


def test_four_years_make_the_moves_twice_as_wide():
    # Deux fois plus amples, et non quatre : 0,20 x racine de 4 = 0,40. Avec un cran de chance :
    # 100 x exp(0,05 x 4 - 0,40² / 2 + 0,40) = 100 x exp(0,52) = 168,20 €
    price = final_prices(stock=100, years=4, rate=0.05, volatility=0.20, luck=1)
    assert price == pytest.approx(168.20, abs=0.005)


def test_on_average_the_stock_earns_the_safe_rate():
    # 100 € placés à 5 % pendant deux ans deviennent 110,52 €. La moyenne des tirages doit tomber à côté.
    luck = np.random.default_rng(1).standard_normal(1_000_000)
    prices = final_prices(stock=100, years=2, rate=0.05, volatility=0.20, luck=luck)
    assert prices.mean() == pytest.approx(110.52, abs=0.10)


def test_the_margin_contains_the_formula_nine_times_out_of_ten():
    # 1 000 essais, chacun avec ses propres tirages. Le hasard seul laisse passer 1 essai sur 10 environ.
    price = black_scholes_price(**SETTINGS)
    trials = [simulated_price(**SETTINGS, draws=5_000, seed=seed) for seed in range(1_000)]
    hits = sum(abs(mean - price) <= margin for mean, margin in trials)
    assert 870 <= hits <= 930


def test_a_hundred_times_more_draws_divide_the_margin_by_ten():
    _, wide = simulated_price(**SETTINGS, draws=10_000)
    _, narrow = simulated_price(**SETTINGS, draws=1_000_000)
    assert wide / narrow == pytest.approx(10, rel=0.05)


def test_the_same_seed_gives_the_same_price():
    assert simulated_price(**SETTINGS, draws=1_000, seed=1) == simulated_price(**SETTINGS, draws=1_000, seed=1)
    assert simulated_price(**SETTINGS, draws=1_000, seed=1) != simulated_price(**SETTINGS, draws=1_000, seed=2)


def test_too_few_draws_give_a_clear_message():
    with pytest.raises(ValueError, match="draws doit être plus grand que 0"):
        simulated_price(**SETTINGS, draws=0)
    with pytest.raises(ValueError, match="deux tirages"):  # avec un seul, pas de marge d'erreur
        simulated_price(**SETTINGS, draws=1)


def test_the_program_prints_the_margin_and_the_gap(tmp_path, capsys):
    main()
    rows = {}  # les lignes du tableau, retrouvées par le nombre de tirages
    for line in capsys.readouterr().out.splitlines():
        first, *others = [cell.strip() for cell in line.split("   ") if cell.strip()] or [""]
        rows[first] = others
    for draws in [100, 10_000, 1_000_000]:
        price, margin = simulated_price(**SETTINGS, draws=draws)
        printed_price, printed_margin, printed_gap = rows[f"{draws:,}".replace(",", " ")]
        assert float(printed_price.removesuffix(" €").replace(",", ".")) == pytest.approx(price, abs=0.0051)
        assert float(printed_margin.removeprefix("± ").replace(",", ".")) == pytest.approx(100 * margin, abs=0.051)
        gap = 100 * (price - black_scholes_price(**SETTINGS))
        assert float(printed_gap.replace(",", ".")) == pytest.approx(gap, abs=0.051)
    assert (tmp_path / "figures" / "etape_4_tirages.png").exists()


def test_the_chart_says_how_often_the_option_is_used(drawn):
    # Recalculé à part, sans tirage : l'option sert dans 55,96 % des cas, et rapporte alors 19,63 € en moyenne
    main()
    [axis] = drawn[0].axes
    texts = [text.get_text() for text in axis.texts]
    assert "44 % des tirages :\nl'option rapporte 0 €" in texts
    assert "56 % des tirages :\nl'option rapporte 19,63 € en moyenne" in texts
