"""La partie du rapport sur les vrais cours, et ce que disent des études sur de vraies options."""

import numpy as np

from charts import about, cents, number, short, short_euros
from history import whole_days
from thresholds import say_rhythm
from wording import bullets, join, points, table


def history_part(trade, changed, real, problem):
    """Le test sur de vrais cours, ou la raison pour laquelle il manque."""
    title = "## 5. Sur de vrais cours"
    if real is None:
        return f"{title}\n\nCe test n'a pas pu être fait. {problem}"
    options, window, days = real["Options"], real["Fenêtre"], whole_days(trade["years"])
    gap = points(100 * (trade["volatility"] - trade["quote_volatility"]))
    seen = "les résultats de l'exemple" if changed else "les résultats"
    rules = f"""{title}

On rejoue la stratégie sur la bourse américaine, avec les rendements quotidiens de la [bibliothèque de Kenneth \
R. French](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html). Les règles ont été écrites \
avant de regarder {seen} :

- La première moitié, jusqu'en 1975, sert seulement à choisir comment prévoir la volatilité. Celle des {window} \
derniers jours se trompe le moins : de {number(100 * real["Erreur"], 1)} points en général.
- La seconde moitié sert seulement à vérifier : {len(options)} options de {days} jours, l'une après l'autre, de \
{options.index[0].year} à {options.index[-1].year}.
- **La cote reste inventée :** {gap} de volatilité sous la prévision. On n'a aucun vrai prix d'option."""
    if "Écart nécessaire" not in real:
        return f"{rules}\n\nLe signal n'a presque jamais dit oui : il n'y a rien à mesurer."

    gain, margin = real["Résultat"]["Gain"], real["Résultat"]["Marge"]
    return f"""{rules}

![Le gain net de chaque option selon sa date, puis selon l'erreur de prévision](figures/etape_10_vrais_cours.png)

**Résultat : {cents(gain)} centimes par option, à {about(margin, sign='')} près.** Le signal en annonçait \
{cents(real["Résultat"]["Annoncé"])}. {certainty(gain, margin)}

{bullets(lessons(trade, real))}

{other_forecasts_part(real["Autres prévisions"], window, gap)}

{other_strikes_part(real["Autres prix fixés"], trade["stock"])}"""


def certainty(gain, margin):
    """Dit si le hasard suffit à expliquer ce gain."""
    if gain > margin:
        return "C'est un gain plus grand que la marge d'erreur."
    if gain < -margin:
        return "C'est une perte plus grande que la marge d'erreur."
    return "On ne peut pas distinguer ce résultat de zéro."


def lessons(trade, real):
    """Ce que les vrais cours apprennent."""
    result, bought = real["Résultat"], real["Options"][real["Options"]["Entrée"]]
    worst = bought.nsmallest(5, "Total")
    years = join([str(year) for year in sorted(set(worst.index.year))])
    too_high = number(100 * (worst["Prévue"] - worst["Réalisée"]).mean())
    needed, margin = real["Écart nécessaire"]
    lines = []
    if np.corrcoef(bought["Total"], bought["Réalisée"] - bought["Prévue"])[0, 1] > 0.8:
        lines.append(
            f"**Le gain suit l'erreur de prévision.** Les cinq plus grosses pertes viennent en {years} : la prévision "
            f"y était trop haute de {too_high} points en moyenne."
        )
    if needed is not None:
        near = "" if margin is None else f" (± {number(margin, 1)})"
        lines.append(f"**Pour ne rien perdre en moyenne,** il aurait fallu {number(needed, 1)} points d'écart{near}.")
    if real["Marge groupée"] > result["Marge"]:
        wider = about(real["Marge groupée"])
        lines.append(f"**Les pertes arrivent en série.** En regroupant les options voisines, la marge passe à {wider}.")
    if result["Annoncé"] > 0:
        wait = number((1.645 * result["Incertitude"] / result["Annoncé"]) ** 2 * trade["years"])
        lines.append(f"**Il faudrait environ {wait} ans d'options** pour distinguer du hasard le petit gain annoncé.")
    rhythms = real["Rythmes"]
    most, least = (say_rhythm(1 / rhythm, rhythms.index[-1]) for rhythm in rhythms.index[[0, -1]])
    low, high = cents(rhythms["Gain"].min()), cents(rhythms["Gain"].max())
    lines.append(
        f"**Et avec un autre rythme ?** De « {most} » à « {least} », le gain moyen reste entre {low} et {high} "
        f"centimes. {beyond(rhythms)}"
    )
    return lines


def beyond(table):
    """Dit combien de gains dépassent leur marge d'erreur."""
    count = (table["Gain"] > table["Marge"]).sum()
    if count == 0:
        return "Aucun de ces gains ne dépasse sa marge d'erreur."
    if count == 1:
        return "Un seul de ces gains dépasse sa marge d'erreur."
    if count == len(table):
        return "Tous ces gains dépassent leur marge d'erreur."
    return f"{count} de ces {len(table)} gains dépassent leur marge d'erreur."


def other_forecasts_part(others, window, gap):
    """Un contrôle fait après coup : une cote qui ne suit pas notre prévision."""
    rows = [
        [
            f"{other} derniers jours",
            f"{number(row['Options'])} sur {number(row['Sur'])}",
            cents(row["Gain"]),
            about(row["Marge"]),
            cents(row["Refusées"]),
        ]
        for other, row in others.dropna().iterrows()
    ]
    if not rows:
        return "Avec une autre fenêtre de prévision, le signal accepte tout ou refuse tout."
    head = ["Notre prévision", "Options choisies", "Leur gain net", "Marge", "Gain des options refusées"]
    return f"""### Un contrôle fait après coup : et si l'on prévoit mieux que la cote ?

Jusqu'ici, la cote suivait notre propre prévision. Imaginons qu'elle suive toujours les {window} derniers jours, moins \
{gap}, pendant que l'on regarde un autre passé. Le signal choisit alors certaines options et en refuse d'autres :

{table("lrrrr", head, rows)}

Si les options choisies gagnent et les autres perdent, l'avantage vient d'**une meilleure prévision que celle de la \
cote**, et non de l'écart affiché. Mais cette cote lente est inventée : rien ne dit qu'une vraie cote tarderait \
autant."""


def other_strikes_part(strikes, stock):
    """Un autre contrôle fait après coup : changer de prix fixé, avec la même volatilité dans la cote."""
    rights = {"call": "d'acheter", "put": "de vendre"}
    rows = [
        [f"Droit {rights[row['Droit']]} à {short_euros(row['Prix fixé'])}", number(row["Options"]), cents(row["Gain"])]
        + [about(row["Marge"])]
        for _, row in strikes.dropna().iterrows()
    ]
    return f"""### Un autre contrôle fait après coup : et avec un autre prix fixé ?

L'action est toujours à {short_euros(stock)} le jour de l'achat :

{table("lrrr", ["Option", "Achetées", "Gain net", "Marge"], rows)}

Un marché qui baisse bouge plus, et cela aide les options à prix fixé bas. Or la cote inventée suppose la même \
volatilité pour tous les prix fixés. Les vraies cotes, elles, en tiennent compte. Un exemple de 2021, sur l'indice \
S&P 500 : environ 22 % pour un droit de vendre 5 % sous le prix du jour, et 11 % pour un droit d'acheter 5 % \
au-dessus ([Cboe, 2021](https://www.cboe.com/insights/posts/dawn-of-a-new-era-brings-on-the-existence-of-skew)). \
**Un gain à prix fixé bas ne prouve donc rien.**"""


def life_part(limits):
    """Ce que disent des études sur de vraies options, à comparer aux seuils trouvés ici."""
    spread, borrow = (
        next(limit["Seuil"] for name, limit in limits["Seuils"].items() if name.startswith(start))
        for start in ("Fourchette", "Emprunt")
    )
    spread, borrow = ("aucun" if limit is None else f"{short(limit)} %" for limit in (spread, borrow))
    return f"""## 6. Et dans la vraie vie ?

Quelques études, pour situer ces résultats :

- **Acheter une option et vendre sa copie a plutôt fait perdre de l'argent.** Cette position a été étudiée avec de \
vraies cotes, sur l'indice S&P 500 (500 grandes entreprises américaines). Elle a perdu en moyenne : [Bakshi et \
Kapadia, 2003](https://doi.org/10.1093/rfs/hhg002).
- **La fourchette peut tout effacer.** Elle valait en moyenne 3,7 % du prix des options en janvier 2020, et 8,4 % en \
mars, pendant le krach : [bourse de New York, 2020](https://nyse.com/data-insights/q1-2020-options-review). Seuil \
ici : {spread}.
- **Emprunter des actions coûte souvent peu, mais pas toujours.** En 2000 et 2001, c'était 0,25 % par an en moyenne. \
Mais 9 % des actions coûtaient plus de 1 %, et 4,3 % en moyenne pour celles-là : [D'Avolio, \
2002](https://doi.org/10.1016/S0304-405X%2802%2900206-4). Seuil ici : {borrow}.
- **Certaines options semblent bien moins chères que d'autres.** Sur des actions séparées, acheter celles qui cotent \
bas par rapport à la volatilité passée, et vendre celles qui cotent haut, a rapporté en moyenne : [Goyal et Saretto, \
2009](https://doi.org/10.1016/j.jfineco.2009.01.001). Le résumé ne dit pas ce qu'il en reste après les coûts.

De la première et de la dernière étude, seul le résumé a été lu."""
