# Vérification des calculs à la main

Ces exemples se refont avec une calculatrice. Le résultat de l'application a été comparé à chaque fois. Les mêmes calculs ont aussi été refaits sur les données de l'application avec un programme séparé, qui n'utilise pas son code : les résultats sont identiques.

## Rendement, volatilité, ratio de Sharpe

Prix de cinq jours : 100 ; 102 ; 99,96 ; 104,958 ; 103,90842.

| Étape | Calcul | Résultat |
|---|---|---|
| Rendement d'un jour | 102 / 100 − 1 | 2 % |
| Les quatre rendements | | 2 %, −2 %, 5 %, −1 % |
| Moyenne | (2 − 2 + 5 − 1) / 4 | 1 % |
| Écarts à la moyenne, au carré | 1² + (−3)² + 4² + (−2)² | 30 |
| Écart type (division par n − 1) | √(30 / 3) | 3,162 % par jour |
| **Volatilité annuelle** | 3,162 % × √252 | **50,2 %** |
| **Ratio de Sharpe**, taux sans risque de 3 % | (1 % × 252 − 3 %) / 50,2 % | **4,96** |
| **Plus forte baisse** | 1 − 99,96 / 102 | **2 %** |

*Limite : quatre jours ne suffisent jamais. L'application affiche ces mesures sur une longue période, et la volatilité passée ne garantit pas la volatilité future.*

## Value at Risk et expected shortfall

Méthode historique, 95 %, un jour. Exemple de 21 résultats quotidiens : −300, −250, −200, −150, −100, −80, −60, −40, −20, 0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 120.

| Étape | Calcul | Résultat |
|---|---|---|
| Position du seuil de 5 % | (21 − 1) × 5 % | 1, donc le deuxième plus mauvais jour |
| **VaR 95 %** | | **250 $** |
| **Expected shortfall** | (300 + 250) / 2 | **275 $** |

*Lecture : 5 % des jours, la perte a dépassé la VaR. Elle ne dit pas de combien, d'où l'expected shortfall. Limite : la méthode suppose que l'avenir ressemble aux 250 derniers jours. Un krach absent de cette période n'est pas mesuré.*

## Concentration (indice de Herfindahl)

Trois positions de 50 %, 30 % et 20 % : 0,5² + 0,3² + 0,2² = **0,38**. Trois positions égales donneraient 0,33.

## Stress test : BIAT, scénario « Market crash »

Les actions perdent 40 % la première année, puis 10 % la deuxième. Montants en millions de dinars, comptes 2025.

| Étape | Calcul | Résultat |
|---|---|---|
| Résultat habituel avant impôt | 1 594,8 − 711,1 − 210,5 | 673,2 |
| Part gardée après impôt | 385,3 / 673,2 | 57,23 % |
| Année 1 : perte sur les actions | 1 471 × 40 % | 588,4 |
| Année 1 : bénéfice net | (673,2 − 588,4) × 57,23 % | 48,5 |
| Année 2 : perte sur les actions | 882,6 × 10 % | 88,26 |
| Année 2 : bénéfice net | (673,2 − 88,26) × 57,23 % | 334,8 |
| Année 3 : bénéfice net | 673,2 × 57,23 % | 385,3 |
| Capital gagné, la moitié du bénéfice étant distribuée | (48,5 + 334,8 + 385,3) / 2 | 384,3 |
| Ratio au départ | 3 135,5 / 19 839,9 | 15,8 % |
| **Ratio après le krach** | (3 135,5 + 384,3) / 19 839,9 | **17,7 %** |
| **Ratio sans choc** | (3 135,5 + 3 × 385,3 / 2) / 19 839,9 | **18,7 %** |

**Pourquoi le ratio monte-t-il après un krach ?** Une banque rentable garde une partie de son bénéfice pendant trois ans. L'effet du krach est l'écart avec la colonne *No shocks* : 17,7 % contre 18,7 %, soit environ **1 point de capital perdu**.

*Limite : les actifs pondérés par les risques restent fixes, les déposants ne partent pas, et certains chiffres sont estimés.*

## Prime d'assurance automobile

Conducteur de 35 ans, bonus-malus 60, voiture diesel de 5 ans, puissance 6, zone A. Les modèles appris sur les contrats réels donnent la fréquence et le coût moyen.

| Étape | Calcul | Résultat |
|---|---|---|
| Sinistres attendus sur un an | | 0,05719 |
| Coût moyen d'un sinistre | | 2 444,40 € |
| Coût attendu | 0,05719 × 2 444,40 | 139,80 € |
| Marge de sécurité de 5 % | 139,80 × 5 % | 6,99 € |
| **Prime** (20 % de frais, 5 % de bénéfice) | (139,80 + 6,99) / (1 − 0,20 − 0,05) | **195,71 €** |
| Probabilité d'avoir un sinistre | 1 − e^(−0,05719) | 5,6 % |

*Limite : les contrats sont français et anciens. Un nouvel apprentissage ou d'autres variables changent la prime.*

## Provisions d'assurance (Chain Ladder)

Paiements cumulés, une ligne par année de survenance.

| Année | Délai 0 | Délai 1 | Délai 2 | Délai 3 |
|---|---|---|---|---|
| 1 | 100 | 150 | 165 | 165 |
| 2 | 200 | 300 | 330 | |
| 3 | 100 | 150 | | |
| 4 | 300 | | | |

| Étape | Calcul | Résultat |
|---|---|---|
| Facteur du délai 0 au délai 1 | (150 + 300 + 150) / (100 + 200 + 100) | 1,5 |
| Facteur du délai 1 au délai 2 | (165 + 330) / (150 + 300) | 1,1 |
| Facteur du délai 2 au délai 3 | 165 / 165 | 1 |
| Année 3 : coût final | 150 × 1,1 × 1 | 165, donc 15 à garder |
| Année 4 : coût final | 300 × 1,5 × 1,1 × 1 | 495, donc 195 à garder |
| **Provision totale** | 15 + 195 | **210** |

L'exemple publié de Taylor et Ashe est aussi retrouvé : provision de 18 680 856, erreur type de Mack de 2 447 095.

*Limite : la méthode suppose que les paiements futurs suivent le rythme du passé.*
