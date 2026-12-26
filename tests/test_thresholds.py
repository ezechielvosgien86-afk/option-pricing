"""Tests de l'étape 9 : trouver où le gain passe par zéro, et le rythme qui paie le mieux le risque."""

import numpy as np
import pandas as pd
import pytest

from entry import OPTION, TRADE, decide
from greeks import implied_volatility
from thresholds import (
    RHYTHM,
    best_rhythm,
    breakeven,
    factors,
    main,
    outcome,
    say_rhythm,
    sweep,
    threshold,
    where_it_wins,
)

FEW = {"draws": 4_000}  # moins de cours que le programme, pour des tests rapides


@pytest.mark.parametrize(
    "values, gains, expected",
    [
        ([0, 1, 2], [2, 1, -1], 1.5),  # entre 1 et 2, le gain passe de 1 à -1 : zéro est au milieu
        ([10, 20], [-1, 3], 12.5),  # le gain peut aussi monter
        ([0, 1, 2], [3, 0, -3], 1),
        ([0, 1, 2], [3, 2, 1], None),  # il reste positif : pas de seuil
        ([0, 1, 2], [-3, -2, -1], None),
        ([2, 1, 0], [-1, 1, 2], 1.5),  # l'ordre des essais ne compte pas
    ],
)
def test_the_breakeven_is_where_the_gain_crosses_zero(values, gains, expected):
    assert breakeven(values, gains) == (expected if expected is None else pytest.approx(expected))


def test_the_margin_of_a_threshold_comes_from_the_margin_of_the_gain():
    # Le gain baisse de 2 par unité, à 1 près : le seuil est donc connu à 0,5 près
    table = pd.DataFrame({"Gain": [4, 0, -4], "Marge": [1, 1, 1]}, index=[0, 2, 4])
    assert threshold("Emprunt", table) == (pytest.approx(2), pytest.approx(0.5))
    # Trop près du bord des essais, la marge n'est pas connue. Sans seuil, il n'y a rien à dire
    assert threshold("Emprunt", table.assign(Gain=[0.5, -3.5, -7.5])) == (pytest.approx(0.25), None)
    assert threshold("Emprunt", table.assign(Gain=[4, 3, 2])) == (None, None)
    # Le rythme se mesure selon la racine carrée du nombre de fois par jour : 4 -> 2 et 9 -> 3, donc 2,5² = 6,25
    table = pd.DataFrame({"Gain": [1, -1], "Marge": [0, 0]}, index=[4, 9])
    assert threshold(RHYTHM, table) == (pytest.approx(6.25), pytest.approx(0))


@pytest.mark.parametrize(
    "gains, side",
    [
        ([-1, 0, 1], "au-dessus"),
        ([1, 0, -1], "en dessous"),
        ([1, 2, 3], "dans tous les essais"),
        ([-1, -2, 0], "dans aucun essai"),
    ],
)
def test_we_know_on_which_side_of_the_threshold_the_strategy_wins(gains, side):
    assert where_it_wins(pd.DataFrame({"Gain": gains}, index=[1, 2, 3])) == side
    assert where_it_wins(pd.DataFrame({"Gain": gains[::-1]}, index=[3, 2, 1])) == side  # l'ordre ne compte pas


def test_each_factor_changes_one_setting_and_includes_todays_value():
    for name, factor in factors(TRADE).items():
        settings = {setting for change in factor.tries.values() for setting in change}
        assert len(settings) == 1, name
        assert any(value == pytest.approx(factor.now) for value in factor.tries), name
        assert outcome(**TRADE | FEW | factor.tries[factor.now]) == outcome(**TRADE | FEW), name


# Les coûts et la cote sont connus d'avance : le signal, sans aucun tirage, doit annoncer le même seuil
@pytest.mark.parametrize("name", ["Écart de volatilité", "Coût des actions", "Fourchette", "Emprunt"])
def test_what_is_known_in_advance_has_the_threshold_that_the_signal_announces(name):
    [(name, factor)] = [(full, factor) for full, factor in factors(TRADE).items() if full.startswith(name)]
    table = sweep(factor, **TRADE | FEW)
    announced = breakeven(table.index, table["Annoncé"])
    assert threshold(name, table)[0] == pytest.approx(announced, rel=0.12)
    lowest, highest = min(factor.tries), max(factor.tries)
    assert lowest < announced < highest
    for value, change in factor.tries.items():  # et sa décision change bien de camp à cet endroit
        if value != factor.now or abs(value - announced) > 0.01:
            wins = value > announced if name.startswith("Écart") else value < announced
            assert decide(**TRADE | change).enter == wins


def test_the_stock_must_move_almost_as_much_as_expected():
    # La théorie : l'action doit bouger assez pour que l'option ait valu sa cote et ses coûts
    [table] = [sweep(factor, **TRADE | FEW) for name, factor in factors(TRADE).items() if "réalisée" in name]
    decision = decide(**TRADE)
    known = {name: value for name, value in OPTION.items() if name != "volatility"}
    needed = implied_volatility(decision.quote + sum(decision.costs.values()), **known)
    assert threshold("Volatilité réalisée", table)[0] == pytest.approx(100 * needed, abs=0.25)
    assert table["Annoncé"].nunique() == 1  # le signal n'en sait rien


def test_rebalancing_too_often_eats_the_whole_gain():
    table = sweep(factors(TRADE)[RHYTHM], **TRADE | FEW)
    limit, _ = threshold(RHYTHM, table)
    assert 2 < limit < 4  # entre deux et quatre fois par jour
    assert limit == pytest.approx(breakeven(np.sqrt(table.index), table["Annoncé"]) ** 2, rel=0.12)
    assert table["Incertitude"].is_monotonic_decreasing  # de « jamais » à « quatre fois par jour »


def test_jumps_can_erase_the_gain_even_when_the_stock_moves_as_much_as_expected():
    calm, jumpy = (outcome(**TRADE | {"draws": 20_000, "jumps": jumps}) for jumps in (0, 3))
    assert calm["Gain"] - calm["Marge"] > 0 > jumpy["Gain"] + jumpy["Marge"]
    assert jumpy["Gagnants"] < 0.5 < calm["Gagnants"]  # perdre un peu presque toujours, gagner beaucoup rarement


def test_the_best_rhythm_pays_the_risk_best():
    table = pd.DataFrame({"Gain": [1, 4, 5], "Gain / incertitude": [1, 2, 1]}, index=[4, 1, 0.2])
    assert best_rhythm(table) == 1
    assert best_rhythm(table.assign(Gain=[-1, -2, -3])) is None  # si tout perd, aucun n'est bon
    assert best_rhythm(table.assign(**{"Gain / incertitude": np.nan})) is None


def test_the_gain_is_compared_to_its_uncertainty_unless_there_is_none():
    found = outcome(**TRADE | FEW)
    assert found["Gain / incertitude"] == found["Gain"] / found["Incertitude"]
    # Un droit de vendre à 50 € une action très calme ne rapporte jamais rien : la perte est toujours la même
    sure = {"kind": "put", "strike": 50, "volatility": 0.10, "quote_volatility": 0.50}
    lost = outcome(**TRADE | FEW | sure)
    assert lost["Gain"] < -0.01 and np.isnan(lost["Gain / incertitude"])


def test_a_rhythm_longer_than_the_life_of_the_option_means_never():
    rhythms = factors(TRADE | {"rhythm": 100})[RHYTHM]
    names = [say_rhythm(per_day, 63) for per_day in rhythms.tries]
    assert names.count("jamais") == 1 and say_rhythm(rhythms.now, 63) == "jamais"


def test_a_put_does_not_depend_on_the_borrowing_fee():
    put = TRADE | FEW | {"kind": "put"}
    [table] = [sweep(factor, **put) for name, factor in factors(put).items() if name.startswith("Emprunt")]
    assert table["Gain"].nunique() == 1


def test_other_settings_give_possible_values_to_try():
    # Une action très calme supporte peu de sauts : on n'en essaie jamais plus que sa volatilité ne le permet
    # Une durée de 75,6 jours ne tombe pas sur un quart de jour : on doit quand même pouvoir ne jamais refaire la copie
    calm = {"volatility": 0.06, "quote_volatility": 0.05}
    jumps = {"jumps": 5, "realized_volatility": 0.80}  # ces sauts seraient impossibles si l'action bougeait de 16 %
    others = [{"years": 1}, {"years": 0.3}, {"years": 0.02}, {"volatility": 0.60, "rhythm": 5}, {"jump_size": 2}]
    for change in [calm, jumps, *others]:
        trade = TRADE | change
        for name, factor in factors(trade).items():
            assert factor.now in factor.tries, name
            for tried in factor.tries.values():
                outcome(**trade | {"draws": 2} | tried)


@pytest.mark.parametrize(
    "per_day, words",
    [
        (4, "4 fois par jour"),
        (1, "tous les jours"),
        (0.5, "tous les 2 jours"),
        (2 / 3, "tous les 1,5 jours"),
        (1 / 63, "jamais"),
    ],
)
def test_a_rhythm_is_written_with_words(per_day, words):
    assert say_rhythm(per_day, 63) == words


def test_the_program_prints_the_thresholds_and_saves_the_charts(tmp_path, capsys):
    result = main(TRADE | FEW)
    assert result["Meilleur"] in result["Rythmes"].index
    assert set(result["Seuils"]) == set(factors(TRADE))
    text = capsys.readouterr().out
    lines = [" ".join(line.split()) for line in text.splitlines()]
    assert any(line.startswith("Meilleur rythme : ") for line in lines)
    for name in factors(TRADE):
        assert any(line.startswith(name) for line in lines), name
    assert (tmp_path / "figures" / "etape_9_seuils.png").exists()
    assert (tmp_path / "figures" / "etape_9_rythme.png").exists()
