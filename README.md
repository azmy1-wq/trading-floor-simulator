# AI-Powered Trading Floor Simulator

Simulateur de salle de marché avec intelligence artificielle. Projet FinTech, ESPRIT, année universitaire 2026-2027. Version R3.2.

L'utilisateur reçoit un capital virtuel et investit sur de vrais jours de marché passés, rejoués comme s'ils étaient en direct. L'application ajoute des prédictions expliquées, un agent de trading, des stress tests bancaires, des calculs actuariels, des cours, une carte de démonstration et un assistant.

![Page d'accueil](docs/images/accueil.png)

> Tout l'argent est virtuel. Les prix ne sont pas en temps réel, et aucun résultat n'est un conseil d'investissement.

## Fonctionnalités

| Domaine | Contenu |
|---|---|
| Marchés | Actions, obligations, matières premières et devises, avec graphiques et indicateurs techniques |
| Trading | Ordres au marché et à cours limité, stop-loss, frais, contrôle du risque avant chaque achat |
| Portefeuille | Positions, performance, historique, Value at Risk et expected shortfall |
| Intelligence artificielle | Prédiction de tendance, tonalité des nouvelles, jours inhabituels, recommandations, agent de trading, explications SHAP |
| Banque | Stress tests de banques conventionnelles et non conventionnelles (islamiques), sept chocs, trois ans |
| Assurance | Tarification automobile sur 678 013 contrats réels, simulation, réserves Chain Ladder |
| Formation | Vingt leçons vidéo avec quiz, série de jours, cinq niveaux, récompense de démonstration, cours, exercices notés, scénarios de marché, défis |
| Carte | Carte virtuelle de démonstration : blocage, limite, historique. Aucun argent réel |
| Assistant | Réponses sur les ordres, le risque et les leçons, avec ou sans clé d'API |
| Administration | Utilisateurs, rôles, données, modèles, paramètres, supervision, journal d'audit |

| Cloche d'ouverture | Formation |
|---|---|
| ![Cloche d'ouverture](docs/images/cloche.png) | ![Formation](docs/images/formation.png) |

| Tableau de bord | Trading |
|---|---|
| ![Tableau de bord](docs/images/tableau-de-bord.png) | ![Trading](docs/images/trading.png) |

| IA expliquée | Banque islamique |
|---|---|
| ![IA expliquée](docs/images/ia-expliquee.png) | ![Banque islamique](docs/images/banque-islamique.png) |

*Ces captures utilisent les prix simulés de secours, que l'application affiche quand le téléchargement des vrais prix échoue.*

## Technologies

| Partie | Choix |
|---|---|
| Interface | React 19, TypeScript, Vite, three.js |
| Serveur | Python 3.13, FastAPI, SQLAlchemy |
| Base de données | PostgreSQL 17, migrations Alembic |
| Modèles | scikit-learn, SHAP |
| Serveur web | nginx |
| Installation | Docker Compose |

```mermaid
flowchart LR
  N[Navigateur : React] --> G[Serveur web : nginx]
  G -->|API et WebSocket| B[Serveur : FastAPI]
  B --> D[(PostgreSQL)]
  W[Worker : imports, marché rejoué, modèles, agent] --> D
  S[Yahoo Finance, FRED, Banque mondiale, OpenML] --> W
```

## Ce qui est réel, ce qui est simulé

| Élément | Origine |
|---|---|
| Prix des actifs | Vrais prix de jours passés (Yahoo Finance), rejoués. Entre l'ouverture, le plus haut, le plus bas et la clôture, le chemin est inventé |
| Prix de secours | Inventés, si le téléchargement échoue. L'application affiche alors *Simulated prices* |
| Économie, crédits, assurance | Vraies données de FRED, de la Banque mondiale et d'OpenML |
| Banques | Quatre banques tunisiennes réelles, avec des estimations marquées d'une étoile, et deux banques inventées |
| Argent, ordres, carte, dépôts, récompenses | Toujours virtuels |

## Installation

Il faut [Docker Desktop](https://www.docker.com/products/docker-desktop/), démarré, et Internet pour le premier lancement.

1. Télécharger le projet avec `git clone`, puis ouvrir un terminal dans son dossier.
2. Créer le fichier de configuration : `cp .env.example .env`
3. Démarrer : `docker compose up --build -V`
4. Ouvrir <http://localhost:5173>.

Le premier démarrage dure quelques minutes. Les prix arrivent ensuite tout seuls, en une à trois minutes.

L'assistant marche sans réglage. Pour des réponses écrites par une IA, ajouter `ANTHROPIC_API_KEY` dans `.env`.

| Adresse | Contenu |
|---|---|
| <http://localhost:5173> | L'application |
| <http://localhost:8000/api/docs> | La documentation de l'API |
| <http://localhost:8025> | La boîte aux lettres locale, pour les mots de passe oubliés |

`Ctrl+C` arrête l'application et garde les données. `docker compose down -v` efface toutes les données.

**Mettre à jour depuis R3 ou R3.1.** Faire une sauvegarde, garder le même fichier `.env`, remplacer les autres fichiers, puis relancer `docker compose up --build -V`. La base ne change pas : les comptes et les portefeuilles restent.

**Avant une démonstration.** Le marché rejoue 250 jours, soit environ 8 h 20 de fonctionnement, puis les prix s'arrêtent. La page **Market data** de l'administration affiche le temps restant et le bouton *Restart*. Les positions et l'argent restent, mais les courbes de performance recommencent.

**Créer un administrateur.** Créer d'abord un compte dans l'application, puis taper dans un second terminal :

```
docker compose exec backend python -m app.cli make-admin NOM_UTILISATEUR
```

## Version mobile

| Téléphone | Installation |
|---|---|
| Android | Le fichier APK, construit depuis le dossier [`mobile`](mobile/README.md), ou Chrome : vos initiales, puis *Install the app* |
| iPhone | Safari : *Partager*, puis *Sur l'écran d'accueil* |

Le téléphone utilise les mêmes comptes et les mêmes portefeuilles que l'ordinateur. Le site doit être en ligne avec une adresse `https://` : un téléphone ne peut pas ouvrir `localhost`.

## Sauvegarde

`docker compose run --rm backup` crée un fichier dans le dossier `backups`. Il contient la base et le secret qui déchiffre les données personnelles : il ne faut jamais le publier. La restauration est décrite dans la [référence technique](docs/technical-reference.md#save-and-restore).

## Tests

Avec l'application démarrée, dans un second terminal :

| Vérification | Commande |
|---|---|
| Serveur (370 tests) | `docker compose exec backend pytest` |
| Interface (57 tests) | `docker compose -f docker-compose.yml -f docker-compose.dev.yml run --rm --build --no-deps frontend npm test` |
| Qualité du code serveur | `docker compose exec backend sh -c "ruff check . && ruff format --check . && mypy"` |
| Qualité et construction de l'interface | `docker compose -f docker-compose.yml -f docker-compose.dev.yml run --rm --build --no-deps frontend sh -c "npm run lint && npm run build"` |

## Sécurité

- Mots de passe hachés avec Argon2id. E-mails et noms chiffrés avec AES-256-GCM.
- Droits vérifiés par le serveur à chaque demande. Un gestionnaire de comptes ne peut pas donner un rôle plus élevé que le sien.
- Tentatives limitées : par compte, et par adresse réseau contre les programmes qui essaient beaucoup de comptes.
- Nouveaux mots de passe refusés quand ils sont faciles à deviner.
- La déconnexion ferme la session tout de suite, même si un jeton d'accès a été copié.
- Un seul point d'entrée, nginx. Le navigateur n'exécute que le code du site (Content Security Policy), et aucun autre site ne peut l'afficher dans un cadre.
- Les programmes des conteneurs n'ont aucun droit d'administrateur système.
- Journal d'audit des opérations importantes, sans modification possible.
- Le prix d'un ordre est fixé par le serveur, jamais par le navigateur.

## Limites

- Les prix sont ceux de jours passés, et non du temps réel.
- Le modèle de tendance ne fait pas mieux qu'une réponse constante : 52,8 % contre 56,6 % sur les prix réels. L'application l'affiche.
- Le modèle des mauvais crédits ne fait pas mieux que « aucun changement » : erreur de 2,16 points contre 2,12.
- `docker compose up` est prévu pour un seul ordinateur. Pour un site public, suivre le guide [Azure for Students](docs/mise-en-ligne-azure.md), sans carte bancaire, ou [Oracle Cloud](docs/mise-en-ligne.md) : l'installation règle HTTPS, les mots de passe et les ports. Les prix y sont simulés, car Yahoo Finance réserve ses données à un usage personnel. La boîte aux lettres locale est lisible par toute personne qui utilise cet ordinateur.
- Certains chiffres de banques sont estimés, et marqués d'une étoile. Deux banques d'exemple sont inventées.
- Les données de Yahoo Finance servent à un usage personnel et pédagogique. Elles ne sont pas dans ce dépôt.

## Documentation

- [Conformité au cahier des charges](docs/conformite.md), exigence par exigence
- [Vérification des calculs à la main](docs/verification-calculs.md)
- Mettre l'application en ligne : [avec Azure for Students](docs/mise-en-ligne-azure.md), sans carte bancaire, ou [sur un serveur gratuit d'Oracle Cloud](docs/mise-en-ligne.md)
- [Guide d'utilisation](docs/guide-utilisateur.md), en français
- [Référence technique](docs/technical-reference.md), en anglais : sources, règles de calcul, modèles, organisation du code
