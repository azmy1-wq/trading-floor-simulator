# Guide d'utilisation

Ce guide présente chaque page de l'application. Les noms des pages et des boutons sont en anglais, comme à l'écran. L'installation est expliquée dans le [README](../README.md).

Tout l'argent est virtuel. Le marché rejoue des jours passés comme s'ils se déroulaient en direct : un jour de marché dure deux minutes. Les résultats sont un exercice, pas un conseil d'investissement.

## Commencer

1. Ouvrez <http://localhost:5173> et cliquez sur la cloche. Elle sonne, puis la page de connexion s'ouvre. Choisissez **Create an account**. Le bouton *Sound on*, en haut à droite, coupe le son. Le mot de passe est haché, donc impossible à relire. L'e-mail et le nom complet sont chiffrés dans la base.
2. Faites sonner la cloche, choisissez votre trader et votre niveau, puis ouvrez le coffre. Votre premier portefeuille s'ouvre avec le capital du coffre. *Changer le montant* permet d'en choisir un autre. Le nom et les centres d'intérêt se changent ensuite dans le profil.
3. Suivez le guide : la carte des missions s'ouvre toute seule pour un débutant.

Après cinq mots de passe faux, le compte est bloqué pendant quinze minutes. Vos initiales, en haut à droite, ouvrent votre profil, vos préférences et le changement de mot de passe.

**Mot de passe oublié.** Cliquez sur *Forgot password?*, puis ouvrez <http://localhost:8025> : c'est la boîte aux lettres locale de l'application. Le lien marche une fois, pendant 30 minutes.

**Se déplacer.** Le menu est à gauche. Les pages d'une même partie sont des onglets en haut. Sur un téléphone, une barre en bas de l'écran ouvre les quatre pages principales, et le bouton *Menu* donne toutes les autres. La touche `/` ouvre la recherche d'un actif ou d'une page. Le soleil ou la lune change le thème.

## Suivre le guide

![Premier lancement](images/guide/premier-lancement.webp)

Toro, un taureau en costume, vous accompagne sur les vraies pages. Il assombrit l'écran, entoure le bouton à toucher et explique en une phrase. Le guide est en français ou en anglais. Les boutons de l'application gardent leur nom anglais.

**C'est toujours vous qui appuyez.** Le guide ne passe aucun ordre à votre place. Il avance quand l'action est vraiment faite : pour l'achat, quand l'ordre est exécuté.

| Partie | Missions |
|---|---|
| Trading | 1. Ton premier achat. 2. Vendre ma position. 3. Suivre un actif |
| Intelligence artificielle | 4. Lancer mon agent IA. 5. Comprendre une prédiction. 6. Tester une stratégie. 7. Demander une proposition |
| Risque et banque | 8. Mesurer mon risque. 9. Mettre une banque en crise |
| Assurance | 10. Calculer une prime |
| Apprendre | 11. Première leçon. 12. Parler à l'assistant. 13. Vivre une crise passée. 14. Ma carte de démo |

Les missions se jouent dans l'ordre de votre choix. Chacune donne une médaille, visible dans votre profil. Une médaille ne donne pas de points et ne compte pas pour la récompense de 100 $.

| Je veux | Comment faire |
|---|---|
| Arrêter un moment | **Plus tard**. Une carte sur *Overview* permet de reprendre au même endroit, aussi sur un autre appareil |
| Ne plus voir le guide | **Quitter** |
| Le relancer | **Help**, puis *Refaire le guide* |
| Corriger une étape | **Retour**. Après un achat, *Retour* ouvre la carte des missions : un ordre exécuté ne s'annule pas |

Les niveaux intermédiaire et avancé, et les comptes créés avant le guide, ne sont pas interrompus. Un compte plus ancien le lance depuis *Help*.

## Acheter et vendre

| Je veux | Où aller |
|---|---|
| Voir les prix, un graphique, les comptes d'une société | **Markets**, puis le nom de l'actif |
| Acheter ou vendre | **Trading**, ou les boutons *Buy* et *Sell* d'un actif |
| Voir mes positions et mon historique | **Portfolio** |
| Vendre automatiquement si le prix baisse ou monte | **Portfolio**, bouton de vente automatique de la position |
| Suivre des actifs | **Watchlist**, ou l'étoile à côté d'un actif |
| Mesurer mon risque | **Banking & Risk**, *Portfolio risk* |
| Ajouter de l'argent virtuel | Bouton **Deposit**, en haut |
| Voir les prix proposés à l'achat et à la vente | **Trading**, *Order book*. Les quantités sont simulées |
| Choisir les panneaux de ma page d'accueil | **Overview**, puis *Customise this page* |

**Passer un ordre**

1. Choisissez l'actif, l'opération, la quantité et le type d'ordre.
2. Cliquez sur *Review*. Une fenêtre montre le prix, les frais et le contrôle du risque.
3. Confirmez. Un ordre au prix du marché passe tout de suite. Un ordre à cours limité attend votre prix.

Un achat est refusé s'il dépasse vos liquidités, 25 % dans un actif, 60 % dans une classe d'actifs, ou 5 % de Value at Risk pour un jour. Une vente n'est jamais refusée à cause du risque.

Un stop-loss limite la perte, sans garantir le prix : après une forte chute, la vente se fait au prix du moment.

## Apprendre

- **Learn hub** : vingt leçons courtes en huit thèmes. Regardez la leçon, puis réussissez son quiz. Votre série de jours, votre niveau et vos points sont en haut de la page.
- **Récompense de 100 $** : à 1 000 points, cliquez sur *Claim to card*. Un administrateur accepte ou refuse la demande. C'est un crédit de démonstration, pas de l'argent.
- **Courses** : des leçons courtes, un quiz, et parfois un exercice noté sur un vrai portefeuille. Il faut 75 % de bonnes réponses.
- **Market scenarios** : une crise vécue semaine par semaine. Avant chaque semaine, vous partagez votre argent entre actions, obligations, or et liquidités.
- **Challenges** : tout le monde part avec la même somme, et le meilleur rendement gagne.

## Utiliser la carte et l'assistant

**Card** montre votre carte de démonstration : bloquer ou débloquer, afficher le numéro pendant 30 secondes, changer la limite du mois, essayer un achat imaginaire. Le numéro est faux exprès et ne marche dans aucun magasin.

L'**assistant** s'ouvre avec l'étoile en haut de chaque page. Il explique les ordres, le risque, les graphiques et la leçon affichée. Il ne donne pas de conseil d'investissement. Sans clé d'API, ses réponses sont préparées à l'avance, et le panneau l'indique. Pour des réponses écrites par une IA, ajoutez `ANTHROPIC_API_KEY=votre_clé` dans le fichier `.env`, puis relancez `docker compose up -V`.

## Analyser

- **Page d'un actif** : moyennes mobiles, RSI, MACD, ratios financiers, prédiction et explication, jours inhabituels, nouvelles.
- **Strategy tests** : testez jusqu'à quatre stratégies sur des prix passés, aux mêmes conditions. *Buy and hold* sert de référence.
- **Predictions** : la probabilité de hausse de chaque actif dans cinq jours de marché. Un avertissement s'affiche quand le modèle ne fait pas mieux qu'une réponse constante.
- **Sentiment** : la tonalité des articles de chaque actif, avec les mots qui ont décidé.
- **Explainable AI** : pourquoi le modèle attend une hausse ou une baisse d'un actif.
- **Models** : la qualité et les versions de chaque modèle.
- **Economy** et **News** : chiffres économiques et articles.

**Lire une explication.** On part de la réponse moyenne du modèle. Chaque barre montre combien une variable ajoute ou enlève. L'explication décrit le modèle, pas la cause du mouvement des prix.

## Utiliser l'agent et les recommandations

- **Trading agent** : il possède son propre portefeuille et décide au début de chaque jour de marché. *Explain* montre les conditions et les variables d'une décision, que vous pouvez noter. *Test these settings on past prices* compare vos réglages à deux portefeuilles qui ne vendent jamais.
- **Recommendations** : choisissez un profil, prudent, équilibré ou audacieux. Rien n'est acheté ni vendu avant votre accord.

## Tester des banques

**Banking & Risk** présente les banques sur deux pages, *Conventional banking* et *Islamic banking* : leurs chiffres, ce qu'elles financent et qui supporte les pertes.

1. Ouvrez **Bank stress tests**, choisissez des banques et des scénarios, ou écrivez le vôtre. Comparez chaque scénario avec la colonne *No shocks* : sans choc, une banque rentable augmente son capital en trois ans.
2. Lancez le test. Les tableaux et les graphiques comparent chaque indicateur avant et après trois ans de crise.
3. Lisez les explications : quel choc a le plus d'effet, pourquoi deux banques réagissent différemment, et ce qui sépare banques conventionnelles et non conventionnelles.

Une étoile marque un chiffre estimé. Deux banques d'exemple sont inventées, pour comparer les deux modèles à bilan égal.

## Calculer une assurance

1. **Insurance & Actuarial**, *Actuarial pricing* : choisissez les variables et entraînez un modèle, puis créez un produit avec sa franchise, son plafond et ses marges.
2. *Policies and premiums* : décrivez un conducteur. L'application donne la prime, la probabilité d'un sinistre et l'effet de chaque variable, puis simule le résultat de l'assureur.
3. *Claims and reserves* : estimez ce qui reste à payer avec la méthode Chain Ladder.

## Administrer

Ces pages n'apparaissent que pour un administrateur, dans **Administration** (menu de vos initiales).

| Page | Ce qu'on y fait |
|---|---|
| **Supervision** | Statistiques, état de la plateforme, performance des utilisateurs, simulations enregistrées |
| **Users** et **Roles and permissions** | Changer un rôle, bloquer un compte, choisir les droits de chaque rôle |
| **Audit log** | Lire les opérations importantes. Personne ne peut les modifier |
| **Market data** | Importer les données, afficher ou cacher un actif, mettre le marché en pause ou le relancer |
| **Learning content** | Écrire les cours, les quiz, les exercices, les scénarios de marché et les défis. Ajouter une vidéo à une leçon (*Video lessons*). Accepter les demandes de récompense (*Reward claims*) |
| **Settings** | Changer les frais, les limites de risque et la vitesse du marché |
| **Model monitoring** | Relancer un entraînement, revenir à une version précédente |
| **Bank stress tests**, bouton *Scenarios* | Modifier les scénarios partagés |

Pour nommer le premier administrateur, tapez dans un terminal, dans le dossier de l'application :

```
docker compose exec backend python -m app.cli make-admin VOTRE_NOM
```

## Sauvegarder

Avec l'application démarrée, dans un second terminal : `docker compose run --rm backup`. Le fichier apparaît dans le dossier `backups`. Il contient toutes les données et le secret qui les déchiffre : gardez-le dans un endroit sûr. Pour restaurer, suivez la partie *Save and restore* de la [référence technique](technical-reference.md#save-and-restore).

## En cas de problème

| Ce que vous voyez | Que faire |
|---|---|
| La page ne s'ouvre pas | Vérifiez que Docker Desktop est démarré, puis `docker compose up -V` |
| *Copy .env.example to .env first* | Tapez `cp .env.example .env` |
| Les prix ne bougent plus | **System status** : si le *Worker* est arrêté, tapez `docker compose restart worker`. Vérifiez aussi que le marché n'est pas en pause dans **Market data** |
| Des prix marqués *Simulated* | Le téléchargement a échoué. Relancez l'import dans **Market data**, avec une connexion Internet |
| *The market replay is finished* | Tous les jours ont été rejoués, après environ 8 h 20. Un administrateur clique sur *Restart* dans **Market data** |
| *The models are being trained* | Attendez une minute après le premier import |
