"""Tests de l'étape 1, sur un exemple calculé à la main.

On a le droit d'acheter l'action à 100 €. Le dernier jour :
  l'action vaut 120 € -> on paie 100 € ce qui vaut 120 € : l'option rapporte 20 €
  l'action vaut 100 € -> on paie le même prix qu'en bourse : l'option rapporte 0 €
  l'action vaut  90 € -> on ne se sert pas de l'option : elle rapporte 0 €, et non -10 €
"""

import numpy as np
import pytest

from option import check, main, payoff


def test_above_the_strike_the_option_pays_the_gap():
    assert payoff(120, strike=100) == 20
    assert payoff(120, strike=110) == 10  # avec un prix fixé plus haut, l'écart est plus petit


def test_at_the_strike_the_option_pays_nothing():
    assert payoff(100, strike=100) == 0


def test_below_the_strike_the_option_is_not_used():
    assert payoff(90, strike=100) == 0


def test_several_prices_at_once():
    # Les étapes suivantes calculeront beaucoup de prix possibles d'un seul coup
    assert payoff(np.array([90, 100, 120]), strike=100).tolist() == [0, 0, 20]


def test_the_right_to_sell_pays_when_the_stock_falls():
    # Le droit de vendre à 100 € : à 90 €, on vend 100 € ce qui en vaut 90. À 120 €, on ne s'en sert pas.
    assert payoff(np.array([90, 100, 120]), strike=100, kind="put").tolist() == [10, 0, 0]


def test_an_unknown_kind_of_option_gives_a_clear_message():
    with pytest.raises(ValueError, match="kind doit être call ou put, et non vente"):
        payoff(100, strike=100, kind="vente")


@pytest.mark.parametrize("wrong", [0, -1, float("nan")])
def test_an_impossible_number_gives_a_clear_message(wrong):
    check(stock=100, years=0.5)  # des nombres possibles : rien à signaler
    with pytest.raises(ValueError, match="years doit être plus grand que 0"):
        check(stock=100, years=wrong)
    check(stock=np.array([90, 110]))
    with pytest.raises(ValueError, match="stock doit être plus grand que 0"):  # un seul mauvais nombre suffit
        check(stock=np.array([90, wrong]))


def test_the_program_prints_the_example_and_saves_the_chart(tmp_path, capsys):
    main()
    rows = [line.split() for line in capsys.readouterr().out.splitlines()]
    for row in (["90", "€", "0", "€"], ["100", "€", "0", "€"], ["120", "€", "20", "€"]):
        assert row in rows
    assert (tmp_path / "figures" / "etape_1_option.png").exists()


def test_the_chart_shows_the_same_numbers_as_the_table(drawn):
    main()
    [figure] = drawn
    [axis] = figure.axes
    points = axis.lines[0].get_xydata().tolist()
    for point in ([80, 0], [90, 0], [100, 0], [110, 10], [120, 20]):
        assert point in points
    texts = [text.get_text() for text in axis.texts]
    assert "Action à 90 € :\nl'option rapporte 0 €" in texts
    assert "Action à 120 € :\nl'option rapporte 20 €" in texts
