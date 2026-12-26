"""Les graphiques doivent montrer les bons nombres, et rester lisibles."""

from itertools import combinations

import matplotlib.pyplot as plt
import numpy as np
import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import to_hex

from charts import (
    BLUE,
    ORANGE,
    PALE_GREY,
    about,
    cents,
    euros,
    number,
    percent,
    plot_convergence,
    plot_ends,
    plot_payoff,
    plot_tree,
    plot_value,
    short,
    short_euros,
)


@pytest.fixture
def draw(tmp_path, drawn):
    """Trace un graphique, vérifie que l'image est enregistrée, et donne le graphique pour le mesurer."""

    def run(plot, **data):
        plot(**data, title="Essai", name="test.png")
        assert (tmp_path / "figures" / "test.png").read_bytes().startswith(b"\x89PNG")
        assert drawn[-1].axes[0].get_title(loc="left") == "Essai"
        return drawn[-1]

    return run


def visible_texts(figure):
    """Les textes d'un graphique, avec la place que chacun prend dans l'image."""
    FigureCanvasAgg(figure).draw()  # une fois fermé, un graphique ne se redessine plus tout seul
    outside = set()  # matplotlib prépare aussi des repères hors de l'image, qu'il ne dessine pas
    for axis in figure.axes:
        for side, (low, high) in [(axis.xaxis, axis.get_xlim()), (axis.yaxis, axis.get_ylim())]:
            outside |= {tick.label1 for tick in side.get_major_ticks() if not low <= tick.get_loc() <= high}
    texts = [text for text in figure.findobj(plt.Text) if text.get_visible() and text.get_text().strip()]
    return {text: text.get_window_extent() for text in texts if text not in outside}


def assert_texts_apart(figure):
    """Aucun texte n'en touche un autre."""
    for (one, box), (other, other_box) in combinations(visible_texts(figure).items(), 2):
        assert not box.overlaps(other_box), f"{one.get_text()!r} touche {other.get_text()!r}"


def assert_texts_off_the_drawing(figure):
    """Aucun texte n'est écrit sur une ligne, un point ou une barre."""
    texts = visible_texts(figure)
    for axis in figure.axes:
        lines = [line.get_path().transformed(line.get_transform()) for line in axis.lines]
        bars = [bar.get_window_extent() for bar in axis.patches]
        for text, box in texts.items():
            assert not any(line.intersects_bbox(box, filled=False) for line in lines), text.get_text()
            assert not any(bar.overlaps(box) for bar in bars), text.get_text()


def assert_marks_differ(figure):
    """Sur un même axe, deux repères ne portent jamais le même nombre : ce serait le signe d'un arrondi trop fort."""
    texts = visible_texts(figure)
    for axis in figure.axes:
        for side in (axis.xaxis, axis.yaxis):
            names = [tick.label1.get_text() for tick in side.get_major_ticks() if tick.label1 in texts]
            assert len(names) == len(set(names)), names


@pytest.mark.parametrize("step", range(5))
def test_no_text_touches_another_text(program, step):
    assert_texts_apart(program.figures[step])
    assert_marks_differ(program.figures[step])


@pytest.mark.parametrize("step", [0, 2, 3, 4])  # dans l'arbre, les cases cachent les lignes : il a son propre test
def test_no_text_is_written_over_a_line_or_a_bar(program, step):
    assert_texts_off_the_drawing(program.figures[step])


def test_every_text_of_the_tree_fits_in_its_box(program):
    figure = program.figures[1]
    texts = [box for text, box in visible_texts(figure).items() if text.get_text().startswith(("Action", "Option"))]
    [axis] = figure.axes
    frames = [patch.get_window_extent() for patch in axis.patches]
    for one, other in combinations(frames, 2):
        assert not one.overlaps(other)
    assert (len(frames), len(texts)) == (10, 20)
    for box in texts:  # il reste au moins 5 points de blanc de chaque côté
        assert any(f.x0 + 5 < box.x0 and box.x1 < f.x1 - 5 and f.y0 < box.y0 and box.y1 < f.y1 for f in frames)


@pytest.mark.parametrize(
    "value, decimals, text",
    [(20, 0, "20"), (10.4506, 2, "10,45"), (1_000_000, 0, "1 000 000"), (-0.001, 2, "0,00"), (-1.25, 2, "-1,25")],
)
def test_numbers_are_written_the_french_way(value, decimals, text):
    assert number(value, decimals) == text
    assert euros(value, decimals) == f"{text} €"


@pytest.mark.parametrize("value, text", [(1.7117, "+171,2"), (-0.002, "-0,2"), (0.0001, "0,0"), (-0.0001, "0,0")])
def test_gaps_are_written_in_cents_with_their_sign(value, text):
    assert cents(value) == text


@pytest.mark.parametrize("margin, text", [(0.0469, "± 4,7"), (0.0005, "± 0,1"), (0.0004, "± 0,04"), (0, "± 0")])
def test_a_margin_is_never_rounded_to_zero(margin, text):
    # « ± 0,0 » ferait croire que le résultat est certain
    assert about(margin) == text
    assert f"À {about(margin, sign='')} près" == f"À {text[2:]} près"


def test_numbers_of_any_size_keep_three_digits():
    texts = {0.07812: "0,0781", 1.4937: "1,49", 19.4812: "19,5", 0: "0", 5: "5", None: "aucun"}
    texts |= {999.4: "999", 999.7: "1 000", 2025: "2 025", -12_345.6: "-12 346"}  # jamais « 2,02e+03 »
    texts |= {0.0000015: "0,0000015"}
    assert {value: short(value) for value in texts} == texts


def test_a_margin_of_a_threshold_keeps_a_single_digit():
    texts = {0.0123: "0,01", 0.5: "0,5", 1.3: "1", 12.3: "12"}  # jamais « 1e+01 »
    assert {value: short(value, digits=1) for value in texts} == texts


def test_a_missing_number_is_a_dash():
    # La moyenne d'aucun cas n'existe pas : mieux vaut un tiret que « nan »
    assert (number(np.nan, 2), cents(np.nan)) == ("–", "–")


def test_a_round_price_has_no_cents():
    assert (short_euros(100.0), short_euros(37.5)) == ("100 €", "37,50 €")


def test_percentages_are_rounded():
    assert (percent(0.5596), percent(0.02)) == ("56 %", "2 %")


@pytest.fixture
def payoff_chart(draw):
    """L'exemple calculé à la main à l'étape 1."""
    return draw(plot_payoff, stock=[60, 100, 140], gain=[0, 0, 40], strike=100, examples={90: 0, 120: 20})


def test_the_line_shows_the_payoff_for_each_price(payoff_chart):
    [axis] = payoff_chart.axes
    assert axis.lines[0].get_xydata().tolist() == [[60, 0], [100, 0], [140, 40]]
    shown = axis.viewLim  # la partie visible : elle doit aller du premier au dernier point
    assert shown.xmin <= 60 and shown.xmax >= 140 and shown.ymin <= 0 and shown.ymax >= 40


def test_each_example_has_its_point_and_its_text(payoff_chart):
    [axis] = payoff_chart.axes
    points = [line.get_xydata().tolist() for line in axis.lines[1:]]
    assert points == [[[90, 0]], [[120, 20]]]
    places = {text.get_text(): text.xy for text in axis.texts}
    assert places["Action à 90 € :\nl'option rapporte 0 €"] == (90, 0)
    assert places["Action à 120 € :\nl'option rapporte 20 €"] == (120, 20)


def test_only_the_strike_is_marked_on_the_axis(payoff_chart):
    [axis] = payoff_chart.axes
    marked = [label.get_position()[0] for label in axis.get_xticklabels() if "prix fixé" in label.get_text()]
    assert marked == [100]


@pytest.fixture
def tree_chart(draw):
    """L'arbre de deux pas calculé à la main dans test_tree.py."""
    dates = [([100], [18.02]), ([80, 125], [4.44, 35]), ([64, 100, 156.25], [0, 10, 66.25])]
    return draw(plot_tree, dates=dates, names=["Aujourd'hui", "Dans un an", "Le dernier jour"])


def test_each_box_of_the_tree_shows_the_stock_and_the_option(tree_chart):
    [axis] = tree_chart.axes
    boxes = {}
    for text in axis.texts:
        boxes.setdefault(text.xy, []).append(text.get_text())
    # Chaque case est à sa date, de gauche à droite, et d'autant plus haut que l'action a monté
    assert boxes[0, 0] == ["Action : 100,00 €", "Option : 18,02 €"]
    assert boxes[1, 1] == ["Action : 125,00 €", "Option : 35,00 €"]
    assert boxes[1, -1] == ["Action : 80,00 €", "Option : 4,44 €"]
    assert boxes[2, 2] == ["Action : 156,25 €", "Option : 66,25 €"]
    assert boxes[2, 0] == ["Action : 100,00 €", "Option : 10,00 €"]
    assert boxes[2, -2] == ["Action : 64,00 €", "Option : 0,00 €"]
    assert [label.get_text() for label in axis.get_xticklabels()] == ["Aujourd'hui", "Dans un an", "Le dernier jour"]


@pytest.fixture
def value_chart(draw):
    """Des prix inventés, faciles à reconnaître."""
    curves = {"today": [2, 11, 46], "last_day": [0, 0, 40]}
    return draw(plot_value, stock=[60, 100, 140], **curves, strike=100, example=(100, 11), wait="Un an avant")


def test_the_two_curves_show_the_price_today_and_the_payoff(value_chart):
    [axis] = value_chart.axes
    today, last_day, point = axis.lines
    assert today.get_xydata().tolist() == [[60, 2], [100, 11], [140, 46]]
    assert last_day.get_xydata().tolist() == [[60, 0], [100, 0], [140, 40]]
    assert point.get_xydata().tolist() == [[100, 11]]
    assert (today.get_color(), last_day.get_color(), point.get_color()) == (ORANGE, BLUE, ORANGE)
    places = {text.get_text(): text.xy for text in axis.texts}  # chaque nom est au bout de sa courbe
    assert (places["Un an avant"], places["Le dernier jour"]) == ((140, 46), (140, 40))
    assert places["Action à 100 € :\nl'option vaut 11,00 €"] == (100, 11)


@pytest.fixture
def ends_chart(draw):
    """Dix fins possibles : quatre sous le prix fixé, six au-dessus."""
    ends = [72, 81, 97, 99, 101, 103, 118, 119, 119.9, 142]
    return draw(plot_ends, ends=ends, strike=100, below="rien", above="un gain")


def test_the_bars_count_the_draws_by_steps_of_5_euros(ends_chart):
    [axis] = ends_chart.axes
    bars = {round(bar.get_x()): bar for bar in axis.patches if bar.get_height() > 0}
    shares = {price: round(bar.get_height(), 3) for price, bar in bars.items()}
    assert shares == {70: 0.1, 80: 0.1, 95: 0.2, 100: 0.2, 115: 0.3, 140: 0.1}
    # Gris sous le prix fixé, où l'option ne rapporte rien, et bleu au-dessus
    colors = {price: to_hex(bar.get_facecolor()) for price, bar in bars.items()}
    assert colors == {70: PALE_GREY, 80: PALE_GREY, 95: PALE_GREY, 100: BLUE, 115: BLUE, 140: BLUE}
    texts = [text.get_text() for text in axis.texts]
    assert "rien" in texts and "un gain" in texts


@pytest.fixture
def convergence_chart(draw):
    """Des prix inventés, faciles à reconnaître."""
    trees = {"steps": [1, 2, 3], "trees": [12, 9.5, 11]}
    draws = {"draws": [1_000, 1_000_000], "means": np.array([11, 10.5]), "margins": np.array([0.75, 0.25])}
    return draw(plot_convergence, **trees, **draws, formula=10.45)


def test_the_tree_and_the_draws_are_shown_with_the_formula(convergence_chart):
    top, bottom = convergence_chart.axes
    assert top.lines[0].get_xydata().tolist() == [[1, 12], [2, 9.5], [3, 11]]
    assert bottom.lines[0].get_xydata().tolist() == [[1_000, 11], [1_000_000, 10.5]]
    for axis in (top, bottom):
        found, formula = axis.lines
        assert (found.get_color(), formula.get_color()) == (BLUE, ORANGE)
        assert list(formula.get_ydata()) == [10.45, 10.45]
        assert "Formule :\n10,45 €" in [text.get_text() for text in axis.texts]


def test_the_margin_is_drawn_around_the_mean_of_the_draws(convergence_chart):
    _, bottom = convergence_chart.axes
    [band] = bottom.collections
    corners = {tuple(corner) for corner in band.get_paths()[0].vertices}
    assert {(1_000, 10.25), (1_000, 11.75), (1_000_000, 10.25), (1_000_000, 10.75)} <= corners
