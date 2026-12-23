# Application Android

Une petite application qui ouvre le site en plein écran sur un téléphone Android 8 ou plus récent. Les comptes, les ordres et les prix restent sur le serveur : le téléphone et l'ordinateur montrent toujours le même portefeuille.

Elle ajoute au site une icône, le bouton *retour* d'Android, une page en cas de connexion perdue et les vidéos en plein écran. Les liens vers d'autres sites s'ouvrent dans le navigateur du téléphone. Sa seule autorisation est l'accès à Internet.

## L'adresse du site

Le site doit être en ligne, avec une adresse en `https://`. Un téléphone ne peut pas ouvrir le `localhost` d'un ordinateur.

- Adresse donnée à la construction : l'application l'ouvre directement.
- Sans adresse : l'application la demande au premier démarrage, puis la garde. Si le site ne répond pas, le bouton *Change the address* permet de la corriger. L'application refuse l'adresse d'exemple et les sites qui ne sont pas une salle de marché.

## Construire

Le plus simple : sur GitHub, onglet **Actions**, *Android application*, **Run workflow**, avec l'adresse du site. Le fichier APK est dans les *Artifacts*. Il n'est pas signé.

Sur un ordinateur avec Android Studio, ouvrir le dossier `mobile`, ou taper :

```
./gradlew assembleRelease -PappUrl=https://adresse-du-site
```

## Signer

Android refuse un fichier sans signature, et n'accepte une mise à jour que si elle a la même signature que la version installée. La clé ne doit jamais être dans ce dépôt.

```
apksigner sign --ks ma-cle.jks --out trading-floor.apk app-release-unsigned.apk
```

Pour chaque mise à jour, augmenter `versionCode` dans `app/build.gradle.kts`.

## Tester

`test/phone.mjs` se sert de l'application comme une personne : adresse du site, connexion, navigation, bouton retour, session gardée après un arrêt, connexion perdue. GitHub le lance sur un téléphone virtuel à chaque changement de ce dossier.

## Sans fichier APK

Le site s'installe aussi depuis le navigateur. Sur Android, dans Chrome : vos initiales, puis *Install the app*. Sur iPhone, dans Safari : *Partager*, puis *Sur l'écran d'accueil*.
