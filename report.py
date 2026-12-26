"""La stratégie d'un bout à l'autre : lance les étapes 6 à 10, puis écrit le rapport dans rapport.md."""

import numpy as np

import charts
import entry
import history
import replication
import thresholds
from black_scholes import copy_today
from charts import about, cents, euros, number, percent, short
from entry import TRADE
from greeks import DAYS, OPTION, draw, greeks, implied_volatility
from history import load_market
from market_report import history_part, life_part
from replication import trading_days
from settings import HELP, read_settings, written
from thresholds import say_rhythm
from wording import bullets, join, table

# Chaque morceau du gain, en mots simples
WORDS = {
    "Écart initial": "Le juste prix de l'option, moins sa cote",
    "Gamma": "Chaque mouvement de l'action rapporte, à la hausse comme à la baisse",
    "Thêta": "Chaque jour qui passe use l'option",
    "Vega": "L'effet d'un changement de la volatilité prévue, ou de la cote si l'on sort avant la fin",
    "Financement": "Les intérêts de la caisse, moins les frais d'emprunt des actions",
    "Coûts": "La fourchette de l'option, et chaque achat ou vente d'actions",
    "Résidu": "Ce que les grecques n'expliquent pas",
}


# --- Les parties du rapport


def start_part(changed):
    """Le titre, l'idée, et un avertissement si les réglages ne sont pas ceux de l'exemple."""
    text = """# Acheter l'option, vendre sa copie : le rapport

Tout est simulé : aucun ordre réel. L'option, sa cote et les coûts sont inventés. C'est le programme `report.py` qui \
écrit cette page.

Une option et sa **copie** (des actions, et de l'argent emprunté ou placé) rapportent la même chose le dernier jour. \
Si l'option cote moins cher que sa copie, on achète l'option et on vend la copie. **Cet écart survit-il aux coûts ?**"""
    if changed:
        text += f"\n\n**Attention :** cette page utilise d'autres réglages que l'exemple : {join(changed)}."
    return text


def verdict(simulated, real):
    """La réponse en une phrase. Chaque résultat est un gain moyen et sa marge d'erreur, ou None s'il manque."""
    if simulated[0] <= simulated[1]:
        return "**L'avantage ne survit pas aux coûts, même dans la simulation.**"
    start = "**L'avantage survit aux coûts dans la simulation"
    if real is None:
        return f"{start}. Il reste à le voir sur de vrais cours.**"
    if real[0] > real[1]:
        return f"{start} comme sur de vrais cours.** Mais rien ne dit qu'une vraie cote serait aussi basse."
    if real[0] < -real[1]:
        return f"{start}, mais pas sur de vrais cours.**"
    return f"{start}, mais rien ne le montre sur de vrais cours.**"


def summary_part(trade, decision, gain, limits, real):
    """Le verdict, les trois gains à comparer, et ce qu'il faut en retenir."""
    interest = np.exp(trade["rate"] * trade["years"])
    draws = f"Simulation : {number(trade['draws'])} cours inventés"
    rows = [
        ["Annoncé par le signal, intérêts compris", cents(decision.net * interest), ""],
        [draws, cents(gain["Gain"]), about(gain["Marge"])],
    ]
    found = None
    if real is not None and "Écart nécessaire" in real:
        result, dates = real["Résultat"], real["Options"].index
        found = result["Gain"], result["Marge"]
        name = f"Vrais cours : {result['Options']} options de {dates[0].year} à {dates[-1].year}"
        rows.append([name, cents(found[0]), about(found[1])])

    if decision.gap > 0:
        share = sum(decision.costs.values()) / decision.gap
        eaten = f"prennent {percent(share)} de l'écart" if share < 1 else "dépassent l'écart"
        lines = [
            f"**Les coûts {eaten}.** L'option cote {number(100 * decision.gap, 1)} centimes de moins que sa copie. "
            f"Une fois les coûts prévus payés, il reste {cents(decision.net)}.",
            "**La cote est inventée, et elle nous avantage.** Avec de vraies cotes, sur un grand indice américain, "
            "cette même position a perdu de l'argent en moyenne (partie 6).",
        ]
    else:
        lines = ["**L'option ne cote pas moins cher que sa copie.** Il n'y a donc pas d'écart à gagner."]
    risk = "est petit devant le risque" if 0 < gain["Gain"] < gain["Incertitude"] else "n'est jamais sûr"
    spread = number(100 * gain["Incertitude"])
    lines.append(f"**Le gain {risk}.** D'un cours inventé à l'autre, il varie d'environ {spread} centimes.")
    needed = next(limit["Seuil"] for name, limit in limits["Seuils"].items() if "réalisée" in name)
    if needed is not None:
        lines.append(
            f"**Tout repose sur une prévision.** La stratégie gagne si l'action bouge de plus de {short(needed)} % par "
            f"an. On en prévoit {short(100 * trade['volatility'])}. Il faut donc mieux prévoir que la cote."
        )
    return f"""## Le verdict

{verdict((gain["Gain"], gain["Marge"]), found)}

{table("lrr", ["Gain net moyen pour une option", "Centimes", "Marge d'erreur"], rows)}

La marge d'erreur mesure la part du hasard : 9 fois sur 10, il crée un écart plus petit qu'elle.

{bullets(lines)}"""


def option_part(trade, decision):
    """L'option, sa copie, les grecques et la volatilité que la cote suppose."""
    option = {name: trade[name] for name in OPTION}
    known = {name: value for name, value in option.items() if name != "volatility"}
    now = greeks(**option, kind=trade["kind"])
    shares, loan = copy_today(**option, kind=trade["kind"])
    held, money, price = euros(abs(shares) * trade["stock"], 2), euros(abs(loan), 2), euros(now.price, 2)
    if trade["kind"] == "call":
        right, copy = "d'acheter", f"{number(shares, 4)} action, et {money} empruntés"
        why = f"{held} d'actions, moins l'argent emprunté : c'est le juste prix"
    else:
        right, copy = "de vendre", f"{number(-shares, 4)} action vendue, et {money} placés"
        why = f"Cet argent, moins {held} d'actions vendues : c'est le juste prix"
    try:
        implied = f"{number(100 * implied_volatility(decision.quote, **known, kind=trade['kind']), 1)} %"
    except ValueError:  # quand la volatilité ne change presque rien au prix, on ne peut pas la retrouver
        implied = "impossible à dire"
    expected = short(100 * trade["volatility"])
    rows = [
        ["Juste prix", price, "Ce que coûte la copie, avec la volatilité prévue"],
        ["Copie", copy, why],
        ["Cote inventée", euros(decision.quote, 2), "Le prix affiché, au milieu de la fourchette"],
        ["Volatilité implicite", implied, f"Celle que la cote suppose. On prévoit {expected} %"],
        ["Delta", number(now.delta, 4), "De combien l'option change si l'action prend 1 €. C'est la part d'action"],
        ["Gamma", number(now.gamma, 4), "De combien delta change si l'action prend 1 €"],
        ["Thêta", euros(now.theta / DAYS, 3), "De combien l'option change quand un jour de bourse passe"],
        ["Vega", euros(now.vega / 100, 2), "De combien elle change si la volatilité prend un point"],
        ["Rhô", euros(now.rho / 100, 2), "De combien elle change si le taux prend un point"],
    ]
    days = number(trading_days(trade["years"]))
    return f"""## 1. L'option et sa copie

L'option donne le droit {right} une action à {euros(trade["strike"], 2)} dans {days} jours de bourse. L'action vaut \
{euros(trade["stock"], 2)} aujourd'hui.

{table("lrl", ["", "Valeur", "En mots simples"], rows)}

![Delta, gamma, thêta et vega de l'option, selon le prix de l'action](figures/etape_6_grecques.png)"""


def signal_part(decision):
    """La décision d'entrer, et chaque coût prévu."""
    rows = [["Écart entre la copie et la cote", cents(decision.gap)]]
    rows += [[name, cents(-cost)] for name, cost in decision.costs.items()]
    rows += [["**Il reste**", f"**{cents(decision.net)}**"]]
    choice = "on achète l'option et on vend sa copie" if decision.enter else "on ne fait rien"
    then = "" if decision.enter else " La suite montre ce qui se serait passé en achetant quand même."
    return f"""## 2. Le signal : faut-il entrer ?

On entre seulement si l'option cote moins cher que sa copie, **coûts compris**. En centimes, pour une option :

{table("lr", ["", "Centimes"], rows)}

Les nombres sont arrondis après le calcul : en les additionnant à la main, on peut tomber un peu à côté.

**Décision : {choice}.**{then}"""


def gain_part(trade, gain):
    """D'où vient le gain, et ce qui se passe quand on peut sortir plus tôt."""
    rows = [[name, cents(value), WORDS[name]] for name, value in gain["Morceaux"].items()]
    rows += [["**Gain net**", f"**{cents(gain['Gain'])}**", f"À {about(gain['Marge'], sign='')} près"]]
    rhythm = say_rhythm(1 / trade["rhythm"], trading_days(trade["years"]))
    then = "on ne refait jamais la copie" if rhythm == "jamais" else f"on refait la copie {rhythm}"
    if trade["catch_up"] is None:
        end = "et on garde la position jusqu'à la fin."
    else:
        end = (
            f"et la cote rattrape la moitié de son retard tous les {short(trade['catch_up'])} jours : on vend l'option "
            f"dès que la garder ne rapporte plus rien, au bout de {number(gain['Jours'])} jours en moyenne."
        )
    text = f"""## 3. D'où vient le gain

**Le premier jour.** {gain["Départ"]}

**Ensuite,** {then}, {end} En moyenne, pour une option :

![Les morceaux du gain, puis le gain cumulé jour après jour](figures/etape_8_gain.png)

{table("lrl", ["Morceau", "Centimes", "En mots simples"], rows)}

La position gagne de l'argent dans {percent(gain["Gagnants"])} des cas."""
    if "Sortie" not in gain:
        return text
    out = gain["Sortie"]
    return f"""{text}

**Et si la cote se corrigeait ?** Supposons qu'elle rattrape la moitié de son retard tous les {replication.CATCH_UP} \
jours. On vend alors l'option dès que la garder ne rapporte plus rien, au bout de {number(out["Jours"])} jours en \
moyenne. Le gain est de {cents(out["Gain"])} centimes ({about(out["Marge"])}), et il varie d'environ \
{number(100 * out["Incertitude"])} centimes au lieu de {number(100 * gain["Incertitude"])}."""


def limits_part(trade, limits):
    """Les seuils, et le meilleur rythme."""
    rows = []
    for name, limit in limits["Seuils"].items():
        margin = "" if limit["Marge"] is None else f"± {short(limit['Marge'], digits=1)}"
        rows.append([name, short(limit["Exemple"]), short(limit["Seuil"]), margin, limit["Gagne"]])
    return f"""## 4. Où la stratégie cesse de gagner

On change un réglage à la fois. Le seuil est la valeur où le gain net moyen passe par zéro. L'écart de volatilité est \
la différence entre notre prévision et la volatilité que la cote suppose.

![Le gain net moyen selon chaque réglage, avec le seuil où il passe par zéro](figures/etape_9_seuils.png)

{table("lrrrl", ["Réglage", "Ici", "Seuil", "Marge", "La stratégie gagne"], rows)}

- **Ce que le signal voit :** la cote, le rythme et les coûts. Il refuse d'entrer au-delà de ces seuils.
- **Ce qu'il ne voit pas :** de combien l'action bougera vraiment, et ses sauts. Le vrai risque est là.
- **Les sauts remplacent ici une partie des petits mouvements :** la volatilité totale ne change pas. Des sauts en \
plus aideraient au contraire une option achetée.

![Selon le rythme : les coûts, l'incertitude, et le gain divisé par cette incertitude](figures/etape_9_rythme.png)

{rhythm_text(limits["Rythmes"], limits["Meilleur"], trading_days(trade["years"]))}"""


def rhythm_text(table, best, days):
    """Le meilleur rythme, et ceux qui font presque aussi bien."""
    if best is None:
        return "**Aucun rythme ne gagne en moyenne.** Refaire la copie plus ou moins souvent ne sauve pas la stratégie."
    ratios = table["Gain / incertitude"].sort_index(ascending=False)
    near = ratios[ratios > 0.9 * ratios[best]].index.drop(best)
    also = f" Presque aussi bien : {join([say_rhythm(rhythm, days) for rhythm in near])}." if len(near) else ""
    return (
        f"**Meilleur compromis : {say_rhythm(best, days)}.** C'est là que le gain moyen est le plus grand par rapport "
        f"à son incertitude.{also} Plus souvent, les coûts mangent le gain. Plus rarement, la copie suit mal."
    )


def settings_part(trade):
    """Tous les réglages, puis les hypothèses du calcul, puis la commande."""
    rows = [[f"`{written(name, trade[name])}`", words] for name, words in HELP.items()]
    return f"""## Les réglages

Tous sont inventés, pour servir d'exemple :

{table("ll", ["Réglage", "Ce que c'est"], rows)}

## Les hypothèses

- **Aucune vraie cote d'option.** C'est la plus grande limite : rien ici ne dit que de telles options existent.
- **Les cours inventés** ont une volatilité qui ne change pas. L'action y rapporte en moyenne autant que l'argent sans \
risque.
- **La caisse rapporte le taux sans risque en entier,** même l'argent des actions vendues. Un courtier peut en garder \
une partie, et demander un dépôt de garantie : ce n'est pas compté.
- **On peut acheter ou vendre un petit morceau d'action,** sans limite et sans faire bouger les prix.
- **Les coûts sont les mêmes de 1976 à 2025.** Ils étaient sans doute plus élevés autrefois.
- **Les dividendes** des vrais cours sont comptés comme s'ils étaient aussitôt replacés dans les actions.
- **L'option est européenne :** on ne s'en sert que le dernier jour. Les impôts ne sont pas comptés.

## Relancer

```bash
uv run python report.py
```

Pour changer un réglage, écris-le après la commande, par exemple `uv run python report.py --kind put --strike 95`. \
Cette page et ses images sont alors remplacées. Pour retrouver l'exemple, relance la commande seule.

Attention : à force d'essayer des réglages sur les vrais cours, l'un d'eux finit par gagner par hasard."""


def main(arguments=None):
    trade, path = read_settings(arguments)
    changed = [f"`{written(name, trade[name])}`" for name in HELP if trade[name] != TRADE[name]]
    results = []
    for step in (entry, replication, thresholds):
        print(f"\n{step.__doc__}\n")
        results.append(step.main(trade))
    decision, gain, limits = results
    draw(**{name: trade[name] for name in OPTION}, kind=trade["kind"])

    print(f"\n{history.__doc__}\n")
    real, problem = None, ""
    try:
        returns = load_market(path, trade["years"])
    except (FileNotFoundError, ValueError) as error:  # sans ces données, le reste du rapport garde tout son sens
        problem = str(error)
        print(problem)
    else:
        real = history.main(trade, returns)

    parts = [
        start_part(changed),
        summary_part(trade, decision, gain, limits, real),
        option_part(trade, decision),
        signal_part(decision),
        gain_part(trade, gain),
        limits_part(trade, limits),
        history_part(trade, changed, real, problem),
        life_part(limits),
        settings_part(trade),
    ]
    file = charts.FOLDER.parent / "rapport.md"
    file.write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    print(f"\nRapport enregistré : {file.name}")


if __name__ == "__main__":
    main()
