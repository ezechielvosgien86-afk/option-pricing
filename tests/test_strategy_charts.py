"""Tests des graphiques de la stratégie : ce qui est dessiné correspond aux nombres donnés, tapés à la main."""

import numpy as np
import pandas as pd
import pytest
from matplotlib.colors import to_hex
from test_charts import assert_marks_differ, assert_texts_apart, assert_texts_off_the_drawing

from charts import BLUE, ORANGE, PALE_GREY, short
from greeks import OPTION, draw
from strategy_charts import plot_gain, plot_history, plot_rhythm, plot_thresholds


def assert_bars(axis, expected):
    """Compare chaque barre : la hauteur où elle commence, celle où elle finit, et sa couleur."""
    found = [(bar.get_y(), bar.get_y() + bar.get_height()) for bar in axis.patches]
    assert found == [pytest.approx(heights) for *heights, _ in expected]
    assert [to_hex(bar.get_facecolor()) for bar in axis.patches] == [to_hex(color) for *_, color in expected]


def dots(axis):
    """Les points tracés, avec leur couleur."""
    lines = [line for line in axis.lines if line.get_marker() == "o"]
    return [(x, y, to_hex(line.get_color())) for line in lines for x, y in line.get_xydata()]


@pytest.mark.parametrize("stock", [0.5, 37.5, 6_000])
def test_every_mark_keeps_its_own_number_whatever_the_price_of_the_stock(drawn, stock):
    draw(**OPTION | {"stock": stock, "strike": stock})
    gains = pd.Series([0.003, -0.002, 0.001], pd.date_range("1990-01-01", periods=3, freq="YS")) * stock / 100
    plot_gain({"Écart initial": gains.iloc[0]}, [0, 1, 2], gains, gains - 1e-5 * stock, gains, "Essai", "essai.png")
    plot_thresholds({"Emprunt": (gains.set_axis([0, 1, 2]), 0, 1.2)}, "Essai", "essai.png")
    table = pd.DataFrame({"Total": gains, "Prévue": 0.2, "Réalisée": [0.203, 0.198, 0.201]})
    plot_history(table, 63, "Essai", "essai.png")
    assert len(drawn) == 4
    for figure in drawn:
        assert_marks_differ(figure)


def test_marks_that_are_almost_equal_keep_all_their_digits(drawn):
    draw(**OPTION | {"strike": 200}, kind="put")  # un droit presque sûr de servir : delta va de -1 à -0,997 environ
    assert_marks_differ(drawn[-1])


def test_each_part_of_the_gain_starts_where_the_previous_one_ends(drawn):
    parts = {"Écart initial": 0.40, "Gamma": 0.30, "Coûts": -0.50}
    plot_gain(parts, [0, 1], [0, 0.2], [0, -0.1], [0, 0.5], "Essai", "essai.png")
    top, bottom = drawn[-1].axes
    assert_bars(top, [(0, 40, BLUE), (40, 70, BLUE), (70, 20, PALE_GREY), (0, 20, ORANGE)])
    assert bottom.lines[0].get_ydata() == pytest.approx([0, 20])
    [band] = bottom.collections
    last_day = [height for day, height in band.get_paths()[0].vertices if day == 1]
    assert (min(last_day), max(last_day)) == pytest.approx((-10, 50))


def test_the_rhythms_are_compared_by_their_gain_over_its_uncertainty(drawn):
    ratios = [-0.5, 0.5, 0.2]
    table = pd.DataFrame({"Coûts": [0.4, 0.2, 0.1], "Incertitude": [0.2, 0.4, 0.5], "Gain / incertitude": ratios})
    plot_rhythm(["souvent", "parfois", "rarement"], table, "parfois", "Essai", "essai.png")
    top, bottom = drawn[-1].axes
    assert_bars(bottom, [(0, -0.5, PALE_GREY), (0, 0.5, ORANGE), (0, 0.2, BLUE)])
    assert [y for _, y, _ in dots(top)] == pytest.approx([20, 40, 50, 40, 20, 10])  # l'incertitude, puis les coûts


def test_an_almost_certain_loss_does_not_fill_the_axis_with_marks(drawn):
    # La perte vaut 50 fois son incertitude : un repère tous les 0,1 en ferait des centaines
    table = pd.DataFrame({"Coûts": [0.4, 0.2], "Incertitude": [0.01, 0.01], "Gain / incertitude": [-50, -20]})
    plot_rhythm(["souvent", "jamais"], table, None, "Essai", "essai.png")
    _, bottom = drawn[-1].axes
    assert 3 <= len(bottom.get_yticks()) <= 8


def test_a_certain_result_has_no_bar(drawn):
    table = pd.DataFrame({"Coûts": [0.4, 0.2], "Incertitude": [0, 0.1], "Gain / incertitude": [float("nan"), 2]})
    plot_rhythm(["souvent", "jamais"], table, "jamais", "Essai", "essai.png")
    _, bottom = drawn[-1].axes
    assert [(text.get_text(), text.xy[1]) for text in bottom.texts[:2]] == [("–", 0), ("2,00", 2)]
    assert bottom.get_ylim()[1] < 3


def test_the_threshold_is_drawn_where_the_gain_is_zero(drawn):
    gains = pd.Series([0.3, 0.1, -0.3], index=[0, 1, 3])
    plot_thresholds({"Avec un seuil": (gains, 0, 1.5), "Sans seuil": (gains, 1, None)}, "Essai", "essai.png")
    first, second = drawn[-1].axes[:2]
    assert dots(first) == [(0, pytest.approx(30), to_hex(BLUE)), (1.5, 0, to_hex(ORANGE))]
    assert "1,5" in [text.get_text() for text in first.texts]
    assert dots(second) == [(1, pytest.approx(10), to_hex(BLUE))]


@pytest.mark.parametrize(
    "gains, limit",
    [([0.04, -0.15, -0.5], 0.0105), ([-0.5, -0.15, 0.04], 0.1395), ([0.1, -2, -6], 0.0024)],
)
def test_a_threshold_close_to_the_edge_stays_readable(drawn, gains, limit):
    steps = [0, 0.05, 0.15] if gains[0] > 0 else [0, 0.1, 0.15]
    panel = (pd.Series(gains, index=steps), steps[1], limit)
    plot_thresholds({"À gauche": panel, "À droite": panel, "Dessous": panel}, "Essai", "essai.png")
    assert_texts_apart(drawn[-1])
    assert_texts_off_the_drawing(drawn[-1])
    for axis in drawn[-1].axes[:3]:
        [text] = [text for text in axis.texts if text.get_text() == short(limit)]
        frame, box = axis.get_window_extent(), text.get_window_extent()
        assert frame.x0 < box.x0 and box.x1 < frame.x1  # le nombre reste dans son cadre


def test_the_forecast_error_is_what_happened_minus_the_forecast(drawn):
    dates = pd.to_datetime(["1990-01-02", "1990-04-02"])
    table = pd.DataFrame({"Total": [0.5, -0.2], "Prévue": [0.10, 0.20], "Réalisée": [0.15, 0.17]}, index=dates)
    plot_history(table, 63, "Essai", "essai.png")
    top, bottom = drawn[-1].axes
    assert_bars(top, [(0, 50, BLUE), (0, -20, PALE_GREY)])
    assert [point[:2] for point in dots(bottom)] == [pytest.approx((5, 50)), pytest.approx((-3, -20))]


def test_the_gains_of_short_options_stay_readable(drawn):
    # Une option par mois. Les plus grands gains se suivent : une seule de leurs années est écrite
    dates = pd.bdate_range("2000-01-03", periods=120, freq="21B")
    gains = np.where(np.arange(120) % 2, 0.1, -0.1)
    gains[[60, 61, 62]], gains[10], gains[110] = (5, 6, 5.5), 3, 2
    table = pd.DataFrame({"Total": gains, "Prévue": 0.20, "Réalisée": 0.20 + gains / 50}, index=dates)
    plot_history(table, 21, "Essai", "essai.png")
    top, _ = drawn[-1].axes
    assert [text.get_text() for text in top.texts[:3]] == [str(dates[place].year) for place in (61, 10, 110)]
    assert_texts_apart(drawn[-1])
    assert_texts_off_the_drawing(drawn[-1])
    edges = [(bar.get_x(), bar.get_x() + bar.get_width()) for bar in top.patches]
    assert all(end < start for (_, end), (start, _) in zip(edges, edges[1:]))  # aucune barre n'en couvre une autre


def test_a_loss_is_never_marked_as_one_of_the_best_gains(drawn):
    dates = pd.to_datetime(["2000-01-03", "2004-01-05", "2008-01-07"])
    table = pd.DataFrame({"Total": [-1, 2, -3], "Prévue": 0.20, "Réalisée": [0.15, 0.30, 0.10]}, index=dates)
    plot_history(table, 63, "Essai", "essai.png")
    assert [text.get_text() for text in drawn[-1].axes[0].texts if text.get_text().isdigit()] == ["2004"]
