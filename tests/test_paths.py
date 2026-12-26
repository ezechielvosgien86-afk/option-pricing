"""Tests des cours inventés, date après date : ils doivent monter et bouger autant qu'on le demande, sauts compris."""

import numpy as np
import pytest

from paths import price_paths
from simulation import SEED, final_prices

YEAR = {"stock": 100, "years": 1, "steps": 50, "drift": 0.05, "volatility": 0.20, "draws": 20_000}
JUMPS = {"jumps": 2, "jump_size": 0.10}


def test_every_path_starts_today():
    paths = price_paths(**YEAR | {"draws": 7})
    assert paths.shape == (7, 51)
    assert (paths[:, 0] == 100).all()
    assert (paths > 0).all()


def test_a_single_step_gives_the_draws_of_step_4():
    ends = price_paths(**YEAR | {"steps": 1, "draws": 1_000})[:, 1]
    luck = np.random.default_rng(SEED).standard_normal(1_000)
    assert ends == pytest.approx(final_prices(100, 1, 0.05, 0.20, luck))


@pytest.mark.parametrize("jumps", [{}, JUMPS])
def test_the_mean_price_follows_the_drift(jumps):
    paths = price_paths(**YEAR, **jumps)
    for date in (10, 50):
        expected = 100 * np.exp(0.05 * date / 50)
        error = paths[:, date].std() / np.sqrt(len(paths))
        assert paths[:, date].mean() == pytest.approx(expected, abs=3.3 * error)  # le hasard dépasse 1 fois sur 1 000


@pytest.mark.parametrize("jumps", [{}, JUMPS])
def test_the_moves_have_the_volatility_we_asked_for_jumps_included(jumps):
    moves = np.diff(np.log(price_paths(**YEAR, **jumps)))
    assert moves.std() * np.sqrt(50) == pytest.approx(0.20, rel=0.01)


def test_jumps_are_rare_and_large():
    # Un jour de bourse calme fait bouger l'action de 1 % environ : au-delà de 6 %, c'est un saut.
    # Avec 2 sauts par an de 10 % environ, 55 % dépassent 6 % : on en attend 1,1 par an.
    daily = YEAR | {"steps": 252, "draws": 5_000}
    calm, jumpy = (abs(np.diff(np.log(price_paths(**daily, **jumps)))) for jumps in ({}, JUMPS))
    assert (calm > 0.06).sum() < 10  # sur plus d'un million de jours calmes : presque jamais
    assert (jumpy > 0.06).sum() / 5_000 == pytest.approx(1.1, rel=0.05)


def test_the_same_seed_gives_the_same_paths():
    assert (price_paths(**YEAR, seed=1) == price_paths(**YEAR, seed=1)).all()
    assert (price_paths(**YEAR, seed=1) != price_paths(**YEAR, seed=2))[:, 1:].all()


@pytest.mark.parametrize(
    "change, message",
    [
        ({"jumps": 5, "jump_size": 0.10}, "Trop de sauts"),  # 5 sauts de 10 % bougent déjà l'action de 22 % par an
        ({"jumps": -1}, "jumps doit valoir 0 ou plus"),
        ({"jumps": 1, "jump_size": 0}, "jump_size doit être plus grand que 0"),
        ({"steps": 0}, "steps doit être plus grand que 0"),
        ({"draws": 0}, "draws doit être plus grand que 0"),
    ],
)
def test_an_impossible_setting_gives_a_clear_message(change, message):
    with pytest.raises(ValueError, match=message):
        price_paths(**YEAR | change)
