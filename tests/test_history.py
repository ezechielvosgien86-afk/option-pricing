"""Tests de l'étape 10, sur des rendements fabriqués : aucun test n'a besoin des vraies données."""

import re

import numpy as np
import pandas as pd
import pytest

from black_scholes import black_scholes_price
from entry import TRADE, signal
from history import (
    DATA,
    WINDOWS,
    backtest,
    choose_window,
    forecast_errors,
    gap_needed,
    known_volatility,
    load_market,
    main,
    margin_in_groups,
    options,
    other_forecasts,
    other_strikes,
    summary,
)
from replication import replicate
from simulation import mean_and_margin


def market(years=(1970, 1982), volatility=0.20, cash=0.0002, seed=1):
    """Des rendements quotidiens inventés, dans la même forme que ceux du projet 1."""
    days = pd.bdate_range(f"{years[0]}-01-01", f"{years[1]}-12-31", name="date")
    luck = np.random.default_rng(seed).standard_normal(len(days))
    return pd.DataFrame({"market": 0.0003 + volatility / 252**0.5 * luck, "cash": cash}, index=days)


@pytest.fixture(scope="module")
def returns():
    return market()


# --- Les données


def test_the_returns_are_read_back(tmp_path, returns):
    file = tmp_path / "market.csv"
    returns.to_csv(file)
    pd.testing.assert_frame_equal(load_market(file), returns, check_freq=False)


@pytest.mark.parametrize("name", ["rien.csv", "."])  # aucun fichier, ou un dossier
def test_a_missing_file_says_where_it_comes_from(tmp_path, name):
    with pytest.raises(FileNotFoundError, match="Lance d'abord le projet 1"):
        load_market(tmp_path / name)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "date,market,cash\n",
        "date,price\n2020-01-01,3\n",
        "date,market,cash\n2020-01-02,0.01,\n",  # un trou
        "date,market,cash\n2020-01-02,beaucoup,0.0001\n",
        "date,market,cash\n2020-01-02,inf,0.0001\n",
        "date,market,cash\n2020-01-02,0.01,0.0001\n2020-01-xx,0.01,0.0001\n",  # une date abîmée
        "date,market,cash\n2020-01-03,0.01,0.0001\n2020-01-02,0.01,0.0001\n",  # dans le désordre
    ],
)
def test_a_damaged_file_gives_a_clear_message(tmp_path, text):
    file = tmp_path / "market.csv"
    file.write_text(text)
    with pytest.raises(ValueError, match="n'a pas la forme attendue"):
        load_market(file)


@pytest.mark.parametrize(
    "span, years, days", [((1970, 1975), 0.25, 63), ((1976, 1982), 0.25, 63), ((1970, 1982), 6, 1512)]
)
def test_each_half_must_hold_at_least_one_option(tmp_path, span, years, days):
    file = tmp_path / "market.csv"
    market(span).to_csv(file)
    with pytest.raises(ValueError, match=f"une option de {days} jours doit tenir avant 1976, et une autre après"):
        load_market(file, years)


# --- Ce que l'on sait le jour de l'achat


def test_the_known_volatility_matches_an_example_done_by_hand():
    # Des jours à +1 % et -1 % : l'ampleur habituelle est de 1 % par jour, donc 15,9 % par an (racine de 252)
    returns = pd.Series([0.01, -0.01] * 50)
    assert known_volatility(returns, 50).iloc[-1] == pytest.approx(0.01 * 252**0.5, rel=0.02)
    assert known_volatility(returns, 50).isna().sum() == 49  # il faut d'abord assez de jours


def test_the_options_follow_each_other_without_overlap(returns):
    first, second = (options(returns, 21, 63, part) for part in ("first", "second"))
    assert first.dates[0] == returns.index[max(WINDOWS) - 1]  # même départ, quelle que soit la fenêtre essayée
    assert second.dates[0] == returns.index[returns.index >= "1976"][0]
    for part in (first, second):
        places = returns.index.get_indexer(part.dates)
        assert (np.diff(places) == 63).all()  # la suivante est achetée le jour où la précédente se termine
        assert part.prices.shape == part.volatility.shape == (len(places), 64)
        assert (part.prices[:, 0] == 100).all()
    # Aucune option de la première moitié ne déborde sur la seconde
    assert returns.index[returns.index.get_loc(first.dates[-1]) + 63] < pd.Timestamp("1976-01-01")


def test_each_option_follows_the_market_from_its_first_day(returns):
    part = options(returns, 21, 63, "second")
    place = returns.index.get_loc(part.dates[3])
    moves = returns["market"].iloc[place + 1 : place + 64]  # le rendement du jour de l'achat est déjà passé
    assert part.prices[3, 1:] == pytest.approx(100 * (1 + moves).cumprod().to_numpy())
    assert part.rate[3] == pytest.approx(252 * np.log(1.0002))
    assert part.volatility[3, 0] == pytest.approx(returns["market"].iloc[place - 20 : place + 1].std() * 252**0.5)
    assert part.volatility[3, 5] == pytest.approx(returns["market"].iloc[place - 15 : place + 6].std() * 252**0.5)
    assert part.realized[3] == pytest.approx(moves.std() * 252**0.5)


# --- Aucun coup d'œil au futur


def test_the_future_changes_no_past_decision(returns):
    trade = TRADE | {"rhythm": 1}
    before = backtest(returns, 21, "second", **trade)
    day = before.index[10]  # tout change à partir du lendemain de ce jour
    changed = returns.copy()
    changed.loc[changed.index > day, "market"] *= -3
    changed.loc[changed.index > day, "cash"] *= 5
    after = backtest(changed, 21, "second", **trade)
    decisions = ["Cote", "Prévue", "Annoncé", "Entrée"]
    pd.testing.assert_frame_equal(before[decisions].iloc[:11], after[decisions].iloc[:11])
    pd.testing.assert_frame_equal(before.iloc[:10], after.iloc[:10])  # les options déjà terminées ce jour-là
    assert (before["Total"].iloc[10:] != after["Total"].iloc[10:]).all()  # la suite, elle, est bien différente


def test_the_window_is_chosen_without_the_second_half(returns):
    changed = returns.copy()
    changed.loc["1976":, "market"] *= np.random.default_rng(5).uniform(0, 9, len(changed.loc["1976":]))
    pd.testing.assert_series_equal(forecast_errors(returns, 63), forecast_errors(changed, 63))
    assert choose_window(returns, 63) == choose_window(changed, 63)


# --- Le choix de la fenêtre


def test_a_steady_market_is_best_forecast_with_a_long_past():
    assert choose_window(market((1930, 1975)), 63) == 252


def test_a_market_that_changes_often_is_best_forecast_with_a_short_past():
    returns = market((1930, 1975), volatility=0.10)
    returns.loc[(np.arange(len(returns)) // 400) % 2 == 1, "market"] *= 5  # calme, puis agité, puis calme...
    assert choose_window(returns, 63) == 21


# --- La stratégie


def test_one_option_gives_the_same_gain_as_the_engine(returns):
    table = backtest(returns, 63, "second", **TRADE | {"rhythm": 2})
    part = options(returns, 63, 63, "second")
    volatility = part.volatility[4, 0]
    known = {"strike": 100, "years": 0.25, "rate": part.rate[4]}
    quote = black_scholes_price(100, **known, volatility=volatility - 0.02)
    costs = {name: TRADE[name] for name in ("stock_cost", "option_spread", "borrow")}
    alone = replicate(part.prices[4:5], **known, volatility=part.volatility[4:5], quote=quote, every=2, **costs)
    assert table["Total"].iloc[4] == pytest.approx(alone["Total"].iloc[0])
    assert table["Cote"].iloc[4] == pytest.approx(quote)
    decision = signal(quote, stock=100, **known, volatility=volatility, interval=2 / 252, **costs)
    assert table["Annoncé"].iloc[4] == pytest.approx(decision.net * np.exp(0.25 * part.rate[4]))
    assert table["Entrée"].iloc[4] == decision.enter


def test_on_a_market_that_moves_as_expected_we_find_the_announced_gain_again():
    returns = market((1960, 2025))
    table = backtest(returns, 252, "second", **TRADE)
    result = summary(table)
    assert result["Options"] == len(table) == 207
    assert result["Gain"] == pytest.approx(result["Annoncé"], abs=2 * result["Marge"])
    assert result["Marge"] < 0.10


def test_the_gap_needed_brings_the_mean_gain_back_to_zero():
    returns = market((1960, 2025))
    gap, margin = gap_needed(returns, 252, "second", **TRADE)
    assert 0 < margin < 0.5
    assert gap == pytest.approx(1.5, abs=2 * margin)  # sur un marché régulier, le seuil de la simulation
    table = backtest(returns, 252, "second", **TRADE | {"quote_volatility": 0.20 - gap / 100})
    assert table["Total"].mean() == pytest.approx(0, abs=0.01)


def test_the_summary_only_counts_the_options_we_bought():
    table = pd.DataFrame({"Total": [1.0, -2.0, 4.0, 9.0], "Entrée": [True, True, True, False], "Annoncé": [1, 1, 4, 5]})
    result = summary(table)
    assert (result["Options"], result["Gain"], result["Annoncé"]) == (3, 1, 2)
    assert result["Gagnants"] == pytest.approx(2 / 3)
    assert result["Incertitude"] == pytest.approx(3)  # l'écart-type de 1, -2 et 4
    assert result["Marge"] == pytest.approx(1.645 * 3 / 3**0.5)
    nothing = summary(table.assign(Entrée=False))  # le signal peut toujours dire non
    assert nothing["Options"] == 0 and np.isnan(nothing["Gain"])


def test_losses_in_a_row_widen_the_margin():
    # Quatre options de suite donnent le même gain : 40 options n'en disent alors pas plus que 10
    gains = np.repeat(np.random.default_rng(3).standard_normal(10), 4)
    assert margin_in_groups(gains, 1) == pytest.approx(mean_and_margin(gains)[1])
    assert margin_in_groups(gains, 4) == pytest.approx(mean_and_margin(gains[::4])[1])
    assert margin_in_groups(np.append(9, gains), 4) == margin_in_groups(gains, 4)  # le début incomplet est mis de côté
    # À la main : les groupes (0, 2) et (10, 20) comptent pour leurs moyennes, 1 et 15
    assert margin_in_groups([0, 2, 10, 20], 2) == pytest.approx(mean_and_margin(np.array([1, 15]))[1])


def test_the_quote_can_come_from_another_forecast_than_ours(returns):
    ours, other = (backtest(returns, 21, "second", quoted_from=window, **TRADE) for window in (21, 252))
    pd.testing.assert_frame_equal(ours, backtest(returns, 21, "second", **TRADE))
    pd.testing.assert_series_equal(other["Cote"], backtest(returns, 252, "second", **TRADE)["Cote"])
    pd.testing.assert_series_equal(other["Prévue"], ours["Prévue"])


def test_a_better_forecast_than_the_quote_sorts_good_options_from_bad_ones():
    # Le marché passe un an au calme, puis un an agité. Une cote qui suit la moyenne d'un an est toujours en retard
    returns = market((1930, 2000), volatility=0.10)
    returns.loc[(np.arange(len(returns)) // 252) % 2 == 1, "market"] *= 3
    table = other_forecasts(returns, 252, "second", **TRADE)
    assert list(table.index) == [21, 63, 126]
    row = table.loc[21]
    assert 0 < row["Options"] < row["Sur"]
    assert row["Gain"] - row["Marge"] > 0 > row["Refusées"]
    alone = backtest(returns, 21, "second", quoted_from=252, **TRADE)
    assert row["Gain"] == alone.loc[alone["Entrée"], "Total"].mean()
    assert row["Refusées"] == alone.loc[~alone["Entrée"], "Total"].mean()


def test_the_table_of_strikes_changes_nothing_but_the_strike(returns):
    table = other_strikes(returns, 252, "second", **TRADE)
    assert list(table["Prix fixé"]) == [90, 95, 100, 105, 110]
    assert list(table["Droit"]) == ["put", "put", "call", "call", "call"]
    for row in table.to_dict("records"):
        change = {"strike": row.pop("Prix fixé"), "kind": row.pop("Droit")}
        assert row == summary(backtest(returns, 252, "second", **TRADE | change))


def test_a_market_that_moves_more_when_it_falls_favours_low_strikes():
    # Trois fois plus d'agitation quand l'action est sous sa moyenne des 21 derniers jours. La cote n'en sait rien
    calm = market((1930, 2000), volatility=0.10)
    prices = [100.0] * 21
    for change in calm["market"]:
        prices.append(prices[-1] * (1 + change * (3 if prices[-1] < np.mean(prices[-21:]) else 1)))
    falls = calm.assign(market=np.diff(prices[20:]) / prices[20:-1])
    gains = other_strikes(falls, 252, "second", **TRADE).set_index("Prix fixé")["Gain"]
    assert gains[95] > gains[100] > gains[105]


def test_the_quote_keeps_a_little_volatility_even_with_a_huge_gap(returns):
    table = backtest(returns, 252, "second", **TRADE | {"quote_volatility": 0.0001})
    assert (table["Cote"] > 0).all() and table["Entrée"].all()


def test_the_program_prints_the_result_and_saves_the_chart(tmp_path, capsys):
    returns = market((1960, 2000))
    trade = TRADE | {"rhythm": 2}
    result = main(trade, returns)
    pd.testing.assert_frame_equal(result["Options"], backtest(returns, result["Fenêtre"], "second", **trade))
    assert result["Rythmes"].loc[2, "Gain"] == result["Résultat"]["Gain"]
    lines = [" ".join(line.split()) for line in capsys.readouterr().out.splitlines()]
    assert any(line.startswith("Fenêtre choisie : ") for line in lines)
    assert any(line.startswith("Gain net moyen : ") for line in lines)
    assert (tmp_path / "figures" / "etape_10_vrais_cours.png").exists()


def test_when_there_is_nothing_to_measure_the_program_never_writes_nan(capsys):
    # Une seule année : quatre options, donc un seul groupe d'un an. Et le signal ne refuse jamais rien
    result = main(TRADE | {"quote_volatility": 0.15}, market((1960, 1976)))
    assert (result["Fenêtre"], len(result["Options"])) == (252, 4)
    text = capsys.readouterr().out
    assert not re.search(r"\bnan\b|± –", text)
    assert np.isnan(result["Marge groupée"])


@pytest.mark.skipif(not DATA.exists(), reason="les données du projet 1 ne sont pas sur cet ordinateur")
def test_the_real_data_cover_the_two_halves_of_the_century():
    returns = load_market()
    assert (returns.index[0].year, returns.index[-1].year) == (1926, 2025)
    assert len(options(returns, 252, 63, "second").dates) == 200
