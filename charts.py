"""Les graphiques du projet, et la façon d'écrire les nombres."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # on enregistre des images, sans ouvrir de fenêtre
import matplotlib.pyplot as plt
import numpy as np

FOLDER = Path(__file__).parent / "figures"  # le dossier des images, même si on lance le programme depuis ailleurs
BLACK, GREY, PALE_GREY, LIGHT_GREY = "#191919", "#666666", "#b8b8b8", "#e7e7e7"
BLUE, ORANGE = "#257de0", "#f47230"  # orange : le prix de l'option aujourd'hui. Bleu : ce qui sert à le trouver
PALE_BLUE, PALE_ORANGE = "#e9f2fc", "#fef1ea"


def number(value, decimals=0):
    """Écrit un nombre à la française : 1234.56 devient « 1 234,6 » avec une décimale. S'il manque, c'est un tiret."""
    if np.isnan(value):  # par exemple la moyenne d'aucun cas
        return "–"
    value = round(value, decimals) + 0.0  # le « + 0.0 » évite d'écrire « -0 » pour un tout petit nombre négatif
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")


def short(value, digits=3):
    """Écrit un nombre avec trois chiffres utiles, quelle que soit sa taille : 0,0781, 19,5 ou 1 235."""
    if value is None:
        return "aucun"
    place = np.floor(np.log10(abs(value))) if value else 0  # le rang du premier chiffre : 0 pour les unités
    text = number(value, max(0, digits - 1 - int(place)))
    return text.rstrip("0").rstrip(",") if "," in text else text  # 5,00 devient 5


def euros(value, decimals=0):
    """Écrit un montant : 20 devient « 20 € », et 10.4506 devient « 10,45 € » avec deux décimales."""
    return f"{number(value, decimals)} €"


def short_euros(value):
    """Écrit un prix en euros, sans centimes s'il est rond."""
    return euros(value, 0 if value == int(value) else 2)


def cents(value):
    """Écrit un écart en centimes, avec son signe : 0.0132 € devient « +1,3 »."""
    text = number(100 * value, 1)
    return text if text.startswith(("-", "–")) or text == "0,0" else f"+{text}"


def about(margin, sign="± "):
    """Écrit une marge d'erreur en centimes : 0.0469 € devient « ± 4,7 ». Une marge n'est jamais arrondie à zéro."""
    value = 100 * margin
    return sign + (short(value, digits=1) if value < 0.05 else number(value, 1))


def percent(value):
    """Écrit un pourcentage arrondi : 0.5596 devient « 56 % »."""
    return f"{number(100 * value)} %"


def write_above(axis, text):
    """Écrit une ligne grise juste au-dessus d'un graphique."""
    axis.annotate(text, (0, 1), xycoords="axes fraction", xytext=(0, 9), textcoords="offset points", color=GREY)


def price_axis(axis, name, strike, step=20):
    """Prépare l'axe du bas : des prix de l'action en euros, avec le prix fixé marqué sous son repère."""
    axis.xaxis.set_major_locator(plt.MultipleLocator(step))
    # Une deuxième ligne sous chaque repère, vide sauf pour le prix fixé : tous restent à la même hauteur
    axis.xaxis.set_major_formatter(lambda price, _: f"{short(price)} €\n" + ("prix fixé" if price == strike else ""))
    axis.set_xlabel(name, labelpad=10)


def finish(figure, title, name):
    """Ajoute le titre et la grille, puis enregistre l'image."""
    for axis in figure.axes:  # un seul graphique, ou deux l'un au-dessus de l'autre
        axis.grid(axis="y", color=LIGHT_GREY)
        axis.set_axisbelow(True)
        axis.tick_params(colors=GREY, length=0)
        axis.tick_params(axis="x", length=5)  # un petit trait à chaque repère du bas
        axis.xaxis.label.set_color(GREY)
        axis.spines[["top", "right", "left"]].set_visible(False)
        axis.spines["bottom"].set_color("#c2c2c2")
    figure.axes[0].set_title(title, loc="left", fontsize=14, fontweight="bold", color=BLACK, pad=30)

    FOLDER.mkdir(exist_ok=True)
    figure.savefig(FOLDER / name, dpi=150, bbox_inches="tight")
    plt.close(figure)
    print(f"\nGraphique enregistré : figures/{name}")


def plot_payoff(stock, gain, strike, examples, title, name):
    """Trace ce que rapporte l'option le dernier jour, selon le prix de l'action ce jour-là.

    stock, gain : les prix possibles de l'action, et ce que l'option rapporte pour chacun
    examples    : les cas à montrer par un point, par exemple {120: 20}
    """
    figure, axis = plt.subplots(figsize=(10, 5.5))
    axis.plot(stock, gain, color=BLUE, linewidth=2, clip_on=False, zorder=3)
    for price, value in examples.items():
        axis.plot(price, value, "o", color=BLUE, markersize=10, markeredgecolor="white", clip_on=False, zorder=4)
        text = f"Action à {euros(price)} :\nl'option rapporte {euros(value)}"
        axis.annotate(text, (price, value), xytext=(-10, 10), textcoords="offset points", ha="right", color=BLACK)

    axis.margins(x=0)
    axis.set_ylim(bottom=0)
    price_axis(axis, "Prix de l'action le dernier jour", strike)
    axis.yaxis.set_major_locator(plt.MultipleLocator(10))
    axis.yaxis.set_major_formatter(lambda value, _: euros(value))
    write_above(axis, f"Droit d'acheter l'action à {euros(strike)}, sans compter le prix payé pour l'option")
    finish(figure, title, name)


def plot_tree(dates, names, title, name):
    """Dessine un petit arbre : une case par prix possible de l'action, avec ce que vaut alors l'option.

    dates : d'aujourd'hui au dernier jour, les prix possibles de l'action et de l'option, du plus bas au plus haut
    names : le nom de chaque date
    """
    figure, axis = plt.subplots(figsize=(10, 5.5))
    last = len(dates) - 1
    for date, (stocks, values) in enumerate(dates):
        for rises, (stock, value) in enumerate(zip(stocks, values)):
            height = 2 * rises - date  # le nombre de hausses moins le nombre de baisses
            if date < last:  # deux branches partent de la case : une hausse et une baisse
                axis.plot([date + 1, date, date + 1], [height + 1, height, height - 1], color="#c2c2c2", linewidth=1)
            # Bleu pâle le dernier jour, où l'on sait ce que rapporte l'option. Orange pâle pour le prix cherché.
            fill = PALE_BLUE if date == last else PALE_ORANGE if date == 0 else "white"
            frame = plt.Rectangle((date - 0.33, height - 0.6), 0.66, 1.2, facecolor=fill, edgecolor="#c2c2c2", zorder=2)
            axis.add_patch(frame)
            for word, amount, shift, color in [("Action", stock, 9, GREY), ("Option", value, -9, BLACK)]:
                place = {"xytext": (0, shift), "textcoords": "offset points", "ha": "center", "va": "center"}
                axis.annotate(f"{word} : {euros(amount, 2)}", (date, height), color=color, zorder=3, **place)

    axis.set_xlim(-0.35, last + 0.35)
    axis.set_ylim(-last - 0.9, last + 0.7)
    axis.set_xticks(range(last + 1), names)
    axis.set_yticks([])
    write_above(axis, "Le dernier jour, on sait ce que rapporte l'option. On remplit les cases de droite à gauche")
    finish(figure, title, name)


def plot_value(stock, today, last_day, strike, example, wait, title, name):
    """Trace le prix de l'option aujourd'hui, et ce qu'elle rapporterait le dernier jour, selon le prix de l'action.

    example : le cas à montrer par un point, avec le prix de l'action et celui de l'option
    wait    : le nom de la courbe d'aujourd'hui, par exemple « Un an avant »
    """
    figure, axis = plt.subplots(figsize=(10, 5.5))
    for values, color, curve in [(today, ORANGE, wait), (last_day, BLUE, "Le dernier jour")]:
        axis.plot(stock, values, color=color, linewidth=2, clip_on=False, zorder=3)
        end = (stock[-1], values[-1])
        axis.annotate(curve, end, xytext=(10, 0), textcoords="offset points", va="center", color=BLACK)
    axis.plot(*example, "o", color=ORANGE, markersize=10, markeredgecolor="white", zorder=4)
    text = f"Action à {euros(example[0])} :\nl'option vaut {euros(example[1], 2)}"
    axis.annotate(text, example, xytext=(-10, 10), textcoords="offset points", ha="right", color=BLACK)

    axis.margins(x=0)
    axis.set_ylim(bottom=0)
    price_axis(axis, "Prix de l'action", strike)
    axis.yaxis.set_major_locator(plt.MultipleLocator(10))
    axis.yaxis.set_major_formatter(lambda value, _: euros(value))
    write_above(axis, f"Droit d'acheter l'action à {euros(strike)}. En bleu, ce que l'option rapporte à la fin")
    finish(figure, title, name)


def plot_ends(ends, strike, below, above, title, name):
    """Montre comment se répartissent les prix de l'action tirés au hasard, par tranches de 5 €.

    below, above : ce qu'il faut écrire du côté où l'option ne rapporte rien, et du côté où elle rapporte
    """
    figure, axis = plt.subplots(figsize=(10, 5.5))
    prices = np.arange(40, 200, 5)  # au-delà de 200 €, les barres seraient trop petites pour se voir
    counts, _ = np.histogram(ends, bins=np.append(prices, 200))
    colors = [BLUE if price >= strike else PALE_GREY for price in prices]
    axis.bar(prices, counts / len(ends), width=4.6, align="edge", color=colors)
    axis.text(0.02, 0.9, below, transform=axis.transAxes, va="top", color=BLACK)
    axis.text(0.6, 0.9, above, transform=axis.transAxes, va="top", color=BLACK)

    axis.set_xlim(40, 200)
    price_axis(axis, "Prix de l'action le dernier jour, par tranches de 5 €", strike)
    axis.yaxis.set_major_formatter(lambda share, _: percent(share))
    write_above(axis, f"Hauteur : part des tirages. En bleu, l'action finit au-dessus de {euros(strike)}")
    finish(figure, title, name)


def plot_convergence(steps, trees, draws, means, margins, formula, title, name):
    """Compare à la formule le prix de l'arbre, puis celui des tirages, avec de plus en plus de calculs."""
    figure, (top, bottom) = plt.subplots(2, sharey=True, figsize=(10, 7.5), gridspec_kw={"hspace": 0.6})
    top.plot(steps, trees, color=BLUE, linewidth=2, zorder=3)
    write_above(top, "L'arbre : son prix zigzague, de moins en moins fort, quand on ajoute des pas")
    top.set_xlabel("Nombre de pas", labelpad=8)

    bottom.fill_between(draws, means - margins, means + margins, color=PALE_BLUE, linewidth=0)
    bottom.plot(draws, means, color=BLUE, linewidth=2, zorder=3)
    write_above(bottom, "Les tirages : leur moyenne. En bleu pâle, sa marge d'erreur, qui rétrécit quand on en ajoute")
    bottom.set_xlabel("Nombre de tirages : chaque repère en compte dix fois plus que le précédent", labelpad=8)
    bottom.set_xscale("log")
    bottom.minorticks_off()
    bottom.xaxis.set_major_formatter(lambda count, _: number(count))

    for axis in (top, bottom):
        axis.margins(x=0)
        axis.yaxis.set_major_locator(plt.MultipleLocator(1))
        axis.yaxis.set_major_formatter(lambda value, _: euros(value))
        axis.axhline(formula, color=ORANGE, linewidth=1.5, zorder=4)
        text = f"Formule :\n{euros(formula, 2)}"
        place = {"xytext": (10, 0), "textcoords": "offset points", "va": "center", "color": BLACK}
        axis.annotate(text, (1, formula), xycoords=axis.get_yaxis_transform(), **place)
    finish(figure, title, name)
