# Conformité au cahier des charges

Comparaison de l'application avec les 108 exigences du PDF « Simulateur de Salle de Marché », sections 3 à 5. Les identifiants sont ceux du plan du projet. « Facultatif » signale ce que le PDF écrit avec « pourra ».

**Résultat pour R3.2 :** aucune exigence n'est manquante. 105 sont faites et 3 sont partielles, dont une seule obligatoire (UI-6). R3.1 avait une autre exigence obligatoire partielle, AD-4, corrigée dans R3.2.

## Écart assumé : le temps réel (UI-6)

Le PDF demande des informations en temps réel. L'application rejoue de vrais jours de marché passés comme s'ils étaient en direct : un nouveau prix toutes les cinq secondes, un jour de marché en deux minutes. L'interface l'écrit sur chaque page.

Deux raisons : le marché américain est fermé pendant une partie de la journée en Tunisie, et un flux de cotation en direct est payant ou limité. Le rejeu permet aussi de vivre plusieurs mois de marché en quelques heures. Les actualités gardent leur vraie date.

## Interface utilisateur (3.1)

| Exigence | Contenu | R3.1 | R3.2 | Où le voir |
|---|---|---|---|---|
| UI-1 | Interface conviviale et intuitive | Fait | Fait | Toutes les pages, aide, recherche avec / |
| UI-2 | Tableau de bord personnalisé | Fait | Fait | Overview, bouton Customise this page |
| UI-3 | Suivi du portefeuille virtuel | Fait | Fait | Portfolio |
| UI-4 | Positions ouvertes et fermées | Fait | Fait | Portfolio, deux onglets |
| UI-5 | Performances du portefeuille | Fait | Fait | Overview et Portfolio, comparaison avec le S&P 500 |
| UI-6 | Informations économiques et financières en temps réel | Partiel | Partiel | Markets, Economy, News. Vrais jours passés rejoués en direct : voir « Écart assumé » |
| UI-7 | Graphiques des données financières | Fait | Fait | Trading, page d'un actif, Economy |
| UI-8 | Indicateurs de performance et de risque | Fait | Fait | Portfolio, Portfolio risk |
| UI-9 | Espace des résultats de simulation et d'IA | Fait | Fait | Tests sauvegardés, AI Intelligence, journal de l'agent |

## Trading, risque, analyse (3.2)

| Exigence | Contenu | R3.1 | R3.2 | Où le voir |
|---|---|---|---|---|
| TR-1 | Ordres d'achat et de vente sur plusieurs actifs | Fait | Fait | Trading : 21 actifs, actions, obligations, matières premières, devises |
| TR-2 | Simulation de l'exécution | Fait | Fait | Écart de prix, slippage, commission, ordre à cours limité |
| TR-3 | Suivi des positions et des transactions | Fait | Fait | Portfolio |
| TR-4 | Gestion d'un portefeuille virtuel | Fait | Fait | Création, dépôt, renommage, remise à zéro |
| TR-5 | Historique des transactions | Fait | Fait | Orders and transactions, avec filtres |
| RK-1 | Évaluation du risque avant chaque transaction | Fait | Fait | Fenêtre Review : accepté, averti ou refusé |
| RK-2 | Indicateurs de risque | Fait | Fait | VaR, expected shortfall, volatilité, bêta, duration, Sharpe, perte maximale, concentration, corrélations |
| RK-3 | Stop-loss, take-profit, exposition, diversification | Fait | Fait | Automatic sale, limites 25 % / 60 % / 5 % |
| AN-1 | Analyse technique et fondamentale | Fait | Fait | Asset analysis |
| AN-2 | Données historiques et backtesting | Fait | Fait | Strategy tests |
| AN-3 | Test de stratégies | Fait | Fait | Quatre stratégies réglables |
| AN-4 | Comparaison des stratégies | Fait | Fait | Même période, mêmes coûts, tableau et courbes |

## Formation (3.3)

| Exigence | Contenu | R3.1 | R3.2 | Où le voir |
|---|---|---|---|---|
| LE-1 | Modules de formation interactifs | Fait | Fait | Learn hub (20 leçons), Courses (7 cours) |
| LE-2 | Explication des types d'actifs | Fait | Fait | Cours sur les actions, obligations, matières premières, devises |
| LE-3 | Exercices pratiques | Fait | Fait | Exercices notés sur un vrai portefeuille |
| LE-4 | Simulateurs de stratégies avancées | Fait | Fait | Strategy tests, test de l'agent sur le passé |
| LE-5 | Scénarios de marché | Fait | Fait | Market scenarios, cinq scénarios |
| LE-6 | Concours et défis | Fait | Fait | Challenges, classement |
| LE-7 | Suivi de la progression | Fait | Fait | Points, niveaux, série de jours |
| LE-8 | Évaluations et quiz | Fait | Fait | Quiz corrigés par le serveur |

## Intelligence artificielle (3.4)

| Exigence | Contenu | R3.1 | R3.2 | Où le voir |
|---|---|---|---|---|
| AI-1 | Analyse avancée, automatisation, prédiction | Fait | Fait | AI Intelligence |
| AI-2 | Prédiction des tendances (facultatif) | Fait | Fait | Predictions, à cinq jours |
| AI-3 | Recommandations automatiques fondées sur le ML | Fait | Fait | Recommendations : méthode de Markowitz et prédictions du modèle |
| AI-4 | Tendances et anomalies | Fait | Fait | Predictions, jours inhabituels (Isolation Forest) |
| AI-5 | ML pour la performance et le risque des actifs (facultatif) | Partiel | Partiel | Prédictions et jours inhabituels ; la volatilité et la VaR sont des formules, pas du ML |
| AG-1 | Agent qui décide d'acheter ou de vendre | Fait | Fait | Trading agent |
| AG-2 | L'agent lit l'historique et le marché (facultatif) | Fait | Fait | Prédictions, tendance, volatilité, nouvelles |
| AG-3 | Stratégies adaptées au marché (facultatif) | Fait | Fait | Trois stratégies selon l'état du S&P 500 |
| AG-4 | Décisions analysables et évaluables | Fait | Fait | Journal, Explain, note de l'utilisateur |
| SE-1 | Analyse automatique du sentiment des nouvelles | Fait | Fait | Sentiment, liste de mots financiers |
| SE-2 | Tendances émergentes (facultatif) | Partiel | Partiel | Tonalité moyenne par actif, sans évolution dans le temps |
| SE-3 | Sentiment dans l'aide à la décision (facultatif) | Fait | Fait | L'agent refuse un achat si les nouvelles sont négatives |

## Stress tests bancaires (3.5)

| Exigence | Contenu | R3.1 | R3.2 | Où le voir |
|---|---|---|---|---|
| ST-1 | Stress tests fondés sur l'IA | Fait | Fait | Bank stress tests |
| ST-2 | Définir ou générer des scénarios | Fait | Fait | Scenarios, Start from past crises |
| ST-3 à ST-10 | Les sept chocs, seuls ou ensemble | Fait | Fait | Huit scénarios prêts, dont la crise sévère |
| ST-11 | L'IA repère des scénarios pertinents (facultatif) | Fait | Fait | Scénarios tirés des pires années de la Banque mondiale |
| ST-12 | Deux catégories de banques | Fait | Fait | Trois banques de chaque catégorie |
| ST-13 | Analyse comparative des deux catégories | Fait | Fait | Conventional and non-conventional banks |
| ST-14 | Spécificités des modèles bancaires (facultatif) | Fait | Fait | Comptes participatifs, réserves, partenariats |
| ST-15 à ST-20 | Prévoir, expliquer, estimer, détecter, évaluer, comparer (facultatif) | Fait | Fait | Résultats d'un test |
| ST-21 | Comparer plusieurs modèles (facultatif) | Fait | Fait | Models, Bad loans : trois méthodes |
| ST-22 à ST-24 | Tableaux de bord, graphiques, indicateurs de risque | Fait | Fait | Résultats d'un test |
| ST-25 | Avant et après le scénario | Fait | Fait | Before and after ; R3.2 ajoute la colonne No shocks |
| ST-26 à ST-28 | Comparer scénarios, catégories et impact sur chaque indicateur | Fait | Fait | Trois tableaux du résultat |

## IA explicable (3.6)

| Exigence | Contenu | R3.1 | R3.2 | Où le voir |
|---|---|---|---|---|
| XA-1 à XA-5 | Variables, sens, facteurs de risque, caractéristiques | Fait | Fait | Explainable AI, valeurs SHAP |
| XA-6 à XA-11 | Explication des stress tests et les cinq questions du PDF | Fait | Fait | Why this result?, Why do two banks react differently? |
| XA-12 à XA-14 | Graphiques d'importance, contributions, tableaux | Fait | Fait | Explainable AI, Models |
| XA-15 | Comparaison entre scénarios | Fait | Fait | Every scenario on every indicator |
| XA-16 | Explications locales et globales | Fait | Fait | Un actif, puis tous les actifs |

## Actuariat (3.7)

| Exigence | Contenu | R3.1 | R3.2 | Où le voir |
|---|---|---|---|---|
| AC-1 | Produits d'assurance et gestion des risques | Fait | Fait | Insurance & Actuarial |
| AC-2 | Modèles prédictifs de prime créés par l'utilisateur | Fait | Fait | Actuarial pricing (Poisson et Gamma) |
| AC-3 | Marges de prime | Fait | Fait | Margin of the product, simulation |
| AC-4 | Probabilité d'un sinistre selon le contrat | Fait | Fait | Policies and premiums |
| AC-5 | Provisionnement des sinistres | Fait | Fait | Claims and reserves (Chain Ladder, erreur de Mack) |

## Sécurité (4)

| Exigence | Contenu | R3.1 | R3.2 | Où le voir |
|---|---|---|---|---|
| SC-1 | Authentification sécurisée | Fait | Fait | Argon2id, sessions révocables, tentatives limitées |
| SC-2 | Rôles et autorisations | Fait | Fait | Roles and permissions |
| SC-3 | Chiffrement des données sensibles | Fait | Fait | E-mail et nom en AES-256-GCM |
| SC-4 | Gestion sécurisée des données financières | Fait | Fait | Prix fixé par le serveur, transactions verrouillées, accès par propriétaire |
| SC-5 | Protection des données utilisateurs | Fait | Fait | Noms et e-mails jamais montrés à l'administrateur |
| SC-6 | Accès contrôlé à chaque fonctionnalité | Fait | Fait | Droit vérifié par le serveur à chaque demande |
| SC-7 | Traçabilité | Fait | Fait | Audit log, sans modification possible |

## Administration (5)

| Exigence | Contenu | R3.1 | R3.2 | Où le voir |
|---|---|---|---|---|
| AD-1 | Comptes et autorisations | Fait | Fait | Users, Roles and permissions |
| AD-2 | Données de marché et actualités | Fait | Fait | Market data ; bouton Hide dans News |
| AD-3 | Formation et contenus | Fait | Fait | Learning content |
| AD-4 | Données des modèles d'IA | Partiel | Fait | Market data, Model monitoring. En R3.1, un actif masqué servait quand même à l'entraînement |
| AD-5 | Scénarios de stress | Fait | Fait | Stress scenarios |
| AD-6 | Paramètres des simulations | Fait | Fait | Settings |
| AD-7 | Modèles d'IA | Fait | Fait | Model monitoring : entraîner, changer de version |
| AD-8 | Résultats des simulations | Fait | Fait | Simulation results |
| AD-9 | Utilisateurs et performances | Fait | Fait | Performance of users |
| AD-10 | Scénarios de marché | Fait | Fait | Learning content, Market scenarios |
| AD-11 | Statistiques et supervision | Fait | Fait | Supervision, System status |

## Ajouts hors cahier des charges

La cloche d'ouverture, la carte de démonstration, l'assistant, les points de formation et la récompense de 100 $ fictifs ne sont pas demandés par le PDF, qui accepte les idées supplémentaires.
