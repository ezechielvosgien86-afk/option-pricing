"""Ce que tous les tests partagent. Pytest lit ce fichier tout seul."""

from contextlib import contextmanager, redirect_stdout
from io import StringIO
from types import SimpleNamespace

import matplotlib.pyplot as plt
import pytest

import main

plt.rcdefaults()  # sans les réglages personnels, comme des textes plus grands : on regarde les images du projet


@contextmanager
def keep_figures(folder):
    """Enregistre les images dans un dossier à part, et garde les graphiques tracés pour pouvoir les mesurer."""
    figures, close = [], plt.close

    def keep(figure):
        figures.append(figure)
        close(figure)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("charts.FOLDER", folder)
        patch.setattr(plt, "close", keep)
        yield figures


@pytest.fixture(autouse=True)
def drawn(tmp_path):
    """Les graphiques tracés pendant un test. Leurs images ne remplacent jamais celles du projet."""
    with keep_figures(tmp_path / "figures") as figures:  # ce dossier n'existe pas encore : le programme doit le créer
        yield figures


@pytest.fixture(scope="session")
def program(tmp_path_factory):
    """Lance une seule fois le programme entier, et garde ce qu'il écrit et ce qu'il dessine."""
    folder = tmp_path_factory.mktemp("projet") / "figures"
    with keep_figures(folder) as figures, redirect_stdout(StringIO()) as text:
        main.main()
    lines = [" ".join(line.split()) for line in text.getvalue().splitlines()]  # un seul espace entre les mots
    return SimpleNamespace(lines=lines, figures=figures, images=sorted(file.name for file in folder.iterdir()))
