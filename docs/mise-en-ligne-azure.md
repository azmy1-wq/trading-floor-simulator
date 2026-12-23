# Mettre l'application en ligne avec Azure for Students

Ce guide met l'application en ligne **sans carte bancaire**, avec un compte étudiant de Microsoft Azure. Tout se fait dans le navigateur. Microsoft change parfois le nom de ses boutons.

## 1. Ouvrir le compte étudiant

1. Ouvrir <https://azure.microsoft.com/free/students/> et cliquer sur **Start free**.
2. Se connecter avec un compte Microsoft, de préférence l'adresse de l'école.
3. Remplir ses vraies informations : pays, école, date de naissance et **adresse e-mail de l'école**.
4. Ouvrir la boîte aux lettres de l'école et cliquer sur le lien de vérification envoyé par Microsoft. Regarder aussi dans les courriers indésirables.
5. Accepter les conditions. Le portail <https://portal.azure.com> s'ouvre.

Si une page demande une carte bancaire, ce n'est pas la bonne offre : revenir à l'adresse de l'étape 1, et ne pas cliquer sur *Free account* ni sur *Pay as you go*.

## 2. Ouvrir Cloud Shell

Cloud Shell est une fenêtre de commandes dans le navigateur, déjà connectée au compte.

1. Dans <https://portal.azure.com>, cliquer sur l'icône **Cloud Shell** (`>_`), en haut, à droite de la recherche.
2. Choisir **Bash**, et non PowerShell.
3. Choisir **No storage account required**, puis la *Subscription* **Azure for Students**, puis **Apply**.
4. Attendre une ligne qui finit par `$`.

**Si la ligne commence par `PS`**, c'est PowerShell : taper `bash`, puis Entrée. C'est à refaire à chaque ouverture.

**Si Azure parle de *Microsoft.CloudShell* non enregistré** : chercher **Subscriptions** en haut, ouvrir **Azure for Students**, puis **Resource providers**, choisir **Microsoft.CloudShell**, cliquer sur **Register**, et recommencer.

## 3. Créer le site

Choisir un nom en petites lettres, sans espace ni accent, par exemple `azmy-trading`. Coller cette ligne dans Cloud Shell avec ce nom, puis Entrée :

```
bash <(curl -fsSL https://raw.githubusercontent.com/azmy1-wq/trading-floor-simulator/main/deploy/azure.sh) create azmy-trading
```

Pour coller : clic droit, ou `Ctrl+Maj+V`.

La commande cherche une région permise au compte étudiant, crée le serveur, ouvre le site aux visiteurs, puis installe l'application. Il faut compter environ 15 minutes. À la fin, elle affiche `Ready:` et l'adresse, par exemple `https://azmy-trading.polandcentral.cloudapp.azure.com`.

Des lignes `refused by Azure` peuvent apparaître : la commande essaie alors la région suivante. Si elle finit par `No region accepted the server`, garder une capture de toutes les lignes.

## 4. Devenir administrateur

Créer son compte sur le site, puis coller cette ligne avec son nom d'utilisateur :

```
bash <(curl -fsSL https://raw.githubusercontent.com/azmy1-wq/trading-floor-simulator/main/deploy/azure.sh) admin NOM_UTILISATEUR
```

C'est une nouvelle base de données : les comptes de l'ordinateur n'y sont pas.

## Combien de temps durent les 100 $

| Dépense | Prix par mois, environ |
|---|---|
| Serveur (2 processeurs, 4 Go) | 28 à 36 $ selon la région |
| Adresse publique | 3,65 $ |
| Disque | 2,40 à 3 $ |
| **Total** | **35 à 42 $** |

*Prix publics d'Azure en décembre 2026.* Allumé sans arrêt, le site tient donc **environ deux mois et demi**. Quand les 100 $ sont finis, Azure arrête le site. Sans carte bancaire, il ne peut rien facturer. Le crédit se termine aussi au bout de 12 mois.

**Pour durer plus longtemps**, arrêter le site quand personne ne l'utilise. Arrêté avec la commande `stop`, il ne coûte plus qu'environ 6 $ par mois.

## Les autres commandes

La ligne est la même, seule la fin change :

| Fin de la ligne | Effet |
|---|---|
| `address` | Affiche l'adresse du site |
| `log` | Montre l'installation et l'état des programmes |
| `stop` | Arrête le site et sa dépense. Les données et l'adresse restent |
| `start` | Relance le site |
| `update` | Fait une sauvegarde, puis installe la dernière version |

Pour tout effacer, données comprises : dans le portail, **Resource groups**, ouvrir le groupe `trading-floor-…`, puis **Delete resource group**.

## Bon à savoir

- Les prix, l'inscription, les e-mails et l'assistant sont réglés comme l'explique [l'autre guide](mise-en-ligne.md#ce-qui-change-sur-le-site-public).
- Le serveur n'a pas d'accès SSH : seules les pages du site sont ouvertes à Internet, et l'administration passe par le compte Azure.
- La sauvegarde de chaque nuit reste sur le serveur. Si Azure l'efface après la fin du crédit, elle est perdue avec lui.
