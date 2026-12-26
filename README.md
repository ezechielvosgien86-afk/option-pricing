# Combien vaut une option ? Son prix, calculé de trois façons

Un petit projet de finance quantitative (la finance par le calcul), en Python. Il calcule le prix d'une option avec un arbre, avec la formule de Black-Scholes, puis avec un million de tirages au hasard. Il essaie ensuite une stratégie, sans aucun ordre réel : acheter une option trop bon marché et vendre sa copie. Les nombres de départ sont inventés, et un seul test utilise de vrais cours. Je l'ai fait pour apprendre, avec une IA qui a écrit le code.

## La question

Une **option** est un contrat sur une action. Ici, elle donne le droit d'acheter cette action à un prix fixé d'avance, à une date fixée. C'est un droit, pas une obligation.

L'exemple suivi dans tout le projet :

| | Valeur | En mots simples |
|---|---:|---|
| Action | 100 € | Son prix aujourd'hui |
| Prix fixé d'avance | 100 € | Dans le métier, on dit « prix d'exercice » |
| Durée | 1 an | On ne peut se servir de l'option que le dernier jour : on dit qu'elle est « européenne » |
| Taux | 5 % par an | Ce que rapporte l'argent placé sans risque. Les intérêts s'ajoutent à chaque instant : en un an, 100 € deviennent 105,13 € |
| Volatilité | 20 % par an | L'ampleur habituelle des hausses et des baisses de l'action |

Si l'action finit à 120 €, on paie 100 € ce qui en vaut 120 : l'option rapporte 20 €. Si elle finit à 70 €, on ne se sert pas de l'option : elle rapporte 0 €, et non -30 €.

![Ce que rapporte l'option le dernier jour : 0 € tant que l'action finit sous 100 €, puis 1 € de plus pour chaque euro au-dessus.](figures/etape_1_option.png)

Le dernier jour, ce droit peut donc rapporter de l'argent, mais jamais en faire perdre. Il vaut quelque chose. **Combien faut-il le payer aujourd'hui ?**

## La réponse

**10,45 €. Les trois façons de calculer tombent d'accord, à moins d'un centime près.**

| Façon de calculer | Prix | Écart avec la formule |
|---|---:|---:|
| Formule de Black-Scholes | 10,45 € | |
| Arbre de 1 000 pas | 10,45 € | -0,2 centime |
| Un million de tirages au hasard | 10,45 € | -0,3 centime |

**Cet accord était attendu.** Les trois partent des mêmes hypothèses, et la théorie dit qu'elles se rejoignent. Ce n'est donc pas une découverte : cela montre seulement que les calculs se tiennent.

**Ce n'est pas le prix qu'on verrait en bourse.** Le calcul simplifie la réalité : voir « Les limites ».

## Avec d'autres réglages

Un seul réglage change à la fois, par rapport à l'exemple. Les écarts avec la formule et la marge d'erreur sont en centimes. Les écarts sont calculés avant d'arrondir les prix.

| Réglage | Formule | Arbre | Tirages | Écart de l'arbre | Écart des tirages | Marge d'erreur |
|---|---:|---:|---:|---:|---:|---:|
| **L'exemple** | 10,45 € | 10,45 € | 10,45 € | -0,2 | -0,3 | ± 2,4 |
| Durée de 3 mois | 4,61 € | 4,61 € | 4,61 € | -0,1 | -0,2 | ± 1,1 |
| Durée de 2 ans | 16,13 € | 16,12 € | 16,12 € | -0,3 | -0,3 | ± 3,7 |
| Volatilité de 10 % | 6,80 € | 6,80 € | 6,80 € | -0,1 | -0,2 | ± 1,3 |
| Volatilité de 40 % | 18,02 € | 18,02 € | 18,03 € | -0,4 | +0,3 | ± 5,2 |
| Prix fixé à 80 € | 24,59 € | 24,59 € | 24,59 € | 0,0 | -0,2 | ± 3,2 |
| Prix fixé à 120 € | 3,25 € | 3,25 € | 3,25 € | +0,1 | +0,5 | ± 1,4 |

- **Plus de volatilité ou plus de temps : l'option vaut plus cher.** L'action peut monter plus haut, et une baisse plus forte ne coûte rien de plus : l'option rapporte 0 € dans tous ces cas. Avec plus de temps, on paie aussi l'action plus tard, et l'argent rapporte en attendant.
- **Un prix fixé plus bas : l'option vaut plus cher aussi.** Le droit d'acheter à 80 € vaut mieux que le droit d'acheter à 100 €.
- **La marge d'erreur** mesure la part du hasard dans les tirages : 9 fois sur 10, le hasard seul crée un écart plus petit qu'elle. Ici, l'écart est plus petit qu'elle dans les sept cas. Mais les sept utilisent les mêmes tirages : ce ne sont pas sept preuves séparées.

## Les trois façons, en mots simples

### 1. L'arbre : copier l'option

On découpe l'année en petits pas. À chaque pas, l'action monte ou baisse, et c'est tout.

Prenons un seul pas, sans intérêts : l'action passe de 100 € à 120 € ou à 80 €. On achète la moitié d'une action, soit 50 €, en empruntant 40 €. À la fin :

| | L'action monte à 120 € | L'action baisse à 80 € |
|---|---:|---:|
| La moitié d'action vaut | 60 € | 40 € |
| On rembourse | 40 € | 40 € |
| **Il reste** | **20 €** | **0 €** |
| **L'option rapporte** | **20 €** | **0 €** |

Dans les deux cas, il reste exactement ce que rapporte l'option : on l'a copiée. Cette copie coûte 50 - 40 = 10 € aujourd'hui, donc l'option doit valoir 10 € aussi. Sinon, on achèterait la moins chère des deux, on vendrait l'autre, et on gagnerait de l'argent sans risque.

Le plus surprenant : on n'a jamais eu besoin de savoir si l'action a beaucoup ou peu de chances de monter.

Avec plusieurs pas, on part du dernier jour, où l'on sait ce que rapporte l'option. Puis on refait une copie dans chaque case, de droite à gauche, jusqu'à aujourd'hui.

![Un arbre de trois pas. Le dernier jour, l'action vaut de 70,72 € à 141,40 €. En remontant jusqu'à aujourd'hui, l'option vaut 11,04 €.](figures/etape_2_arbre.png)

Trois pas donnent 11,04 €. Avec 1 000 pas, on trouve 10,45 €.

### 2. La formule de Black-Scholes : la copie en un seul calcul

Fischer Black et Myron Scholes ont publié cette formule en 1973. Elle donne directement la copie à faire aujourd'hui : 0,6368 action, soit 63,68 €, et 53,23 € empruntés. L'option vaut la différence : 63,68 - 53,23 = 10,45 €.

![Le prix de l'option un an avant la fin, selon le prix de l'action : il reste toujours au-dessus de ce que l'option rapporterait le dernier jour. Avec une action à 100 €, elle vaut 10,45 €.](figures/etape_3_formule.png)

La courbe orange est au-dessus de la bleue : un an avant la fin, l'option vaut plus que ce qu'elle rapporterait tout de suite. L'action a encore le temps de monter. Et si elle baisse, on ne perd que le prix payé pour l'option.

### 3. Les tirages au hasard : faire la moyenne

On invente un million de fins possibles pour l'action. Dans chacune, on regarde ce que rapporte l'option, puis on fait la moyenne. Dans le métier, on dit « méthode de Monte-Carlo ».

![Un million de prix possibles de l'action, tirés au hasard. Dans 44 % des tirages, l'option rapporte 0 €. Dans les 56 % restants, elle rapporte 19,63 € en moyenne.](figures/etape_4_tirages.png)

Il faut deux précautions :

- **On imagine une action qui rapporte en moyenne autant que l'argent sans risque.** On en a le droit, car l'arbre l'a montré : les chances de hausse ne changent pas le prix de l'option.
- **On ramène la moyenne en euros d'aujourd'hui.** 1 € reçu dans un an vaut environ 0,95 € maintenant, car 0,95 € placés à 5 % deviennent environ 1 €.

### Plus on calcule, plus on s'approche

Pour l'arbre, on ajoute des pas :

| Arbre | Prix | Écart avec la formule |
|---:|---:|---:|
| 1 pas | 12,16 € | +171,2 centimes |
| 10 pas | 10,25 € | -19,7 centimes |
| 100 pas | 10,43 € | -2,0 centimes |
| 1 000 pas | 10,45 € | -0,2 centime |

Pour les tirages, on en ajoute aussi. La marge d'erreur est en centimes :

| Tirages | Prix | Écart avec la formule | Marge d'erreur |
|---:|---:|---:|---:|
| 100 | 11,32 € | +87,4 centimes | ± 284,1 |
| 10 000 | 10,54 € | +8,6 centimes | ± 24,0 |
| 1 000 000 | 10,45 € | -0,3 centime | ± 2,4 |

![En haut, le prix de l'arbre zigzague autour de 10,45 €, de moins en moins fort, de 1 à 50 pas. En bas, la moyenne des tirages s'approche de 10,45 € et sa marge d'erreur rétrécit, de 1 000 à 1 000 000 de tirages.](figures/etape_5_comparaison.png)

Le prix de l'arbre zigzague autour de la formule, de moins en moins fort. Pour les tirages, il faut être patient : diviser la marge d'erreur par 10 demande 100 fois plus de tirages.

## Une stratégie : acheter l'option, vendre sa copie

Une option et sa copie rapportent la même chose le dernier jour. Alors, **si l'option cote moins cher que sa copie, peut-on acheter l'une, vendre l'autre et garder l'écart ?** Le projet l'essaie en simulation.

L'exemple est inventé : une option de trois mois, dont la copie coûte 4,61 €, et qui cote 4,22 €. L'écart est de 39,3 centimes. Mais rien n'est gratuit : il y a des frais pour acheter l'option, pour refaire la copie tous les jours et pour emprunter les actions que l'on vend.

| Une fois les coûts payés, pour une option | Gain moyen | Marge d'erreur |
|---|---:|---:|
| Avec 20 000 cours inventés | +10,2 centimes | ± 0,5 |
| Sur le marché américain, de 1976 à 2025 | -6,0 centimes | ± 15,2 |

**En simulation, un quart de l'écart survit aux coûts. Sur de vrais cours, rien ne montre qu'il en reste quelque chose.** Le résultat dépend surtout d'une prévision : de combien l'action va bouger. Et la cote de l'option reste inventée, même dans la deuxième ligne : le projet n'a aucune vraie cote.

![Le gain net de 200 options, de 1976 à 2025. En haut, les plus grandes pertes viennent en 1988 et 2009. En bas, le gain suit l'erreur de prévision : il monte quand le marché a bougé plus que prévu.](figures/etape_10_vrais_cours.png)

**Tout le détail est dans [le rapport](rapport.md) :** quand entrer, d'où vient le gain, où la stratégie cesse de gagner, à quel rythme refaire la copie, et ce que disent des études sur de vraies options.

## Les limites

**Les trois façons partagent les mêmes hypothèses.** Si l'une d'elles est fausse, les trois prix sont faux ensemble, et leur accord ne le montre pas.

- **La volatilité ne change jamais**, et on la connaît d'avance. En vrai, elle change, et personne ne la connaît. Or elle compte beaucoup : quand elle passe de 20 à 40 %, le prix passe de 10,45 à 18,02 €.
- **L'action bouge sans à-coup.** Une chute brutale en une nuit n'existe pas dans ce calcul.
- **Refaire la copie ne coûte rien.** Il n'y a pas de frais, on peut acheter un tout petit morceau d'action, et le taux est le même pour emprunter et pour placer. La stratégie, elle, compte des frais.
- **L'action ne verse pas de dividendes** (l'argent que les entreprises donnent à leurs actionnaires).
- **On ne peut se servir de l'option que le dernier jour.** Les options utilisables à tout moment n'y sont pas. Les trois façons sont comparées pour le droit d'acheter (« call ») seulement. La stratégie accepte aussi le droit de vendre (« put »).
- **La marge d'erreur ne mesure que le hasard des tirages**, pas les défauts ci-dessus. Et elle devient trompeuse quand l'option n'a presque aucune chance de servir, car trop peu de tirages rapportent alors quelque chose. Avec un prix fixé à 250 € et 10 000 tirages, elle ne contient le prix de la formule qu'une fois sur 20 environ, au lieu de 9 fois sur 10.

Ce projet sert à apprendre. Ce n'est pas un conseil d'investissement.

## Les contrôles

- Chaque étape a ses tests, sur de petits exemples calculés à la main.
- La formule retrouve un exemple publié, dans le [mode d'emploi d'une calculatrice financière](https://www.manualslib.com/manual/257000/Hp-12c.html?page=201).
- Les prix ont été recalculés à part, sans ce code : en additionnant toutes les fins possibles de l'action, chacune selon ses chances, et en comptant tous les chemins de l'arbre.
- La stratégie aussi a été recalculée à part, avec d'autres tirages. Et un test change la suite des cours, pour vérifier qu'aucune décision n'utilise un prix futur.
- Le hasard part toujours du même nombre, 2026, pour que chacun retrouve les mêmes tirages. Ce nombre a été choisi avant de voir le moindre résultat.

## Les sources

**Les vrais cours :** [bibliothèque de Kenneth R. French](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html), université Dartmouth, fichier « Fama/French 3 Factors [Daily] ». Les données appartiennent à Eugene F. Fama et Kenneth R. French.

Les articles où ces méthodes ont été publiées :

- **La formule :** Black et Scholes (1973), [The Pricing of Options and Corporate Liabilities](https://doi.org/10.1086/260062), *Journal of Political Economy*, 81(3), 637-654.
- **L'arbre :** Cox, Ross et Rubinstein (1979), [Option pricing: A simplified approach](https://doi.org/10.1016/0304-405X%2879%2990015-1), *Journal of Financial Economics*, 7(3), 229-263.
- **Les tirages :** Boyle (1977), [Options: A Monte Carlo approach](https://doi.org/10.1016/0304-405X%2877%2990005-8), *Journal of Financial Economics*, 4(3), 323-338.

## Relancer le projet

Il faut [uv](https://docs.astral.sh/uv/), qui installe tout seul Python et les bibliothèques. Télécharge ce dossier, ouvre un terminal dedans, puis lance :

```bash
uv run python main.py
```

Le programme affiche les tableaux des trois prix et redessine leurs images dans `figures/`. On peut aussi lancer une seule étape, par exemple `uv run python tree.py`.

Pour lancer la stratégie et réécrire [le rapport](rapport.md) :

```bash
uv run python report.py
```

Les vrais cours ne sont pas dans ce dossier. Ils viennent du [projet sur le suivi de tendance](https://github.com/ezechielvosgien86-afk/trend-following-backtest). Range-le à côté de celui-ci, dans un dossier nommé `trend-following-backtest`, et lance-le une fois : il les télécharge. Sans eux, le rapport s'écrit quand même, sans ce test.

Pour lancer les tests :

```bash
uv run pytest
```

| Fichier | Rôle |
|---|---|
| `option.py` | Étape 1 : l'exemple, et ce que rapporte l'option le dernier jour |
| `tree.py` | Étape 2 : l'arbre |
| `black_scholes.py` | Étape 3 : la formule |
| `simulation.py` | Étape 4 : les tirages au hasard et leur marge d'erreur |
| `main.py` | Étape 5 : lance les quatre premières, et compare les trois prix |
| `greeks.py` | Étape 6 : ce qui fait bouger le prix de l'option |
| `entry.py` | Étape 7 : faut-il entrer, coûts compris ? |
| `paths.py`, `replication.py` | Étape 8 : des cours inventés jour après jour, et la position tenue jusqu'à la fin |
| `thresholds.py` | Étape 9 : où la stratégie cesse de gagner |
| `history.py` | Étape 10 : la stratégie sur de vrais cours |
| `report.py`, `market_report.py` | Le rapport : lance les étapes 6 à 10, puis écrit `rapport.md` |
| `settings.py`, `wording.py` | Les réglages que l'on peut changer, et la mise en forme du rapport |
| `charts.py`, `strategy_charts.py` | Les graphiques |
| `tests/` | De petits exemples, vérifiables à la main, et les programmes entiers |

## Licence

Le code, cette page, le rapport et les images sont sous [licence MIT](LICENSE). Les données de Kenneth R. French n'en font pas partie : leurs auteurs permettent d'en tirer des statistiques et des graphiques, mais pas de les redistribuer.
