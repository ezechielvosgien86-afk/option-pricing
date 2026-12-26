"""Tests du rapport : une seule commande lance toute la stratégie. Les cours « réels » sont ici fabriqués."""

import re
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace

import pandas as pd
import pytest
from conftest import keep_figures
from test_charts import assert_marks_differ, assert_texts_apart, assert_texts_off_the_drawing
from test_history import market

from entry import TRADE
from history import DATA
from market_report import beyond, certainty, lessons
from report import main, verdict
from settings import HELP, read_settings, written
from wording import points, table

QUICK = ["--draws", "300"]  # peu de cours inventés : on vérifie le texte, pas la précision


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    file = tmp_path_factory.mktemp("données") / "market.csv"
    market((1960, 2000)).to_csv(file)
    return file


def write(folder, *arguments):
    """Lance la commande, et relit le rapport."""
    main([*QUICK, *map(str, arguments)])
    return (folder / "rapport.md").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def example(tmp_path_factory, data):
    """Le rapport de l'exemple, écrit une seule fois pour tous les tests qui le lisent."""
    folder = tmp_path_factory.mktemp("exemple")
    with keep_figures(folder / "figures") as figures, redirect_stdout(StringIO()) as output:
        text = write(folder, "--data", data)
    return SimpleNamespace(folder=folder, text=text, output=output.getvalue(), figures=figures)


# --- Les réglages


def test_without_anything_we_study_the_example():
    trade, path = read_settings([])
    assert {name: trade[name] for name in TRADE} == TRADE
    assert path == DATA


def test_every_setting_can_be_changed():
    assert set(HELP) == set(TRADE)
    trade, _ = read_settings(["--kind", "put", "--strike", "95", "--stock-cost", "0.001", "--catch-up", "5"])
    assert (trade["kind"], trade["strike"], trade["stock_cost"], trade["catch_up"]) == ("put", 95, 0.001, 5)
    assert trade["draws"] == 20_000 and trade["seed"] == 2026
    assert trade["stock"] == TRADE["stock"]


@pytest.mark.parametrize(
    "name, value, text",
    [
        ("strike", 95.0, "--strike 95"),
        ("strike", 12345.67, "--strike 12345.67"),  # pas arrondi : la commande doit redonner le même calcul
        ("stock_cost", 0.00001, "--stock-cost 0.00001"),
        ("kind", "put", "--kind put"),
        ("catch_up", None, "--catch-up"),
    ],
)
def test_a_setting_is_written_as_typed_after_the_command(name, value, text):
    assert written(name, value) == text


def test_the_help_explains_every_setting(capsys):
    with pytest.raises(SystemExit) as stop:
        read_settings(["--help"])
    assert stop.value.code == 0
    text = capsys.readouterr().out
    assert all("--" + name.replace("_", "-") in text for name in TRADE)


@pytest.mark.parametrize(
    "wrong",
    [
        ["--kind", "banane"],
        ["--strike", "cent"],
        ["--strike", "-5"],
        ["--strike", "inf"],
        ["--rate", "nan"],
        ["--catch-up", "0"],
        ["--catch-up", "-3"],
        ["--years", "0.004"],  # un seul jour de bourse
        ["--rhythm", "0.3"],
        ["--draws", "1"],
    ],
)
def test_a_wrong_setting_stops_before_anything_is_written(wrong, tmp_path, data, capsys):
    with pytest.raises(SystemExit) as stop:
        write(tmp_path, *wrong, "--data", data)
    assert stop.value.code == 2
    last = capsys.readouterr().err.splitlines()[-1]
    assert wrong[0].strip("-") in last.replace("_", "-")  # la dernière ligne nomme le réglage
    assert not (tmp_path / "rapport.md").exists()


# --- Le verdict


@pytest.mark.parametrize(
    "simulated, real, words",
    [
        ((0.10, 0.01), (0.20, 0.05), "rien ne dit qu'une vraie cote serait aussi basse"),
        ((0.10, 0.01), (-0.06, 0.15), "dans la simulation, mais rien ne le montre sur de vrais cours"),
        ((0.10, 0.01), (0.06, 0.15), "dans la simulation, mais rien ne le montre sur de vrais cours"),
        ((0.10, 0.01), (-0.20, 0.05), "dans la simulation, mais pas sur de vrais cours"),
        ((0.10, 0.01), None, "dans la simulation. Il reste à le voir sur de vrais cours"),
        ((-0.10, 0.01), (0.20, 0.05), "ne survit pas aux coûts, même dans la simulation"),
        ((0.001, 0.01), None, "ne survit pas aux coûts, même dans la simulation"),
    ],
)
def test_the_verdict_follows_the_results(simulated, real, words):
    assert words in verdict(simulated, real)


@pytest.mark.parametrize(
    "count, text", [(0, "0 point"), (1, "1 point"), (1.5, "1,5 point"), (2, "2 points"), (2.31, "2,31 points")]
)
def test_points_are_plural_from_two(count, text):
    assert points(count) == text


def test_a_table_puts_numbers_on_the_right():
    assert table("lr", ["A", "B"], [["x", 1], ["y", 2]]) == "| A | B |\n|---|---:|\n| x | 1 |\n| y | 2 |"


# --- Le rapport entier


def test_one_command_writes_the_report_and_its_images(example):
    images = re.findall(r"!\[(.+?)\]\((.+?)\)", example.text)
    assert len(images) == 5
    for words, file in images:
        assert (example.folder / file).stat().st_size > 10_000 and len(words) > 40
    headings = [line for line in example.text.splitlines() if line.startswith("## ")]
    assert len(headings) == len(set(headings)) >= 8
    assert "Rapport enregistré : rapport.md" in example.output
    assert_clean(example.text)


def assert_clean(text):
    """Rien de cassé dans le texte : ni nombre manquant, ni signe que GitHub lirait comme une formule."""
    assert not re.search(r"\b(nan|None|inf|np)\b|[${}–]| ,|± aucun|\(\)|\de[+-]\d", text)
    assert not re.search(r"(±|[àÀ]) 0,0\b", text)  # une marge d'erreur n'est jamais nulle
    for block in text.split("\n\n"):  # chaque ligne d'un tableau a le même nombre de cases
        if block.startswith("|"):
            assert len({line.count("|") for line in block.splitlines()}) == 1, block


@pytest.mark.parametrize("place", range(5))
def test_the_texts_of_the_images_touch_nothing(example, place):
    assert_texts_apart(example.figures[place])
    assert_texts_off_the_drawing(example.figures[place])
    assert_marks_differ(example.figures[place])


def test_the_report_gives_the_numbers_of_the_signal(example):
    lines = example.text.splitlines()
    assert any(line.startswith("| Juste prix | 4,61 € |") for line in lines)
    assert any(line.startswith("| Cote inventée | 4,22 € |") for line in lines)
    assert any(line.startswith("| Volatilité implicite | 18,0 % |") for line in lines)
    assert "| Écart entre la copie et la cote | +39,3 |" in lines
    assert "| Fourchette de l'option | -4,2 |" in lines and "| Rebalancements | -12,2 |" in lines
    assert "| **Il reste** | **+10,0** |" in lines
    assert any(line.startswith("Les nombres sont arrondis après le calcul") for line in lines)
    assert "**Décision : on achète l'option et on vend sa copie.**" in lines


def test_the_parts_of_the_table_add_up_to_the_net_gain(example):
    block = next(block for block in example.text.split("\n\n") if block.startswith("| Morceau |"))
    values = [float(line.split("|")[2].strip(" *").replace(",", ".")) for line in block.splitlines()[2:]]
    assert sum(values[:-1]) == pytest.approx(values[-1], abs=0.5)  # chaque nombre est arrondi à 0,1


def test_what_was_looked_at_afterwards_is_marked_as_such(example):
    part = example.text.split("### Un contrôle fait après coup")[1].split("## ")[0]
    assert "cette cote lente est inventée" in part
    assert re.search(r"\| 21 derniers jours \| \d+ sur \d+ \|", part)


def test_the_report_warns_that_the_strike_changes_the_answer(example):
    part = example.text.split("### Un autre contrôle fait après coup")[1].split("## ")[0]
    for name in ("Droit de vendre à 95 €", "Droit d'acheter à 100 €", "Droit d'acheter à 105 €"):
        assert re.search(rf"\| {name} \| \d+ \| [+-]?\d+,\d \| ± \d+,\d \|", part)
    assert "la même volatilité pour tous les prix fixés" in part


@pytest.mark.parametrize(
    "gains, text",
    [
        ([-1, 2, 3], "Aucun de ces gains ne dépasse sa marge d'erreur."),
        ([-1, 2, 9], "Un seul de ces gains dépasse sa marge d'erreur."),
        ([-1, 7, 9], "2 de ces 3 gains dépassent leur marge d'erreur."),
        ([6, 7, 9], "Tous ces gains dépassent leur marge d'erreur."),
    ],
)
def test_the_gains_beyond_their_margin_are_counted(gains, text):
    assert beyond(pd.DataFrame({"Gain": gains, "Marge": 5})) == text


@pytest.mark.parametrize(
    "gain, words",
    [(0.05, "un gain plus grand"), (0.03, "distinguer"), (-0.03, "distinguer"), (-0.05, "une perte plus grande")],
)
def test_a_result_within_its_margin_is_never_told_as_certain(gain, words):
    assert words in certainty(gain, margin=0.04)


def test_the_worst_losses_tell_how_wrong_the_forecast_was():
    # Le marché bouge d'autant moins que prévu que la perte est grande : 5 points par euro perdu
    gains = pd.Series([-5, -4, -3, -2, -1, 1, 2], pd.date_range("1990-01-01", periods=7, freq="YS"), dtype=float)
    options = pd.DataFrame({"Total": gains, "Prévue": 0.30, "Réalisée": 0.30 + 0.05 * gains, "Entrée": True})
    rhythms = pd.DataFrame({"Gain": [0.1, 0.2], "Marge": [1, 1]}, index=[1, 63])
    result = {"Marge": 1, "Incertitude": 1, "Annoncé": 0}
    real = {"Options": options, "Résultat": result, "Écart nécessaire": (None, None), "Marge groupée": 1}
    first, *_, last = lessons(TRADE | {"years": 0.251}, real | {"Rythmes": rhythms})
    assert "1990, 1991, 1992, 1993 et 1994 : la prévision y était trop haute de 15 points en moyenne" in first
    assert "De « tous les jours » à « jamais »" in last  # 0,251 an fait 63,25 jours : on n'en tient que 63


def test_an_early_exit_is_told_from_a_position_kept_to_the_end(tmp_path, example):
    kept = "on refait la copie tous les jours, et on garde la position jusqu'à la fin."
    assert kept in example.text
    text = write(tmp_path, "--data", "/nulle/part.csv", "--catch-up", 5)
    assert kept not in text
    assert re.search(r"on vend l'option dès que la garder ne rapporte plus rien, au bout de \d+ jours en moyenne", text)


def test_without_the_market_data_the_report_says_so(tmp_path, capsys):
    text = write(tmp_path, "--data", tmp_path / "rien.csv")
    assert "Lance d'abord le projet 1" in text and "Lance d'abord le projet 1" in capsys.readouterr().out
    assert "Il reste à le voir sur de vrais cours" in text
    assert "etape_10" not in text
    assert_clean(text)


def test_with_too_few_prices_for_this_option_the_report_says_so(tmp_path):
    file = tmp_path / "market.csv"
    market((1973, 1982)).to_csv(file)  # assez pour l'exemple, mais pas pour une option de deux ans et demi
    text = write(tmp_path, "--data", file, "--years", 2.5, "--draws", 20)
    assert "Ce test n'a pas pu être fait. Le fichier market.csv est trop court : une option de 630 jours" in text
    assert_clean(text)


def test_when_the_signal_says_no_the_report_says_so(tmp_path, data):
    text = write(tmp_path, "--data", data, "--quote-volatility", 0.21)
    assert "**Décision : on ne fait rien.**" in text
    assert "ne survit pas aux coûts" in text
    assert "Le signal n'a presque jamais dit oui" in text
    assert_clean(text)


@pytest.mark.parametrize(
    "arguments",
    [
        ["--kind", "put", "--strike", 95, "--rhythm", 5],
        ["--catch-up", 5, "--jumps", 1, "--rhythm", 0.5],
        ["--stock", 37.5, "--strike", 40, "--years", 1, "--rate", 0, "--volatility", 0.3, "--quote-volatility", 0.2],
        ["--realized-volatility", 0.12, "--stock-cost", 0, "--option-spread", 0, "--borrow", 0],
        ["--years", 0.3, "--rhythm", 100],
        ["--stock", 6000, "--strike", 6000, "--jumps", 1, "--jump-size", 0.01],
        ["--stock", 0.1, "--strike", 0.1],  # une action à dix centimes : tous les montants sont minuscules
        ["--strike", 130, "--borrow", 0.3, "--quote-volatility", 0.1],
        ["--kind", "put", "--strike", 50, "--volatility", 0.1, "--quote-volatility", 0.5],
    ],
)
def test_the_report_also_reads_well_with_other_settings(tmp_path, data, arguments, drawn, capsys):
    text = write(tmp_path, "--data", data, *arguments)
    assert_clean(text)
    assert not re.search(r"\b(nan|None|inf)\b|\de[+-]\d", capsys.readouterr().out)
    for figure in drawn:
        assert_marks_differ(figure)
    warning = next(line for line in text.splitlines() if "d'autres réglages que l'exemple" in line)
    for name in arguments[::2]:  # chaque réglage changé est annoncé en haut de la page
        assert f"`{name} " in warning


def test_the_example_does_not_warn_about_its_settings(example):
    assert "d'autres réglages que l'exemple" not in example.text
