"""Tests de l'étape 6, sur l'exemple calculé à la main à l'étape 3 : action et prix fixé à 100 €, un an, 5 %, 20 %.

La courbe en cloche a une hauteur de 0,3752 en d1 = 0,35. La copie du call emprunte 53,23 €.
  gamma = 0,3752 / (100 x 0,20) = 0,01876
  vega  = 100 x 0,3752 = 37,52 € pour une volatilité plus haute de 1, donc 0,38 € par point
  thêta = -0,01876 x 100² x 0,20² / 2 - 0,05 x 53,23 = -3,752 - 2,662 = -6,41 € par an
  rhô   = 53,23 € pour un taux plus haut de 1, donc 0,53 € par point
"""

from itertools import product

import numpy as np
import pytest

from test_charts import assert_texts_apart, assert_texts_off_the_drawing

from black_scholes import black_scholes_price
from charts import short
from greeks import DAYS, OPTION, draw, greeks, implied_volatility, main

SETTINGS = {"stock": 100, "strike": 100, "years": 1, "rate": 0.05, "volatility": 0.20}

# Des options proches ou loin du prix fixé, courtes ou longues, calmes ou agitées, avec un taux parfois négatif
CASES = [
    {"stock": 100, "strike": strike, "years": years, "rate": rate, "volatility": volatility}
    for strike, years, rate, volatility in product([80, 100, 125], [1 / 12, 0.25, 2], [-0.01, 0.05], [0.10, 0.40])
]


def test_the_greeks_match_the_example_done_by_hand():
    call = greeks(**SETTINGS)
    assert call.price == pytest.approx(10.45, abs=0.005)
    assert call.delta == pytest.approx(0.6368, abs=0.0001)
    assert call.gamma == pytest.approx(0.01876, abs=0.00001)
    assert call.vega == pytest.approx(37.52, abs=0.01)
    assert call.theta == pytest.approx(-6.41, abs=0.005)
    assert call.rho == pytest.approx(53.23, abs=0.005)


# Chaque grecque dit de combien le prix change quand un seul réglage bouge un peu. On le vérifie en le bougeant :
# un petit pas de chaque côté, puis la pente entre les deux prix. Le temps passe : la durée, elle, diminue.
SLOPES = {
    "delta": ("stock", 0.01, 1),
    "theta": ("years", 1e-5, -1),
    "vega": ("volatility", 1e-5, 1),
    "rho": ("rate", 1e-5, 1),
}


@pytest.mark.parametrize("kind", ["call", "put"])
@pytest.mark.parametrize("name", SLOPES)
def test_each_greek_is_the_slope_of_the_price(name, kind):
    setting, gap, way = SLOPES[name]
    for case in CASES:
        above, below = (
            black_scholes_price(**case | {setting: case[setting] + move}, kind=kind) for move in (gap, -gap)
        )
        slope = way * (above - below) / (2 * gap)
        assert getattr(greeks(**case, kind=kind), name) == pytest.approx(slope, rel=1e-5, abs=1e-5), case


@pytest.mark.parametrize("kind", ["call", "put"])
def test_gamma_is_the_slope_of_delta(kind):
    for case in CASES:
        above, below = (greeks(**case | {"stock": case["stock"] + move}, kind=kind).delta for move in (0.01, -0.01))
        assert greeks(**case, kind=kind).gamma == pytest.approx((above - below) / 0.02, rel=1e-5, abs=1e-7), case


def test_the_call_and_the_put_respect_their_parity():
    # Un call acheté et un put vendu obligent à acheter l'action au prix fixé : cela vaut l'action, moins ce prix
    for case in CASES:
        call, put = (greeks(**case, kind=kind) for kind in ("call", "put"))
        strike_today = case["strike"] * np.exp(-case["rate"] * case["years"])
        assert call.price - put.price == pytest.approx(case["stock"] - strike_today, abs=1e-10), case
        assert call.delta - put.delta == pytest.approx(1, abs=1e-12)
        assert call.theta - put.theta == pytest.approx(-case["rate"] * strike_today, abs=1e-10)
        assert (call.gamma, call.vega) == (put.gamma, put.vega)  # la volatilité aide autant l'un que l'autre


def test_time_costs_what_the_movements_bring_back():
    # Sur un tout petit pas, les mouvements habituels rapportent ce que le temps coûte, intérêts mis à part :
    # c'est pour cela qu'une option payée à son juste prix ne fait rien gagner en moyenne
    for case, kind in product(CASES, ["call", "put"]):
        option = greeks(**case, kind=kind)
        movements = option.gamma * case["stock"] ** 2 * case["volatility"] ** 2 / 2
        interest = case["rate"] * (option.price - option.delta * case["stock"])
        assert option.theta + movements == pytest.approx(interest, abs=1e-10), case


def test_many_options_at_once_are_the_same_as_one_by_one():
    stocks, volatilities = np.array([60, 100, 140]), np.array([0.10, 0.20, 0.40])
    together = greeks(**SETTINGS | {"stock": stocks, "volatility": volatilities})
    for place, change in enumerate(zip(stocks, volatilities)):
        apart = greeks(**SETTINGS | dict(zip(["stock", "volatility"], change)))
        assert [values[place] for values in together] == pytest.approx(list(apart), abs=1e-14)


@pytest.mark.parametrize("kind", ["call", "put"])
def test_the_implied_volatility_gives_back_the_one_used_for_the_price(kind):
    tried = 0
    for case in CASES:
        option = greeks(**case, kind=kind)
        if option.vega > 0.01:  # sinon le prix ne dépend presque pas de la volatilité : on ne peut pas la retrouver
            known = {name: value for name, value in case.items() if name != "volatility"}
            found = implied_volatility(option.price, **known, kind=kind)
            assert found == pytest.approx(case["volatility"], abs=1e-6), case
            tried += 1
    assert tried > 25  # presque tous les cas


def test_the_implied_volatility_of_a_published_example():
    # L'exemple de la calculatrice HP 12c Platinum : 4,76 $ avec une volatilité de 20 %
    assert implied_volatility(4.76, stock=42, strike=40, years=0.5, rate=0.10) == pytest.approx(0.20, abs=0.001)


@pytest.mark.parametrize(
    "kind, price, limits",
    [("call", 4.80, "4,88 et 100,00 €"), ("call", 100, "4,88 et 100,00 €"), ("put", 95.13, "0,00 et 95,12 €")],
)
def test_a_price_that_no_volatility_explains_gives_a_clear_message(kind, price, limits):
    with pytest.raises(ValueError, match=f"Aucune volatilité ne donne ce prix : il doit être entre {limits}"):
        implied_volatility(price, stock=100, strike=100, years=1, rate=0.05, kind=kind)


def test_the_program_prints_the_greeks_of_the_call_and_the_put(tmp_path, capsys):
    main()
    lines = [" ".join(line.split()) for line in capsys.readouterr().out.splitlines()]
    assert "Prix 4,61 € 3,37 €" in lines
    assert "Delta : actions de la copie 0,5695 -0,4305" in lines
    assert "Vega : un point de volatilité en plus 0,20 € 0,20 €" in lines
    assert "Call - put : 1,24 €. Action - prix fixé placé aujourd'hui : 1,24 €" in lines
    assert "Une option cotée 4,22 € suppose une volatilité de 18,0 %" in lines
    assert (tmp_path / "figures" / "etape_6_grecques.png").exists()


@pytest.mark.parametrize("kind", ["call", "put"])
def test_the_chart_works_for_any_option(kind, drawn):
    option = OPTION | {"stock": 37.3, "strike": 41, "years": 1.1}
    draw(**option, kind=kind)
    [figure] = drawn
    now = greeks(**option, kind=kind)
    values = [short(value) for value in (now.delta, now.gamma, now.theta / DAYS, now.vega / 100)]
    for axis, value in zip(figure.axes, values):
        curve, point = axis.lines[:2]
        assert np.interp(37.3, *curve.get_data()) == pytest.approx(point.get_ydata()[0])  # le point est sur la courbe
        [words] = axis.texts
        assert value in words.get_text()
    assert "41 €" in figure.axes[0].get_title(loc="left")
    assert "37,30 €" in figure.texts[0].get_text()
    assert_texts_apart(figure)
    assert_texts_off_the_drawing(figure)
