# Service privé de génération

Le serveur et le site statique sont séparés. Le service de test écoute seulement sur la boucle locale, en un seul processus. Un verrou protège son répertoire des redémarrages simultanés. Lancer les commandes depuis la racine du dépôt sur la machine de génération, sous un compte dédié sans privilèges, avec un stockage temporaire privé hors de toute sauvegarde automatique.

```sh
umask 077
mkdir -p .tmp/cache
export TMPDIR="$PWD/.tmp" XDG_CACHE_HOME="$PWD/.tmp/cache" PYTHONDONTWRITEBYTECODE=1
make setup native
.tmp/venv/bin/python -m server
```

Ouvrir [le générateur privé](http://127.0.0.1:17879/ff7pe/). Pour un autre poste, utiliser une redirection locale SSH du port 17879 sur le compte de test autorisé. Garder le lien de téléchargement pour soi. Toute personne possédant le lien peut télécharger le résultat et le supprimer.

## Cycle des fichiers

* Le configurateur peut faire valider la logique avant de sélectionner un seul disque.
* Après acceptation, le service crée une capacité aléatoire de 32 octets. Le secret du lien est dans le [fragment de l’URL](https://developer.mozilla.org/en-US/docs/Web/URI/Reference/Fragment). L’API l’attend dans l’en-tête Authorization, sans compte ni cookie. Seule son empreinte nomme le répertoire de travail.
* Chaque transfert est un [flux de requête](https://www.starlette.io/requests/) de taille fixe. Les trois pistes doivent correspondre aux tailles et SHA-256 nord-américains autorisés. Aucun nom de fichier fourni par le joueur ne sert de chemin local. Le service limite la concurrence à quatre dossiers et un seul générateur actif. Ces protections suivent les [recommandations OWASP sur les téléversements](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).
* Les copies serveur des trois entrées sont effacées dès la fin de la fabrication, y compris en cas d’échec. Après vérification et emballage, seuls l’archive et son état subsistent. La piste d’origine sur le poste du joueur reste intacte.
* Le lien cesse de fonctionner 24 heures après la mise à disposition. Le service purge les fichiers toutes les 15 secondes et au démarrage. Une interruption de service décale la purge physique jusqu’au redémarrage. Les transferts abandonnés expirent après une heure d’inactivité. Le bouton de suppression interrompt aussi une génération en cours.
* Les journaux HTTP d’accès sont désactivés. Aucun dossier de travail ne doit être accessible via un serveur de fichiers, Git, un CDN ou une télémétrie. L’effacement supprime les fichiers du système de fichiers, sans promettre d’effacement physique de secteurs SSD.

Les tests synthétiques couvrent les erreurs, les expirations à l’horloge simulée, les transferts interrompus et le redémarrage. Le test `PE_RETAIL=1 make test` utilise en plus trois pistes personnelles sous `.tmp/pristine/ff7-{1,2,3}.bin` sur une connexion HTTP locale réelle. Le service web ne puise jamais dans ce répertoire de test.


## Journaux facultatifs

Les deux options de progression ajoutent des fichiers texte en français, avec les noms anglais des menus du jeu. Elles sont indépendantes de la quantité de placements révélés par Partial Spoiler Log. Elles peuvent donc dévoiler des récompenses qu'un journal partiel aurait laissées secrètes.

- **Playthrough Log** ajoute `playthrough.txt`. Il propose un chemin jusqu'à la victoire et identifie les PNJ à qui parler. Chaque trajet indique l'entrée à sélectionner sur le Highwind, la destination réelle et les prérequis. Le calcul commence avec l'inventaire de départ, retire les checks inutiles, puis vérifie à nouveau les accès et les quotas. Il privilégie les routes qui évitent les combats et les achats. Il suppose réussis les combats et les mini-jeux conservés.
- **Sphere Log** ajoute `spheres.txt`. Une sphère regroupe ce qui est accessible avant de prendre les récompenses du groupe. La sphère suivante prend en compte leurs effets, y compris les véhicules progressifs. Ce fichier révèle les récompenses accessibles.
- **Race Mode** supprime ces deux fichiers, le journal JSON privé et le fichier de configuration de la seed dans l'archive. Conserve la recette de tournoi à part si tu organises la course.

Le fichier `spoiler.json` garde les champs historiques et expose les mêmes données sous `playthrough.actions` et `sphere_details` quand les options correspondantes sont activées.


## Adresses publiques

Le site principal [planetsechoes.com](https://planetsechoes.com/) et le raccourci [ff7pe.com](https://ff7pe.com/) partagent la même origine après redirection. Le raccourci conserve le chemin et la requête. Le configurateur et le tracker proviennent du répertoire statique sélectionné par le lien `/srv/ff7pe/current`. Le fichier [planetsechoes.caddy](../ops/planetsechoes.caddy) est importé au premier niveau du Caddyfile. L’ancien [lien sous /ff7pe](https://thelovenityjade.me/ff7pe/) reste accessible via [ff7pe.caddy](../ops/ff7pe.caddy).

Les seeds sauvegardées dans le navigateur restent liées à leur origine. Pour transférer une seed de l’ancienne adresse vers la nouvelle, utiliser l’export du tournoi, puis l’import sur planetsechoes.com. Les deux configurations publiques limitent les méthodes à GET et HEAD. Seule l’instance privée accepte les disques.
