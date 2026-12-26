# Acheter l'option, vendre sa copie : le rapport

Tout est simulé : aucun ordre réel. L'option, sa cote et les coûts sont inventés. C'est le programme `report.py` qui écrit cette page.

Une option et sa **copie** (des actions, et de l'argent emprunté ou placé) rapportent la même chose le dernier jour. Si l'option cote moins cher que sa copie, on achète l'option et on vend la copie. **Cet écart survit-il aux coûts ?**

## Le verdict

**L'avantage survit aux coûts dans la simulation, mais rien ne le montre sur de vrais cours.**

| Gain net moyen pour une option | Centimes | Marge d'erreur |
|---|---:|---:|
| Annoncé par le signal, intérêts compris | +10,1 |  |
| Simulation : 20 000 cours inventés | +10,2 | ± 0,5 |
| Vrais cours : 200 options de 1976 à 2025 | -6,0 | ± 15,2 |

La marge d'erreur mesure la part du hasard : 9 fois sur 10, il crée un écart plus petit qu'elle.

- **Les coûts prennent 75 % de l'écart.** L'option cote 39,3 centimes de moins que sa copie. Une fois les coûts prévus payés, il reste +10,0.
- **La cote est inventée, et elle nous avantage.** Avec de vraies cotes, sur un grand indice américain, cette même position a perdu de l'argent en moyenne (partie 6).
- **Le gain est petit devant le risque.** D'un cours inventé à l'autre, il varie d'environ 44 centimes.
- **Tout repose sur une prévision.** La stratégie gagne si l'action bouge de plus de 19,5 % par an. On en prévoit 20. Il faut donc mieux prévoir que la cote.

## 1. L'option et sa copie

L'option donne le droit d'acheter une action à 100,00 € dans 63 jours de bourse. L'action vaut 100,00 € aujourd'hui.

|  | Valeur | En mots simples |
|---|---:|---|
| Juste prix | 4,61 € | Ce que coûte la copie, avec la volatilité prévue |
| Copie | 0,5695 action, et 52,33 € empruntés | 56,95 € d'actions, moins l'argent emprunté : c'est le juste prix |
| Cote inventée | 4,22 € | Le prix affiché, au milieu de la fourchette |
| Volatilité implicite | 18,0 % | Celle que la cote suppose. On prévoit 20 % |
| Delta | 0,5695 | De combien l'option change si l'action prend 1 €. C'est la part d'action |
| Gamma | 0,0393 | De combien delta change si l'action prend 1 € |
| Thêta | -0,042 € | De combien l'option change quand un jour de bourse passe |
| Vega | 0,20 € | De combien elle change si la volatilité prend un point |
| Rhô | 0,13 € | De combien elle change si le taux prend un point |

![Delta, gamma, thêta et vega de l'option, selon le prix de l'action](figures/etape_6_grecques.png)

## 2. Le signal : faut-il entrer ?

On entre seulement si l'option cote moins cher que sa copie, **coûts compris**. En centimes, pour une option :

|  | Centimes |
|---|---:|
| Écart entre la copie et la cote | +39,3 |
| Fourchette de l'option | -4,2 |
| Premières actions | -2,8 |
| Rebalancements | -12,2 |
| Dernières actions | -2,8 |
| Emprunt des actions | -7,1 |
| **Il reste** | **+10,0** |

Les nombres sont arrondis après le calcul : en les additionnant à la main, on peut tomber un peu à côté.

**Décision : on achète l'option et on vend sa copie.**

## 3. D'où vient le gain

**Le premier jour.** On achète l'option et on vend 0,5695 action. Il reste 52,65 € en caisse, qui rapportent des intérêts.

**Ensuite,** on refait la copie tous les jours, et on garde la position jusqu'à la fin. En moyenne, pour une option :

![Les morceaux du gain, puis le gain cumulé jour après jour](figures/etape_8_gain.png)

| Morceau | Centimes | En mots simples |
|---|---:|---|
| Écart initial | +39,3 | Le juste prix de l'option, moins sa cote |
| Gamma | +198,4 | Chaque mouvement de l'action rapporte, à la hausse comme à la baisse |
| Thêta | -263,9 | Chaque jour qui passe use l'option |
| Vega | 0,0 | L'effet d'un changement de la volatilité prévue, ou de la cote si l'on sort avant la fin |
| Financement | +59,1 | Les intérêts de la caisse, moins les frais d'emprunt des actions |
| Coûts | -22,4 | La fourchette de l'option, et chaque achat ou vente d'actions |
| Résidu | -0,2 | Ce que les grecques n'expliquent pas |
| **Gain net** | **+10,2** | À 0,5 près |

La position gagne de l'argent dans 61 % des cas.

**Et si la cote se corrigeait ?** Supposons qu'elle rattrape la moitié de son retard tous les 10 jours. On vend alors l'option dès que la garder ne rapporte plus rien, au bout de 18 jours en moyenne. Le gain est de +10,4 centimes (± 0,2), et il varie d'environ 18 centimes au lieu de 44.

## 4. Où la stratégie cesse de gagner

On change un réglage à la fois. Le seuil est la valeur où le gain net moyen passe par zéro. L'écart de volatilité est la différence entre notre prévision et la volatilité que la cote suppose.

![Le gain net moyen selon chaque réglage, avec le seuil où il passe par zéro](figures/etape_9_seuils.png)

| Réglage | Ici | Seuil | Marge | La stratégie gagne |
|---|---:|---:|---:|---|
| Écart de volatilité au départ (points) | 2 | 1,49 | ± 0,03 | au-dessus |
| Volatilité réalisée (% par an) | 20 | 19,5 | ± 0,03 | au-dessus |
| Rebalancements (par jour) | 1 | 3,23 | ± 0,09 | en dessous |
| Coût des actions (% du montant) | 0,05 | 0,0778 | ± 0,001 | en dessous |
| Fourchette de l'option (% de sa cote) | 2 | 6,77 | ± 0,2 | en dessous |
| Emprunt des actions (% par an) | 0,5 | 1,21 | ± 0,04 | en dessous |
| Sauts de 10 % (par an) | 0 | 1,25 | ± 0,2 | en dessous |

- **Ce que le signal voit :** la cote, le rythme et les coûts. Il refuse d'entrer au-delà de ces seuils.
- **Ce qu'il ne voit pas :** de combien l'action bougera vraiment, et ses sauts. Le vrai risque est là.
- **Les sauts remplacent ici une partie des petits mouvements :** la volatilité totale ne change pas. Des sauts en plus aideraient au contraire une option achetée.

![Selon le rythme : les coûts, l'incertitude, et le gain divisé par cette incertitude](figures/etape_9_rythme.png)

**Meilleur compromis : tous les jours.** C'est là que le gain moyen est le plus grand par rapport à son incertitude. Presque aussi bien : tous les 2 jours et tous les 3 jours. Plus souvent, les coûts mangent le gain. Plus rarement, la copie suit mal.

## 5. Sur de vrais cours

On rejoue la stratégie sur la bourse américaine, avec les rendements quotidiens de la [bibliothèque de Kenneth R. French](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html). Les règles ont été écrites avant de regarder les résultats :

- La première moitié, jusqu'en 1975, sert seulement à choisir comment prévoir la volatilité. Celle des 252 derniers jours se trompe le moins : de 6,7 points en général.
- La seconde moitié sert seulement à vérifier : 200 options de 63 jours, l'une après l'autre, de 1976 à 2025.
- **La cote reste inventée :** 2 points de volatilité sous la prévision. On n'a aucun vrai prix d'option.

![Le gain net de chaque option selon sa date, puis selon l'erreur de prévision](figures/etape_10_vrais_cours.png)

**Résultat : -6,0 centimes par option, à 15,2 près.** Le signal en annonçait +10,3. On ne peut pas distinguer ce résultat de zéro.

- **Le gain suit l'erreur de prévision.** Les cinq plus grosses pertes viennent en 1988 et 2009 : la prévision y était trop haute de 21 points en moyenne.
- **Pour ne rien perdre en moyenne,** il aurait fallu 2,3 points d'écart (± 0,8).
- **Les pertes arrivent en série.** En regroupant les options voisines, la marge passe à ± 21,2.
- **Il faudrait environ 110 ans d'options** pour distinguer du hasard le petit gain annoncé.
- **Et avec un autre rythme ?** De « tous les jours » à « jamais », le gain moyen reste entre -6,0 et +31,0 centimes. Aucun de ces gains ne dépasse sa marge d'erreur.

### Un contrôle fait après coup : et si l'on prévoit mieux que la cote ?

Jusqu'ici, la cote suivait notre propre prévision. Imaginons qu'elle suive toujours les 252 derniers jours, moins 2 points, pendant que l'on regarde un autre passé. Le signal choisit alors certaines options et en refuse d'autres :

| Notre prévision | Options choisies | Leur gain net | Marge | Gain des options refusées |
|---|---:|---:|---:|---:|
| 21 derniers jours | 74 sur 200 | +66,3 | ± 31,8 | -48,1 |
| 63 derniers jours | 95 sur 200 | +31,3 | ± 23,0 | -36,8 |
| 126 derniers jours | 115 sur 200 | +30,9 | ± 18,4 | -52,4 |

Si les options choisies gagnent et les autres perdent, l'avantage vient d'**une meilleure prévision que celle de la cote**, et non de l'écart affiché. Mais cette cote lente est inventée : rien ne dit qu'une vraie cote tarderait autant.

### Un autre contrôle fait après coup : et avec un autre prix fixé ?

L'action est toujours à 100 € le jour de l'achat :

| Option | Achetées | Gain net | Marge |
|---|---:|---:|---:|
| Droit de vendre à 90 € | 198 | +31,3 | ± 15,1 |
| Droit de vendre à 95 € | 200 | +30,9 | ± 15,0 |
| Droit d'acheter à 100 € | 200 | -6,0 | ± 15,2 |
| Droit d'acheter à 105 € | 200 | -28,3 | ± 15,0 |
| Droit d'acheter à 110 € | 199 | -33,3 | ± 12,5 |

Un marché qui baisse bouge plus, et cela aide les options à prix fixé bas. Or la cote inventée suppose la même volatilité pour tous les prix fixés. Les vraies cotes, elles, en tiennent compte. Un exemple de 2021, sur l'indice S&P 500 : environ 22 % pour un droit de vendre 5 % sous le prix du jour, et 11 % pour un droit d'acheter 5 % au-dessus ([Cboe, 2021](https://www.cboe.com/insights/posts/dawn-of-a-new-era-brings-on-the-existence-of-skew)). **Un gain à prix fixé bas ne prouve donc rien.**

## 6. Et dans la vraie vie ?

Quelques études, pour situer ces résultats :

- **Acheter une option et vendre sa copie a plutôt fait perdre de l'argent.** Cette position a été étudiée avec de vraies cotes, sur l'indice S&P 500 (500 grandes entreprises américaines). Elle a perdu en moyenne : [Bakshi et Kapadia, 2003](https://doi.org/10.1093/rfs/hhg002).
- **La fourchette peut tout effacer.** Elle valait en moyenne 3,7 % du prix des options en janvier 2020, et 8,4 % en mars, pendant le krach : [bourse de New York, 2020](https://nyse.com/data-insights/q1-2020-options-review). Seuil ici : 6,77 %.
- **Emprunter des actions coûte souvent peu, mais pas toujours.** En 2000 et 2001, c'était 0,25 % par an en moyenne. Mais 9 % des actions coûtaient plus de 1 %, et 4,3 % en moyenne pour celles-là : [D'Avolio, 2002](https://doi.org/10.1016/S0304-405X%2802%2900206-4). Seuil ici : 1,21 %.
- **Certaines options semblent bien moins chères que d'autres.** Sur des actions séparées, acheter celles qui cotent bas par rapport à la volatilité passée, et vendre celles qui cotent haut, a rapporté en moyenne : [Goyal et Saretto, 2009](https://doi.org/10.1016/j.jfineco.2009.01.001). Le résumé ne dit pas ce qu'il en reste après les coûts.

De la première et de la dernière étude, seul le résumé a été lu.

## Les réglages

Tous sont inventés, pour servir d'exemple :

| Réglage | Ce que c'est |
|---|---|
| `--stock 100` | prix de l'action aujourd'hui, en euros |
| `--strike 100` | prix fixé d'avance, en euros |
| `--years 0.25` | durée de l'option, en années |
| `--rate 0.05` | taux sans risque, par an |
| `--volatility 0.2` | volatilité prévue, avec laquelle on fait la copie |
| `--quote-volatility 0.18` | volatilité à laquelle l'option cote |
| `--realized-volatility` | volatilité réalisée dans la simulation. Sans rien : autant que prévu |
| `--kind call` | call pour le droit d'acheter, put pour le droit de vendre |
| `--rhythm 1` | nombre de jours de bourse entre deux copies. 0.25 : quatre fois par jour |
| `--stock-cost 0.0005` | coût d'un achat ou d'une vente d'actions, en part du montant |
| `--option-spread 0.02` | fourchette de l'option (prix d'achat moins prix de vente), en part de sa cote |
| `--borrow 0.005` | frais d'emprunt des actions vendues, par an |
| `--jumps 0` | nombre moyen de sauts de prix par an, dans la simulation |
| `--jump-size 0.1` | ampleur habituelle d'un saut |
| `--catch-up` | nombre de jours pour que la cote rattrape la moitié de son retard. Sans rien : jamais |

## Les hypothèses

- **Aucune vraie cote d'option.** C'est la plus grande limite : rien ici ne dit que de telles options existent.
- **Les cours inventés** ont une volatilité qui ne change pas. L'action y rapporte en moyenne autant que l'argent sans risque.
- **La caisse rapporte le taux sans risque en entier,** même l'argent des actions vendues. Un courtier peut en garder une partie, et demander un dépôt de garantie : ce n'est pas compté.
- **On peut acheter ou vendre un petit morceau d'action,** sans limite et sans faire bouger les prix.
- **Les coûts sont les mêmes de 1976 à 2025.** Ils étaient sans doute plus élevés autrefois.
- **Les dividendes** des vrais cours sont comptés comme s'ils étaient aussitôt replacés dans les actions.
- **L'option est européenne :** on ne s'en sert que le dernier jour. Les impôts ne sont pas comptés.

## Relancer

```bash
uv run python report.py
```

Pour changer un réglage, écris-le après la commande, par exemple `uv run python report.py --kind put --strike 95`. Cette page et ses images sont alors remplacées. Pour retrouver l'exemple, relance la commande seule.

Attention : à force d'essayer des réglages sur les vrais cours, l'un d'eux finit par gagner par hasard.
