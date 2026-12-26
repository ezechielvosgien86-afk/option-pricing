"""Tests de l'étape 8, sur un exemple d'un seul pas calculé à la main.

Action et prix fixé à 100 €, un an, sans intérêts, 20 % de volatilité. La table de la courbe en cloche donne 0,5398
pour 0,1 : la copie a 0,5398 action, et l'option vaut 100 x 0,5398 - 100 x 0,4602 = 7,97 €. Elle cote 7 €.
  Le premier jour, on paie 7 € et on vend 0,5398 action, donc 53,98 € : il reste 46,98 € en caisse.
  Si l'action finit à 120 € : l'option rapporte 20 €, et on rachète les actions 64,78 €. On garde 2,20 €.
  Si l'action finit à  80 € : l'option rapporte 0 €, et on rachète les actions 43,19 €. On garde 3,80 €.
"""

from math import exp, factorial

import numpy as np
import pytest

from black_scholes import black_scholes_price, copy_today
from charts import euros, number
from entry import COSTS, OPTION, TRADE, expected_costs, signal
from greeks import greeks
from paths import price_paths
from replication import PARTS, PER_DAY, first_day, follow, journal, main, prepare, replicate, trading_days

ONE_STEP = {"strike": 100, "years": 1, "rate": 0, "volatility": 0.20, "quote": 7}

SETTINGS = {name: value for name, value in OPTION.items() if name != "stock"}
FAIR = black_scholes_price(**OPTION)


def paths(steps=63, draws=4_000, **change):
    """Des cours sur trois mois, un point par jour de bourse. L'action bouge autant que prévu, sauf si on le change."""
    settings = {"stock": 100, "years": 0.25, "drift": 0.05, "volatility": 0.20}
    return price_paths(**settings | change, steps=steps, draws=draws)


def error(gains):
    """L'erreur que le hasard des tirages dépasse seulement une fois sur mille."""
    return 3.3 * gains.std() / np.sqrt(len(gains))


# --- L'exemple calculé à la main


def test_the_example_matches_the_one_done_by_hand():
    first, last = journal(np.array([[100, 120], [100, 80]]), **ONE_STEP)
    assert first.option == pytest.approx([7.97, 7.97], abs=0.005)
    assert first.shares == pytest.approx([-0.5398, -0.5398], abs=0.0001)
    assert first.cash == pytest.approx([46.98, 46.98], abs=0.005)
    assert (last.option.tolist(), last.shares.tolist()) == ([0, 0], [0, 0])
    assert last.cash == pytest.approx([2.20, 3.80], abs=0.02)


# --- Le sens de chaque jambe


@pytest.mark.parametrize("kind, way", [("call", 1), ("put", -1)])
def test_we_hold_the_option_and_owe_its_copy(kind, way):
    quote = black_scholes_price(**OPTION, kind=kind)
    *states, _ = journal(paths(draws=200), **SETTINGS, quote=quote - 0.40, kind=kind)
    for state in states:
        assert (state.held == 1).all() and (state.option >= 0).all()  # une option achetée, jamais vendue
        shares, loan = copy_today(state.stock, 100, 0.25 * (1 - state.date / 63), 0.05, 0.20, kind)
        # Vendre la copie d'un call : vendre ses actions, et prêter l'argent qu'elle emprunte. Pour un put, l'inverse
        assert (way * shares >= 0).all() and (way * loan >= 0).all()
        assert state.shares == pytest.approx(-shares, abs=1e-12)
        gain = sum(state.parts.values())
        assert state.cash == pytest.approx(loan + gain, abs=1e-9)  # en caisse : cet argent prêté, et le gain accumulé


@pytest.mark.parametrize("kind", ["call", "put"])
def test_the_position_does_not_care_where_the_stock_goes_next(kind):
    # Delta net : ce que gagne la position entière, option et actions, si l'action prend un tout petit peu de valeur
    prices = paths(draws=200)
    for state in list(journal(prices, **SETTINGS, quote=5, kind=kind, every=5))[:-1]:
        left = {"years": 0.25 * (1 - state.date / 63), "rate": 0.05, "volatility": 0.20, "strike": 100, "kind": kind}
        above, below = (black_scholes_price(state.stock + move, **left) for move in (0.001, -0.001))
        assert (above - below) / 0.002 + state.shares == pytest.approx(0, abs=1e-6)


def test_between_two_rebalancings_the_position_drifts_away_from_neutral():
    # Le contrôle précédent n'est pas gratuit : sans refaire la copie, le delta net s'éloigne vite de zéro
    prices = paths(draws=200)
    *states, _ = journal(prices, **SETTINGS, quote=5, every=5)
    drift = [greeks(prices[:, state.date], 100, 0.25 * (1 - state.date / 63), 0.05, 0.20).delta for state in states]
    assert abs(drift[1] + states[0].shares).mean() > 0.05


# --- Ce que la théorie annonce, sans aucun coût


@pytest.mark.parametrize("kind", ["call", "put"])
def test_an_option_bought_at_its_fair_price_earns_nothing_on_average(kind):
    quote = black_scholes_price(**OPTION, kind=kind)
    gains = replicate(paths(draws=20_000), **SETTINGS, quote=quote, kind=kind)["Total"]
    assert error(gains) < 0.015  # le test est précis : à peine plus d'un centime
    assert gains.mean() == pytest.approx(0, abs=error(gains))


def test_rebalancing_more_often_makes_the_result_less_uncertain():
    prices = paths(steps=252, draws=8_000)
    spreads = {every: replicate(prices, **SETTINGS, quote=FAIR, every=every)["Total"].std() for every in (84, 21, 4, 1)}
    assert list(spreads.values()) == sorted(spreads.values(), reverse=True)
    # La théorie (Derman et Kamal, 1999) : 0,886 x vega x volatilité, divisé par la racine du nombre de rebalancements
    for every, count in [(4, 63), (1, 252)]:
        expected = np.sqrt(np.pi / 4) * greeks(**OPTION).vega * 0.20 / np.sqrt(count)
        assert spreads[every] == pytest.approx(expected, rel=0.06)


def test_an_option_bought_too_cheap_earns_the_gap_with_its_interest():
    # Trois ans à 10 % : 1 € d'écart devient 1,35 €. On voit donc bien si les intérêts sont comptés
    long = OPTION | {"years": 3, "rate": 0.10}
    prices = price_paths(100, 3, 150, drift=0.10, volatility=0.20, draws=10_000)
    settings = {name: value for name, value in long.items() if name != "stock"}
    errors = []
    for draws in (100, 1_000, 10_000):  # plus on tire de cours, plus la moyenne se rapproche de sa cible
        gains = replicate(prices[:draws], **settings, quote=black_scholes_price(**long) - 1)["Total"]
        assert gains.mean() == pytest.approx(np.exp(0.30), abs=error(gains))
        errors.append(error(gains))
    assert errors == sorted(errors, reverse=True) and errors[-1] < 0.05


@pytest.mark.parametrize("drift", [-0.20, 0.30])
def test_it_does_not_matter_whether_the_stock_goes_up_or_down(drift):
    gains = replicate(paths(draws=10_000, drift=drift), **SETTINGS, quote=FAIR - 0.40)["Total"]
    assert gains.mean() == pytest.approx(0.40, abs=0.03)


@pytest.mark.parametrize("realized", [0.15, 0.25])
def test_the_gain_depends_on_how_much_the_stock_really_moves(realized):
    # En moyenne, la position rapporte ce que l'option valait vraiment, moins ce qu'on l'a payée
    gains = replicate(paths(draws=20_000, volatility=realized), **SETTINGS, quote=FAIR)["Total"]
    true_gap = black_scholes_price(**OPTION | {"volatility": realized}) - FAIR
    assert gains.mean() == pytest.approx(true_gap * np.exp(0.05 * 0.25), abs=error(gains))


def merton_price(jumps, size, volatility, terms=40):
    """Le prix d'un call quand l'action fait des sauts (Merton, 1976) : la moyenne des prix sans saut, avec 1 saut..."""
    calm = volatility**2 - jumps * (size**2 + size**4 / 4)
    years = OPTION["years"]
    return sum(
        exp(-jumps * years) * (jumps * years) ** count / factorial(count)
        * black_scholes_price(**OPTION | {"volatility": np.sqrt(calm + count * size**2 / years)})
        for count in range(terms)
    )


def test_with_jumps_the_gain_matches_the_formula_of_merton():
    # Même ampleur totale, mais trois sauts par an : l'option vaut moins que ne le croit la formule de Black-Scholes
    gap = merton_price(3, 0.10, 0.20) - FAIR
    assert gap < -0.30
    gains = replicate(paths(draws=20_000, jumps=3), **SETTINGS, quote=FAIR)["Total"]
    assert gains.mean() == pytest.approx(gap * np.exp(0.05 * 0.25), abs=error(gains))


# --- Le gain découpé en morceaux


def moving_volatility(prices, center=0.20):
    """Une volatilité prévue qui change chaque jour, au hasard."""
    return center + 0.03 * np.random.default_rng(1).standard_normal(prices.shape)


@pytest.mark.parametrize("kind", ["call", "put"])
@pytest.mark.parametrize("every", [1, 4, 10, 63, 100])
@pytest.mark.parametrize("jumps", [0, 2])
def test_the_parts_add_up_to_the_gain(kind, every, jumps):
    # Le total vient de la caisse, et les morceaux viennent des grecques : deux calculs séparés
    prices = paths(draws=300, jumps=jumps)
    scenarios = {
        "simple": {},
        "coûts": COSTS,
        "volatilité revue": COSTS | {"volatility": moving_volatility(prices)},
        "sortie": COSTS | {"market_volatility": np.linspace(0.18, 0.21, 64)},
    }
    for name, change in scenarios.items():
        table = replicate(prices, **SETTINGS | change, quote=4, kind=kind, every=every)
        assert list(table) == [*PARTS, "Total"]
        assert table[PARTS].sum(axis=1).to_numpy() == pytest.approx(table["Total"].to_numpy(), abs=1e-9), name


def test_each_part_has_the_expected_sign():
    table = replicate(paths(draws=2_000), **SETTINGS, quote=FAIR - 0.40, **COSTS)
    assert table["Écart initial"].to_numpy() == pytest.approx(0.40)
    assert (table["Gamma"] >= 0).all()  # tout mouvement rapporte, vers le haut comme vers le bas
    assert (table["Thêta"] < 0).all()  # le temps coûte chaque jour
    assert (table["Coûts"] < 0).all()
    assert (table["Vega"] == 0).all()  # la volatilité prévue ne change pas
    assert table["Financement"].mean() > 0  # l'argent des actions vendues rapporte des intérêts


def test_what_the_greeks_do_not_explain_stays_small_and_shrinks():
    prices = paths(steps=252, draws=2_000)
    rests = [abs(replicate(prices, **SETTINGS, quote=FAIR, every=every)["Résidu"]).mean() for every in (84, 21, 4, 1)]
    assert rests == sorted(rests, reverse=True)
    assert rests[-1] < 0.05  # avec quatre rebalancements par jour, contre plus de 2 € de gamma


def test_a_single_copy_counts_the_greeks_of_the_first_day_until_the_end():
    # Une seule copie en trois mois : le gamma du premier jour pour tout le mouvement, son thêta pour toute la durée
    table = replicate(np.array([[100.0, 97, 106]]), **SETTINGS, quote=FAIR, every=2)
    first = greeks(**OPTION)
    assert table["Gamma"].tolist() == pytest.approx([first.gamma * 6**2 / 2])
    assert table["Thêta"].tolist() == pytest.approx([first.theta * 0.25])


def test_vega_counts_a_change_in_the_expected_volatility():
    # On prévoit 20 %, puis 25 % dès le lendemain : l'option vaut tout de suite environ 5 points de vega de plus
    prices = np.full((1, 64), 100.0)
    volatility = np.where(np.arange(64) == 0, 0.20, 0.25)
    states = list(journal(prices, **SETTINGS | {"volatility": volatility}, quote=FAIR))
    assert states[1].parts["Vega"] == pytest.approx([0.05 * greeks(**OPTION).vega])


# --- Les coûts


@pytest.mark.parametrize("kind", ["call", "put"])
@pytest.mark.parametrize("every", [1, 5, 21])
def test_the_costs_paid_are_close_to_the_costs_expected(kind, every):
    quote = black_scholes_price(**OPTION | {"volatility": 0.18}, kind=kind)
    free, dear = (
        replicate(paths(draws=10_000), **SETTINGS, quote=quote, kind=kind, every=every, **costs)["Total"].mean()
        for costs in ({}, COSTS)
    )
    expected = expected_costs(**OPTION, quote=quote, kind=kind, interval=every / 252, **COSTS)
    assert free - dear == pytest.approx(sum(expected.values()) * np.exp(0.05 * 0.25), rel=0.06)


def test_borrowing_shares_only_costs_when_we_sell_some():
    for kind, costs_more in [("call", True), ("put", False)]:
        without, with_fee = (
            replicate(paths(draws=50), **SETTINGS, quote=4, kind=kind, borrow=borrow) for borrow in (0, 0.05)
        )
        assert (with_fee["Financement"] < without["Financement"]).all() == costs_more
        assert (with_fee["Total"] < without["Total"]).all() == costs_more
        assert (with_fee["Coûts"] == without["Coûts"]).all()  # ce coût est rangé avec le financement


# --- La sortie avant la fin


def test_we_never_leave_early_while_the_option_stays_too_cheap():
    prices = paths(draws=200)
    *states, _ = journal(prices, **SETTINGS, quote=4, market_volatility=0.18)
    for before, after in zip(states, states[1:]):
        for path in np.flatnonzero(before.held > after.held):  # seule exception : une option qui n'a plus aucun écart
            left = 0.25 * (1 - after.date / 63)
            known = {"stock": prices[path, after.date], "strike": 100, "years": left, "rate": 0.05}
            fair, market = (black_scholes_price(**known, volatility=volatility) for volatility in (0.20, 0.18))
            assert fair - market < 1e-12
    assert states[40].held.mean() == 1


def test_we_leave_once_the_quote_has_caught_up():
    # La cote rattrape son retard au 10e jour. Vendre rapporte alors autant que garder, sans les coûts à venir
    market = np.where(np.arange(64) < 10, 0.18, 0.20)
    states = list(journal(paths(draws=200), **SETTINGS, quote=FAIR - 0.39, market_volatility=market))
    assert (states[9].held == 1).all()
    for state in states[10:]:
        assert (state.held == 0).all() and (state.shares == 0).all() and (state.option == 0).all()
    # L'argent reste ensuite placé jusqu'à la fin : il ne bouge plus que de ses intérêts
    assert states[-1].cash == pytest.approx(states[10].cash * np.exp(0.05 * 0.25 * 53 / 63))


def test_leaving_costs_half_of_the_spread_and_the_last_shares():
    market = np.where(np.arange(64) < 10, 0.18, 0.22)  # la cote dépasse même le juste prix : on sort sans hésiter
    costs = {"stock_cost": 0.001, "option_spread": 0.04}
    prices = paths(draws=200)
    before, after = list(journal(prices, **SETTINGS, quote=4, market_volatility=market, **costs))[9:11]
    left = after.held == 0
    assert 0.8 < left.mean() < 1  # presque toutes. Pour les options les plus chères, la fourchette coûte trop
    middle = black_scholes_price(prices[:, 10], 100, 0.25 * 53 / 63, 0.05, 0.22)
    grown = before.cash * np.exp(0.05 * 0.25 / 63)
    expected = grown + middle * 0.98 + before.shares * prices[:, 10] - 0.001 * abs(before.shares) * prices[:, 10]
    assert after.cash[left] == pytest.approx(expected[left])


# --- Aucun coup d'œil au futur


def test_changing_the_future_changes_no_past_decision():
    prices = paths(draws=300)
    settings = SETTINGS | COSTS | {"quote": 4}
    volatility, market = moving_volatility(prices), 0.19 + 0.02 * np.random.default_rng(2).random(prices.shape)
    for day in (0, 7, 30, 62):
        others = [table.copy() for table in (prices, volatility, market)]
        for table in others:
            table[:, day + 1 :] *= np.random.default_rng(3).uniform(0.5, 2, table[:, day + 1 :].shape)
        one, other = (
            [state for state in journal(p, **settings | {"volatility": v}, market_volatility=m) if state.date <= day]
            for p, v, m in ((prices, volatility, market), others)
        )
        assert len(one) == day + 1
        for state, twin in zip(one, other):
            for name in ("held", "shares", "cash", "option"):
                assert (getattr(state, name) == getattr(twin, name)).all(), (day, state.date, name)


# --- Les cas limites


def test_the_last_interval_can_be_shorter():
    dates = [state.date for state in journal(paths(draws=2), **SETTINGS, quote=4, every=10)]
    assert dates == [0, 10, 20, 30, 40, 50, 60, 63]


def test_a_copy_can_be_made_once_and_never_again():
    prices = paths(draws=100)
    first, last = journal(prices, **SETTINGS, quote=FAIR, every=1_000)
    assert (first.date, last.date) == (0, 63)
    cash = (greeks(**OPTION).delta * 100 - FAIR) * np.exp(0.05 * 0.25)
    bought_back = greeks(**OPTION).delta * prices[:, -1]
    assert last.cash == pytest.approx(cash + np.maximum(prices[:, -1] - 100, 0) - bought_back)


@pytest.mark.parametrize("years, days", [(0.25, 63), (0.3, 75.5), (0.02, 5), (0.0079, 2)])
def test_a_life_is_counted_in_quarters_of_a_day(years, days):
    assert trading_days(years) == days
    prices, _ = prepare(**TRADE | {"years": years, "draws": 2})
    assert prices.shape == (2, days * PER_DAY + 1)


def test_an_option_lives_at_least_two_days():
    # Un seul jour ne suffit pas pour mesurer de combien l'action a bougé
    with pytest.raises(ValueError, match="years doit durer au moins 2 jours de bourse, soit 0.0079, et non 0.004"):
        trading_days(0.004)


@pytest.mark.parametrize("every", [0, -1, 1.5])
def test_an_impossible_rhythm_gives_a_clear_message(every):
    with pytest.raises(ValueError, match="every doit être un nombre entier de dates, à partir de 1"):
        replicate(paths(draws=2), **SETTINGS, quote=4, every=every)


def test_the_signal_and_the_simulation_agree_on_what_pays():
    # Le signal décide avant, avec des coûts prévus. La simulation dit après ce qu'il en était en moyenne.
    prices = paths(draws=10_000)
    for quote_volatility in (0.18, 0.19):
        quote = black_scholes_price(**OPTION | {"volatility": quote_volatility})
        for stock_cost in (0, 0.0003, 0.0012):
            costs = COSTS | {"stock_cost": stock_cost}
            decision = signal(**OPTION, quote=quote, **costs)
            gains = replicate(prices, **SETTINGS, quote=quote, **costs)["Total"]
            assert abs(gains.mean()) > error(gains)  # un cas net, d'un côté ou de l'autre
            assert decision.enter == (gains.mean() > 0)


def test_the_program_prints_the_parts_and_saves_the_chart(tmp_path, capsys):
    main()
    lines = [" ".join(line.split()) for line in capsys.readouterr().out.splitlines()]
    assert "Écart initial +39,3" in lines
    assert "Vega 0,0" in lines
    assert any(line.startswith("Gain net moyen") for line in lines)
    assert any(line.startswith("Si la cote rattrapait la moitié de son retard tous les 10 jours") for line in lines)
    assert (tmp_path / "figures" / "etape_8_gain.png").exists()


def test_the_program_gives_the_same_gain_as_the_engine(drawn):
    trade = TRADE | {"kind": "put", "rhythm": 5, "draws": 500}
    result = main(trade)
    prices, settings = prepare(**trade)
    table = replicate(prices, **settings)
    assert result["Gain"] == pytest.approx(table["Total"].mean())
    assert result["Morceaux"] == pytest.approx(table[PARTS].mean().to_dict())
    assert result["Gagnants"] == (table["Total"] > 0).mean()
    [band] = drawn[-1].axes[1].collections  # le dernier jour, la bande contient 9 cas sur 10
    last_day = [height for day, height in band.get_paths()[0].vertices if day == 63]
    assert (min(last_day), max(last_day)) == pytest.approx(tuple(100 * table["Total"].quantile([0.05, 0.95])))


def test_the_quote_makes_up_half_of_its_delay_each_time():
    _, settings = prepare(**TRADE | {"draws": 2, "catch_up": 10})
    each_day = settings["market_volatility"][::PER_DAY]
    assert each_day[[0, 10, 20]] == pytest.approx([0.18, 0.19, 0.195])  # la cote part de 18 % et va vers 20 %


def test_we_leave_earlier_when_the_quote_catches_up_faster():
    slow, fast = (follow(**TRADE | {"draws": 500, "catch_up": days}).kept.mean() for days in (20, 5))
    assert fast < slow < 63
    assert (follow(**TRADE | {"draws": 500}).kept == 63).all()  # sans rattrapage, on garde l'option jusqu'au bout


@pytest.mark.parametrize("kind", ["call", "put"])
def test_the_first_day_is_told_with_words(kind):
    # On vend la copie : des actions vendues pour un call, des actions achetées pour un put. Coûts compris
    trade = TRADE | {"kind": kind}
    shares, _ = copy_today(**OPTION, kind=kind)
    quote = black_scholes_price(**OPTION | {"volatility": 0.18}, kind=kind)
    cash = shares * 100 - 0.0005 * abs(shares) * 100 - quote * 1.01
    text = first_day(follow(**trade | {"draws": 2}).start)
    if kind == "call":
        assert text == (
            f"On achète l'option et on vend {number(shares, 4)} action. Il reste {euros(cash, 2)} en caisse, qui "
            "rapportent des intérêts."
        )
    else:
        assert text == (
            f"On achète l'option et {number(-shares, 4)} action. Il manque {euros(-cash, 2)}, que l'on emprunte."
        )
