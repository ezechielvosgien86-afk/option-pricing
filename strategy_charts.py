"""Les graphiques de la stratégie : acheter l'option, vendre sa copie."""

import matplotlib.pyplot as plt
import numpy as np

from charts import (
    BLACK,
    BLUE,
    GREY,
    ORANGE,
    PALE_GREY,
    PALE_ORANGE,
    cents,
    finish,
    number,
    price_axis,
    short,
    write_above,
)


def write_marks(side):
    """Écrit les repères d'un axe sans les arrondir : sinon, deux voisins pourraient porter le même nombre."""
    side.set_major_formatter(lambda value, _: short(value, digits=6))


def plot_greeks(stocks, panels, example, strike, note, title, name):
    """Trace chaque grecque selon le prix de l'action, dans son propre cadre.

    panels  : pour chaque cadre, sa légende avec {} à la place du nombre, et les valeurs à tracer
    example : le prix de l'action à montrer par un point
    note    : ce que ce point veut dire
    """
    figure, axes = plt.subplots(2, 2, figsize=(10, 7.5), gridspec_kw={"hspace": 0.6, "wspace": 0.25})
    for axis, (text, values) in zip(axes.flat, panels.items()):
        axis.plot(stocks, values, color=BLUE, linewidth=2, zorder=3)
        value = np.interp(example, stocks, values)
        axis.plot(example, value, "o", color=BLUE, markersize=9, markeredgecolor="white", zorder=4)
        axis.margins(x=0)
        price_axis(axis, "Prix de l'action", strike, step=example / 5)
        axis.yaxis.set_major_locator(plt.MaxNLocator(5))
        write_marks(axis.yaxis)
        write_above(axis, text.format(short(value)))  # au-dessus du cadre, aucune courbe ne touche le nombre
    figure.text(0.125, -0.03, note, color=GREY)
    finish(figure, title, name)


def plot_gain(parts, days, middles, lows, highs, title, name):
    """Montre comment les morceaux s'ajoutent jusqu'au gain net, puis comment ce gain évolue avec le temps.

    parts               : le nom de chaque morceau, et sa valeur moyenne en euros
    middles, lows, highs : le gain moyen à chaque date, et les limites qui contiennent 90 % des cas
    """
    figure, (top, bottom) = plt.subplots(2, figsize=(10, 8.5), gridspec_kw={"hspace": 0.45})
    values = 100 * np.array([*parts.values(), 0])
    starts = np.append(0, values[:-1].cumsum())  # chaque barre commence là où la précédente s'arrête
    values[-1], starts[-1] = starts[-1], 0  # la dernière part de zéro : c'est la somme
    colors = [BLUE if value > 0 else PALE_GREY for value in values[:-1]] + [ORANGE]
    top.bar(range(len(values)), values, bottom=starts, width=0.62, color=colors)
    for place, (start, value) in enumerate(zip(starts, values)):
        highest = max(start, start + value, 0)
        above = {"xytext": (0, 5), "textcoords": "offset points", "ha": "center", "va": "bottom"}
        top.annotate(cents(value / 100), (place, highest), color=BLACK, **above)
    top.set_xticks(range(len(values)), [*parts, "Gain net"], va="baseline")  # alignés, malgré l'accent de « Écart »
    top.tick_params(axis="x", pad=16)
    top.axhline(0, color=GREY, linewidth=0.8)
    top.use_sticky_edges = False  # sans cela, les barres touchent le bord et leurs nombres sortent du cadre
    top.margins(y=0.12)
    write_marks(top.yaxis)
    write_above(top, "En moyenne, en centimes. En bleu, ce qui ajoute au gain. En gris, ce qui le réduit")

    bottom.fill_between(days, 100 * np.array(lows), 100 * np.array(highs), color=PALE_ORANGE, linewidth=0)
    bottom.plot(days, 100 * np.array(middles), color=ORANGE, linewidth=2, zorder=3)
    bottom.axhline(0, color=GREY, linewidth=0.8)
    bottom.margins(x=0)
    bottom.set_xlabel("Jours de bourse depuis l'achat", labelpad=8)
    write_marks(bottom.yaxis)
    write_above(bottom, "Le gain cumulé, en centimes : sa moyenne, et la bande qui contient 9 cas sur 10")
    finish(figure, title, name)


def plot_rhythm(names, table, best, title, name):
    """Compare les rythmes : ce qu'ils coûtent et l'incertitude qu'ils laissent, puis le gain par rapport à elle.

    names : chaque rythme avec des mots, du plus souvent au plus rarement
    table : pour chacun, « Coûts » et « Incertitude » en euros, et « Gain / incertitude », qui peut manquer
    best  : le nom du meilleur rythme, ou None si aucun ne gagne
    """
    figure, (top, bottom) = plt.subplots(2, figsize=(10, 8.5), gridspec_kw={"hspace": 0.55})
    places = np.arange(len(names))
    for column, color in [("Incertitude", BLUE), ("Coûts", GREY)]:
        values = 100 * table[column].to_numpy()
        top.plot(places, values, "o-", color=color, linewidth=2, markersize=6, markeredgecolor="white", zorder=3)
        end = {"xytext": (10, 0), "textcoords": "offset points", "va": "center", "color": BLACK}
        top.annotate(column, (places[-1], values[-1]), **end)
    top.set_ylim(bottom=0)
    write_marks(top.yaxis)
    write_above(top, "Ce que le rythme coûte, et l'incertitude qu'il laisse sur le gain, en centimes")

    ratios = table["Gain / incertitude"].to_numpy()
    colors = [ORANGE if rhythm == best else BLUE if ratio > 0 else PALE_GREY for rhythm, ratio in zip(names, ratios)]
    bottom.bar(places, ratios, width=0.62, color=colors)
    for place, ratio in zip(places, ratios):
        above = {"xytext": (0, 5), "textcoords": "offset points", "ha": "center", "va": "bottom"}
        bottom.annotate(number(ratio, 2), (place, max(0, ratio)), color=BLACK, **above)  # sans rapport, max garde 0
    bottom.axhline(0, color=GREY, linewidth=0.8)
    bottom.use_sticky_edges = False
    bottom.margins(y=0.15)
    bottom.yaxis.set_major_locator(plt.MaxNLocator(5, steps=[1, 2, 5, 10]))
    write_marks(bottom.yaxis)
    write_above(bottom, "Le gain net moyen, divisé par son incertitude. En orange, le meilleur rythme")

    for axis in (top, bottom):  # le dernier espace d'un nom long devient un retour à la ligne
        axis.set_xticks(places, [text.replace(" jour", "\njour") for text in names])
        axis.set_xlim(-0.5, len(names) - 0.5)
    finish(figure, title, name)


def plot_thresholds(panels, title, name):
    """Trace le gain net moyen selon chaque réglage, et marque l'endroit où il passe par zéro.

    panels : pour chaque réglage, les gains en euros selon sa valeur, la valeur de l'exemple, et le seuil ou None
    """
    figure, axes = plt.subplots(3, 2, figsize=(10, 11), sharey=True, gridspec_kw={"hspace": 0.55, "wspace": 0.12})
    for axis, (name_of_factor, (gains, now, limit)) in zip(axes.flat, panels.items()):
        axis.plot(gains.index, 100 * gains, color=BLUE, linewidth=2, zorder=3)
        axis.plot(now, 100 * gains[now], "o", color=BLUE, markersize=9, markeredgecolor="white", zorder=4)
        axis.axhline(0, color=GREY, linewidth=0.8)
        if limit is not None:
            axis.plot(limit, 0, "o", color=ORANGE, markersize=9, markeredgecolor="white", zorder=5)
            # Le nombre s'écrit sous la ligne du zéro, du côté libre. Près du bord, il passe au-dessus, de l'autre côté
            rising = gains.iloc[-1] > gains.iloc[0]
            share = (limit - gains.index[0]) / (gains.index[-1] - gains.index[0])  # 0 au bord gauche, 1 au bord droit
            above = share > 0.8 if rising else share < 0.2
            right = rising != above
            place = {"xytext": (8 if right else -8, 10 if above else -10), "textcoords": "offset points"}
            sides = {"ha": "left" if right else "right", "va": "bottom" if above else "top"}
            axis.annotate(short(limit), (limit, 0), color=BLACK, **sides, **place)
        axis.margins(x=0.04)
        axis.xaxis.set_major_locator(plt.MaxNLocator(5, steps=[1, 2, 2.5, 5, 10]))
        write_marks(axis.xaxis)
        write_marks(axis.yaxis)
        write_above(axis, name_of_factor)
    low, high = axes[0, 0].get_ylim()  # la même hauteur pour tous les cadres
    axes[0, 0].set_ylim(top=max(high, -low / 4))  # toujours un peu de place au-dessus du zéro, pour y écrire un seuil
    figure.text(0.125, 0.05, "Gain net moyen en centimes. Point bleu : l'exemple. Point orange : le seuil", color=GREY)
    finish(figure, title, name)


def plot_history(table, days, title, name):
    """Montre le gain net de chaque option sur de vrais cours : selon sa date, puis selon l'erreur de prévision.

    table : une ligne par option, avec les colonnes « Total », « Prévue » et « Réalisée »
    days  : la durée d'une option, en jours de bourse
    """
    figure, (top, bottom) = plt.subplots(2, figsize=(10, 9), gridspec_kw={"hspace": 0.45})
    gains = 100 * table["Total"]
    colors = [BLUE if gain > 0 else PALE_GREY for gain in gains]
    # Une barre prend les trois quarts de la vie d'une option : 70 jours sur 91 environ, quand il y a 63 jours de bourse
    top.bar(table.index, gains, width=days * 70 / 63, color=colors)
    top.axhline(0, color=GREY, linewidth=0.8)
    best = []  # les trois plus grands gains, à trois ans d'écart au moins : plus près, leurs années se toucheraient
    for date in gains[gains > 0].sort_values(ascending=False).index:
        if len(best) < 3 and all(abs((date - other).days) > 3 * 365 for other in best):
            best.append(date)
    for date in best:
        place = {"xytext": (0, 5), "textcoords": "offset points", "ha": "center", "va": "bottom"}
        top.annotate(f"{date.year}", (date, gains[date]), color=BLACK, **place)
    write_above(top, "Le gain net de chaque option, en centimes, selon le jour de l'achat")

    error = 100 * (table["Réalisée"] - table["Prévue"])
    bottom.axhline(0, color=GREY, linewidth=0.8)
    bottom.axvline(0, color=GREY, linewidth=0.8)
    bottom.plot(error, gains, "o", color=BLUE, markersize=6, markeredgecolor="white", markeredgewidth=0.7, zorder=3)
    bottom.set_xlabel("Points de volatilité en plus ou en moins que prévu", labelpad=8)
    write_marks(bottom.xaxis)
    write_above(bottom, "Le même gain, selon l'erreur de prévision. À gauche, le marché a moins bougé que prévu")
    for axis in (top, bottom):
        axis.margins(x=0.02)
        write_marks(axis.yaxis)
    top.use_sticky_edges = False
    top.margins(y=0.1)
    finish(figure, title, name)
