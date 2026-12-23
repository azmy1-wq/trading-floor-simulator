# Mettre l'application en ligne

Ce guide installe l'application sur un serveur gratuit d'Oracle Cloud, avec une adresse HTTPS. Les commandes se tapent dans PowerShell, sur Windows. Oracle change parfois le nom de ses boutons.

Il faut une carte bancaire pour créer le compte Oracle. Sans carte, suivre [le guide Azure for Students](mise-en-ligne-azure.md). Oracle accepte les cartes de crédit et les cartes de débit qui fonctionnent comme elles. Il refuse les cartes prépayées, virtuelles ou à usage unique. L'offre *Always Free* ne coûte rien, mais la banque peut bloquer une petite somme pendant quelques jours.

## 1. Créer le compte Oracle

1. Ouvrir <https://www.oracle.com/cloud/free/> et cliquer sur **Start for free**.
2. Remplir avec ses vraies informations. Une personne a droit à un seul compte gratuit.
3. Choisir la **Home Region** avec soin, car elle ne change plus. Prendre une région d'Europe proche, par exemple *France Central (Paris)*, *France South (Marseille)* ou *Germany Central (Frankfurt)*.

## 2. Créer le serveur

1. Dans le menu, ouvrir **Compute**, **Instances**, puis **Create instance**.
2. **Name** : `trading-floor`.
3. **Image and shape** : choisir l'image **Canonical Ubuntu 24.04**, puis **Change shape**, **Ampere**, **VM.Standard.A1.Flex**, avec **2 OCPU** et **12 GB** de mémoire. C'est toute la part gratuite.
4. **Networking** : créer un nouveau réseau (*Create new virtual cloud network*) avec un *public subnet*, et garder **Assign a public IPv4 address**.
5. **Add SSH keys** : cliquer sur **Save private key**. Cette clé ne peut plus être téléchargée ensuite. La renommer `oracle.key` et la garder dans *Téléchargements*.
6. Cliquer sur **Create**, attendre **Running**, puis noter la **Public IP address**.

**« Out of host capacity »** : il n'y a plus de serveur gratuit libre pour le moment. Essayer un autre *Availability domain*, ou recommencer plus tard.

## 3. Ouvrir le site aux visiteurs

1. Sur la page du serveur, cliquer sur le nom du *subnet*, puis sur sa *Security List*.
2. Cliquer sur **Add Ingress Rules** : **Source CIDR** `0.0.0.0/0`, **IP Protocol** `TCP`, **Destination Port Range** `80,443`.

## 4. Choisir l'adresse

1. Ouvrir <https://www.duckdns.org> et se connecter, par exemple avec GitHub.
2. Écrire un nom, puis **add domain**. L'adresse sera `NOM.duckdns.org`.
3. Dans **current ip**, écrire l'adresse IP du serveur, puis **update ip**.

## 5. Installer

Dans PowerShell, en remplaçant `ADRESSE_IP` :

```
ssh -i $HOME\Downloads\oracle.key ubuntu@ADRESSE_IP
```

Répondre `yes` à la première connexion. L'invite devient `ubuntu@trading-floor`. Taper ensuite ces trois commandes, avec son propre nom DuckDNS :

```
git clone https://github.com/azmy1-wq/trading-floor-simulator.git
cd trading-floor-simulator
sudo sh deploy/setup.sh NOM.duckdns.org
```

Attendre `Ready: https://NOM.duckdns.org`, puis ouvrir cette adresse. Le certificat HTTPS peut demander une minute de plus.

## 6. Devenir administrateur

Créer son compte sur le site, puis taper sur le serveur :

```
sudo docker compose exec backend python -m app.cli make-admin NOM_UTILISATEUR
```

C'est une nouvelle base de données : les comptes de l'ordinateur n'y sont pas.

## Ce qui change sur le site public

| Sujet | Réglage de départ |
|---|---|
| Prix | Simulés, et marqués *Simulated*. Yahoo Finance réserve ses données à un usage personnel. Il n'y a pas de nouvelles |
| Marché | Il recommence seul après son dernier jour, toutes les 8 h 20 environ. Les positions restent, les courbes de performance recommencent |
| Inscription | Ouverte à toute personne qui a l'adresse |
| Données personnelles | E-mails et noms chiffrés. Le propriétaire du site en est responsable. Un administrateur peut bloquer un compte, mais l'application n'a pas de bouton pour l'effacer |
| Mot de passe oublié | Le site répond qu'il n'envoie pas d'e-mail, tant que les lignes `SMTP_` de `.env` sont vides |
| Assistant | Réponses préparées, gratuites. Avec `ANTHROPIC_API_KEY`, chaque question est payante, avec 60 questions par personne et par jour |

Pour changer un réglage : `sudo nano .env`, puis `sudo docker compose up -d`.

## Ensuite

| Je veux | Commande, dans le dossier `trading-floor-simulator` du serveur |
|---|---|
| Installer la dernière version | `sudo sh deploy/update.sh` |
| Voir si tout marche | `sudo docker compose ps` |
| Lire les erreurs | `sudo docker compose logs --tail 50` |
| Arrêter le site | `sudo docker compose stop` |
| Le relancer | `sudo docker compose up -d` |

**Sauvegardes.** Une sauvegarde se fait chaque nuit dans `backups`, et reste sept jours. Elle est sur le même serveur : en copier une ailleurs de temps en temps. Elle contient le secret qui déchiffre les données, donc ne jamais la publier.

```
sudo install -o ubuntu "backups/$(sudo ls -t backups | head -1)" ~/copie.tar
```

Puis, dans PowerShell sur son ordinateur : `scp -i $HOME\Downloads\oracle.key ubuntu@ADRESSE_IP:copie.tar .`

**Serveur peu utilisé.** Oracle peut reprendre un serveur gratuit presque inactif pendant sept jours (processeur, réseau et mémoire sous 20 %). Avec peu de visiteurs, cela peut arriver à ce site. Se connecter au compte Oracle de temps en temps, lire ses e-mails, et garder une sauvegarde ailleurs.
