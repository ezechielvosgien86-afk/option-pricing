"""Tests de l'étape 2, sur des arbres calculés à la main.

Un seul pas, sans intérêts : l'action passe de 100 € à 120 € ou à 80 €. Le prix fixé est 100 €.
  L'option rapporte donc 20 € ou 0 €. On la copie avec une demi-action et 40 € empruntés :
  l'action monte  -> la copie vaut 60 - 40 = 20 €
  l'action baisse -> la copie vaut 40 - 40 =  0 €
  Aujourd'hui, la copie coûte 50 - 40 = 10 € : c'est le prix de l'option.

Deux pas, sans intérêts : une hausse multiplie le prix par 1,25, une baisse le divise par 1,25. Le prix fixé est 90 €.
  Le dernier jour, l'action vaut 156,25 €, 100 € ou 64 € : l'option rapporte 66,25 €, 10 € ou 0 €.
  Un pas plus tôt, à 125 € : 1 action et 90 € empruntés               -> 35 €
                   à  80 € : 0,278 action et 17,78 € empruntés        -> 4,44 €
  Aujourd'hui,     à 100 € : 0,679 action et 49,88 € empruntés        -> 18,02 €
"""

from math import log

import pytest

from tree import copy_option, main, tree_price


def test_the_copy_of_the_example_done_by_hand():
    assert copy_option(stock_up=120, stock_down=80, value_up=20, value_down=0) == (0.5, 40)


def test_the_copy_is_worth_the_option_whether_the_stock_rises_or_falls():
    # Avec 10 % d'intérêts, il faut rendre 1,10 € par euro emprunté
    shares, loan = copy_option(stock_up=120, stock_down=80, value_up=20, value_down=5, growth=1.10)
    assert shares * 120 - loan * 1.10 == pytest.approx(20)
    assert shares * 80 - loan * 1.10 == pytest.approx(5)


def test_a_tree_of_two_steps_done_by_hand():
    # Deux ans en deux pas : avec cette volatilité, une hausse multiplie bien le prix par 1,25 chaque année
    price = tree_price(stock=100, strike=90, years=2, rate=0, volatility=log(1.25), steps=2)
    assert price == pytest.approx(18.02, abs=0.005)


def test_interest_makes_the_right_to_buy_later_more_valuable():
    settings = {"stock": 100, "strike": 100, "years": 1, "volatility": 0.20, "steps": 50}
    assert tree_price(rate=-0.02, **settings) < tree_price(rate=0, **settings) < tree_price(rate=0.05, **settings)


def test_too_few_steps_are_refused():
    # Une action très calme : sur un seul pas, elle monte au mieux de 2 %, quand l'argent sans risque rapporte 5 %
    settings = {"stock": 100, "strike": 100, "years": 1, "rate": 0.05, "volatility": 0.02}
    with pytest.raises(ValueError, match="plus de pas"):
        tree_price(steps=1, **settings)
    assert tree_price(steps=100, **settings) > 0


def test_a_tree_without_steps_gives_a_clear_message():
    with pytest.raises(ValueError, match="steps doit être plus grand que 0"):
        tree_price(stock=100, strike=100, years=1, rate=0.05, volatility=0.20, steps=0)


def test_the_program_prints_the_example_and_saves_the_tree(tmp_path, capsys):
    main()
    text = " ".join(capsys.readouterr().out.split())
    assert "0,5 action et 40 € empruntés" in text
    assert "Prix de l'option : 10 €" in text
    # Ces prix ont été recalculés à part, en comptant tous les chemins possibles de l'arbre
    assert "1 12,16 € 3 11,04 € 10 10,25 € 100 10,43 € 1 000 10,45 €" in text
    assert (tmp_path / "figures" / "etape_2_arbre.png").exists()


def test_the_drawing_goes_from_today_to_the_last_day(drawn):
    main()
    [axis] = drawn[0].axes
    assert axis.get_title(loc="left") == "Un arbre de trois pas : l'option vaut 11,04 € aujourd'hui"
    assert [text.get_text() for text in axis.texts if text.xy == (0, 0)] == ["Action : 100,00 €", "Option : 11,04 €"]
    # Trois hausses de suite : 100 x exp(3 x 0,20 / racine de 3) = 141,40 €
    assert [text.get_text() for text in axis.texts if text.xy == (3, 3)] == ["Action : 141,40 €", "Option : 41,40 €"]
