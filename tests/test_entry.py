"""Tests de l'étape 7, sur l'exemple calculé à la main : l'option de trois mois du projet, cotée à 18 % de volatilité.

Sa copie coûte 4,61 € et l'option cote 4,22 € : l'écart est de 0,39 €. La copie a 0,5695 action, soit 56,95 €.
  Fourchette de l'option : on paie la moitié de 2 %, donc 1 % de 4,22 € -> 0,042 €
  Premières actions      : 0,05 % de 56,95 €                              -> 0,028 €
  Rebalancements         : en un jour, l'action bouge de 1,005 € en moyenne. Avec gamma = 0,0393, il faut changer
                           0,0395 action, donc 3,95 €, ce qui coûte 0,00198 €. Et cela 62 fois -> 0,122 €
  Dernières actions      : comme au départ                                -> 0,028 €
  Emprunt des actions    : 0,5 % par an de 56,95 €, pendant trois mois     -> 0,071 €
Il reste 0,393 - 0,293 = 0,10 €.
"""

import numpy as np
import pytest

from black_scholes import black_scholes_price
from entry import COSTS, OPTION, QUOTE_VOLATILITY, TRADE, decide, expected_costs, main, signal

QUOTE = black_scholes_price(**OPTION | {"volatility": 0.18})
FREE = {"stock_cost": 0, "option_spread": 0, "borrow": 0}


def test_the_example_matches_the_one_done_by_hand():
    assert (OPTION["years"], QUOTE_VOLATILITY) == (0.25, 0.18)
    decision = signal(**OPTION, quote=QUOTE, **COSTS)
    assert (decision.replication, decision.quote) == (pytest.approx(4.61, abs=0.005), pytest.approx(4.22, abs=0.005))
    assert decision.gap == pytest.approx(0.393, abs=0.0005)
    assert list(decision.costs) == [
        "Fourchette de l'option",
        "Premières actions",
        "Rebalancements",
        "Dernières actions",
        "Emprunt des actions",
    ]
    assert list(decision.costs.values()) == pytest.approx([0.042, 0.028, 0.122, 0.028, 0.071], abs=0.0006)
    assert decision.net == pytest.approx(0.100, abs=0.0006)
    assert decision.enter


@pytest.mark.parametrize("gap, enter", [(0.01, True), (0, False), (-0.01, False)])
def test_without_costs_we_enter_only_below_the_price_of_the_copy(gap, enter):
    fair = black_scholes_price(**OPTION)
    assert signal(**OPTION, quote=fair - gap, **FREE).enter == enter


def test_costs_alone_can_forbid_the_trade():
    assert signal(**OPTION, quote=QUOTE, **FREE).enter
    dear = signal(**OPTION, quote=QUOTE, **COSTS | {"stock_cost": 0.001})
    assert dear.gap > 0 > dear.net  # l'option est bien trop bon marché, mais refaire la copie coûte plus que l'écart
    assert not dear.enter


@pytest.mark.parametrize("cost", COSTS)
def test_each_cost_makes_the_trade_less_attractive(cost):
    normal, dearer = (signal(**OPTION, quote=QUOTE, **COSTS | {cost: factor * COSTS[cost]}) for factor in (1, 2))
    assert dearer.net < normal.net
    assert dearer.gap == normal.gap


def test_rebalancing_four_times_more_often_costs_about_twice_as_much():
    # Quatre fois plus d'achats et de ventes, mais chacun deux fois plus petit
    slow, fast = (
        expected_costs(**OPTION, quote=QUOTE, **COSTS, interval=days / 252)["Rebalancements"] for days in (1, 0.25)
    )
    assert fast == pytest.approx(2 * slow, rel=0.02)


def test_a_copy_that_is_never_remade_has_no_rebalancing_cost():
    assert expected_costs(**OPTION, quote=QUOTE, **COSTS, interval=0.25)["Rebalancements"] == 0


def test_a_put_needs_no_borrowed_shares():
    # Vendre la copie d'un put, c'est acheter des actions : rien à emprunter
    put = black_scholes_price(**OPTION | {"volatility": 0.18}, kind="put")
    decision = signal(**OPTION, quote=put, kind="put", **COSTS)
    assert decision.costs["Emprunt des actions"] == 0
    assert decision.gap == pytest.approx(0.393, abs=0.0005)  # par la parité, le même écart que pour le call
    assert decision.costs["Premières actions"] == pytest.approx(0.0005 * 43.05, abs=0.0001)  # 0,4305 action achetée


def test_many_options_at_once_are_the_same_as_one_by_one():
    volatilities, rates = np.array([0.10, 0.20, 0.40]), np.array([0.01, 0.05, 0.10])
    quotes = black_scholes_price(**OPTION | {"volatility": volatilities - 0.02, "rate": rates})
    together = signal(**OPTION | {"volatility": volatilities, "rate": rates}, quote=quotes, **COSTS)
    for place in range(3):
        settings = OPTION | {"volatility": volatilities[place], "rate": rates[place]}
        apart = signal(**settings, quote=quotes[place], **COSTS)
        assert (together.net[place], together.enter[place]) == (pytest.approx(apart.net), apart.enter)


def test_the_decision_can_be_read_from_all_the_settings_of_the_strategy():
    assert decide(**TRADE) == signal(**OPTION, quote=QUOTE, **COSTS)
    weekly = decide(**TRADE | {"rhythm": 5})  # refaire la copie une fois par semaine coûte moins cher
    assert weekly.costs["Rebalancements"] < decide(**TRADE).costs["Rebalancements"]
    # De combien l'action bougera vraiment, et ses sauts : le jour de l'entrée, personne ne le sait
    assert decide(**TRADE | {"realized_volatility": 0.10, "jumps": 2}) == decide(**TRADE)


@pytest.mark.parametrize("cost", COSTS)
def test_a_negative_cost_gives_a_clear_message(cost):
    with pytest.raises(ValueError, match=f"{cost} doit valoir 0 ou plus"):
        signal(**OPTION, quote=QUOTE, **COSTS | {cost: -0.01})


def test_the_program_prints_the_decision(capsys):
    main()
    lines = [" ".join(line.split()) for line in capsys.readouterr().out.splitlines()]
    assert "Écart 39,3" in lines
    assert "Coûts prévus 29,3" in lines
    assert "Il reste +10,0" in lines
    assert "Décision : on achète l'option et on vend sa copie." in lines


def test_the_program_can_also_decide_to_do_nothing(capsys):
    close = TRADE | {"quote_volatility": 0.195}  # l'option n'est presque pas moins chère que sa copie
    assert main(close) == decide(**close)
    assert "Décision : on ne fait rien." in capsys.readouterr().out
