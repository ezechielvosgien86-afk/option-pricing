"""Les réglages que l'on peut changer en les écrivant après la commande du rapport, par exemple : --strike 95"""

import argparse
from pathlib import Path

import numpy as np

from entry import TRADE, decide
from history import DATA
from replication import DRAWS, prepare, replicate
from simulation import SEED

# Ce que veut dire chaque réglage
HELP = {
    "stock": "prix de l'action aujourd'hui, en euros",
    "strike": "prix fixé d'avance, en euros",
    "years": "durée de l'option, en années",
    "rate": "taux sans risque, par an",
    "volatility": "volatilité prévue, avec laquelle on fait la copie",
    "quote_volatility": "volatilité à laquelle l'option cote",
    "realized_volatility": "volatilité réalisée dans la simulation. Sans rien : autant que prévu",
    "kind": "call pour le droit d'acheter, put pour le droit de vendre",
    "rhythm": "nombre de jours de bourse entre deux copies. 0.25 : quatre fois par jour",
    "stock_cost": "coût d'un achat ou d'une vente d'actions, en part du montant",
    "option_spread": "fourchette de l'option (prix d'achat moins prix de vente), en part de sa cote",
    "borrow": "frais d'emprunt des actions vendues, par an",
    "jumps": "nombre moyen de sauts de prix par an, dans la simulation",
    "jump_size": "ampleur habituelle d'un saut",
    "catch_up": "nombre de jours pour que la cote rattrape la moitié de son retard. Sans rien : jamais",
}


def option_name(name):
    """Le nom d'un réglage tel qu'on l'écrit après la commande : « stock_cost » devient « --stock-cost »."""
    return "--" + name.replace("_", "-")


def written(name, value):
    """Écrit un réglage comme on le tape après la commande, par exemple : --stock-cost 0.0005"""
    if value is None:
        return option_name(name)
    text = value if isinstance(value, str) else np.format_float_positional(value, trim="-")  # sans rien arrondir
    return f"{option_name(name)} {text}"


def finite(text):
    """Lit un nombre. Python accepte aussi « inf » (l'infini) et « nan » (aucun nombre), qui ne mènent à rien ici."""
    value = float(text)
    if not np.isfinite(value):
        raise ValueError(text)
    return value


def read_settings(arguments=None):
    """Lit les réglages et l'endroit des vrais cours. Sans rien, ce sont ceux de l'exemple."""
    parser = argparse.ArgumentParser(prog="report.py", description=__doc__)
    for name, words in HELP.items():
        accepted = {"choices": ["call", "put"]} if name == "kind" else {"type": finite}
        parser.add_argument(option_name(name), default=TRADE[name], help=words, **accepted)
    parser.add_argument("--draws", type=int, default=DRAWS, help="nombre de cours inventés")
    parser.add_argument("--seed", type=int, default=SEED, help="nombre de départ du hasard")
    parser.add_argument("--data", type=Path, default=DATA, help="fichier des rendements du marché, venu du projet 1")
    trade = vars(parser.parse_args(arguments))
    path = trade.pop("data")
    try:  # deux cours suffisent pour voir si les réglages se tiennent
        decide(**trade)
        prices, settings = prepare(**trade | {"draws": 2})
        replicate(prices, **settings)
    except ValueError as problem:
        parser.error(str(problem))
    if trade["draws"] < 2:
        parser.error("draws doit valoir 2 ou plus : il faut plusieurs cours pour mesurer une marge d'erreur")
    return trade, path
