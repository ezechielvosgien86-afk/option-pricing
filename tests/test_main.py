"""Tests de l'étape 5 : le programme entier, et les trois prix comparés sur plusieurs réglages."""

from functools import partial

import numpy as np
import pytest

from black_scholes import black_scholes_price
from main import CHANGES, compare, show
from option import EXAMPLE
from simulation import simulated_price
from tree import tree_price

# Le prix de l'option pour chaque réglage. Ces nombres ont été recalculés à part, sans le code du projet :
# on additionne toutes les fins possibles de l'action, chacune comptée selon ses chances.
PRICES = {
    "L'exemple": 10.4506,
    "Durée de 3 mois": 4.6150,
    "Durée de 2 ans": 16.1268,
    "Volatilité de 10 %": 6.8050,
    "Volatilité de 40 %": 18.0230,
    "Prix fixé à 80 €": 24.5888,
    "Prix fixé à 120 €": 3.2475,
}


@pytest.fixture(scope="module")
def prices():
    return compare(CHANGES)


def test_the_three_ways_find_the_price_of_each_setting(prices):
    assert prices.index.tolist() == list(PRICES)
    assert prices["Formule"].to_dict() == pytest.approx(PRICES, abs=0.0001)
    assert prices["Arbre"].to_dict() == pytest.approx(PRICES, abs=0.01)  # à moins d'un centime
    # Le hasard dépasse la marge 1 fois sur 10 environ, mais presque jamais trois fois la marge
    assert (abs(prices["Tirages"] - prices["Formule"]) < 3 * prices["Marge"]).all()
    assert prices["Marge"].between(0.01, 0.06).all()


def test_the_three_ways_agree_on_unusual_settings():
    unusual = {
        "Sans intérêts": {"rate": 0},
        "Taux négatif": {"rate": -0.02},
        "Un jour": {"years": 1 / 365},
        "Dix ans": {"years": 10},
        "Presque sûre de servir": {"strike": 1},
        "Presque sans espoir": {"strike": 180},
    }
    prices = compare(unusual)
    assert (abs(prices["Arbre"] - prices["Formule"]) < 0.02).all()  # deux centimes, même sur dix ans
    assert (abs(prices["Tirages"] - prices["Formule"]) < 3 * prices["Marge"]).all()


def test_the_table_shows_prices_in_euros_and_gaps_in_cents(prices):
    row = prices.loc[["L'exemple"]].assign(Formule=10.4506, Arbre=10.4486, Tirages=10.4640, Marge=0.0242)
    assert show(row).loc["L'exemple"].to_dict() == {
        "Formule": "10,45 €",
        "Arbre": "10,45 €",
        "Tirages": "10,46 €",
        "Écart arbre": "-0,2",
        "Écart tirages": "+1,3",
        "Marge": "± 2,4",
    }


def test_the_program_runs_every_step_and_saves_five_images(program):
    steps = [line for line in program.lines if line.startswith("Étape")]
    assert [step[:7] for step in steps] == ["Étape 1", "Étape 2", "Étape 3", "Étape 4", "Étape 5"]
    names = ["etape_1_option", "etape_2_arbre", "etape_3_formule", "etape_4_tirages", "etape_5_comparaison"]
    assert program.images == [f"{name}.png" for name in names]


def test_the_program_sums_up_the_gaps(program, prices):
    gaps = 100 * abs(prices[["Arbre", "Tirages"]].sub(prices["Formule"], axis=0))
    tree, draws = (f"{gap:.1f}".replace(".", ",") for gap in gaps.max())
    line = f"Plus grand écart avec la formule, en centimes : {tree} pour l'arbre, {draws} pour les tirages"
    assert line in program.lines
    inside = (gaps["Tirages"] <= 100 * prices["Marge"]).sum()
    assert f"Écart des tirages plus petit que leur marge d'erreur : {inside} fois sur 7" in program.lines


def test_the_last_chart_ends_on_the_prices_of_the_table(program, prices):
    top, bottom = program.figures[-1].axes
    row = prices.loc["L'exemple"]
    assert top.lines[0].get_xydata()[[0, -1]] == pytest.approx(
        np.array([[1, tree_price(**EXAMPLE, steps=1)], [50, tree_price(**EXAMPLE, steps=50)]])
    )
    assert bottom.lines[0].get_xydata()[-1] == pytest.approx([1_000_000, row["Tirages"]])  # les mêmes tirages
    for axis in (top, bottom):
        assert axis.lines[1].get_ydata() == pytest.approx([row["Formule"]] * 2)


WAYS = {
    "arbre": partial(tree_price, steps=10),
    "formule": black_scholes_price,
    "tirages": partial(simulated_price, draws=10),
}


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("name", ["stock", "strike", "years", "volatility"])
@pytest.mark.parametrize("wrong", [0, -1, float("nan")])
def test_an_impossible_setting_gives_a_clear_message(way, name, wrong):
    with pytest.raises(ValueError, match=f"{name} doit être plus grand que 0"):
        WAYS[way](**EXAMPLE | {name: wrong})
