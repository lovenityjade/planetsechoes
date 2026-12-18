# Générer un disque

Sur [Planet’s Echoes](https://planetsechoes.com/?lang=fr), configure ta seed et clique sur **Générer le disque**. Après avoir lu et accepté les conditions, choisis les trois pistes BIN PlayStation US MODE2/2352. Le navigateur vérifie leur taille et leur identifiant, puis les classe dans l’ordre. Les fichiers CUE, ISO à secteurs de 2 048 octets et CHD ne conviennent pas.

| Disque | Identifiant | Taille en octets |
|---|---|---:|
| 1 | SCUS-94163 | 747 435 024 |
| 2 | SCUS-94164 | 732 657 408 |
| 3 | SCUS-94165 | 659 561 952 |

**Envoyer et générer** démarre le transfert des pistes. Copie le lien privé. Tu peux utiliser **Pause** et reprendre sur la même page. Après une coupure, rouvre le lien dans l’heure suivant le dernier bloc reçu et sélectionne de nouveau les pistes manquantes. Le serveur reprend au premier bloc à vérifier. Une fois les trois disques reçus et la génération lancée, tu peux fermer la page.

Le petit oiseau accompagne les étapes réelles de la préparation. La barre globale réserve 55 % au transfert et 45 % à la fabrication, aux contrôles et au ZIP. Les compteurs de chaque CD indiquent la part envoyée. Une coche apparaît après vérification du disque complet. La commande de musique reste accessible dans la fenêtre.

Extrais le ZIP dans un dossier vide et ouvre le CUE dans DuckStation. Compare le hash de l’écran titre à celui du site. Conserve le BIN avec son CUE. Les cartes et les données du tracker restent privées. L’export de tournoi permet de partager les règles sans partager le jeu.

## Service local

Le site et le serveur peuvent aussi fonctionner entièrement sur la boucle locale. Un verrou protège le répertoire de travail des démarrages simultanés. Lancer ces commandes depuis la racine du dépôt sur la machine de génération, sous un compte dédié sans privilèges, avec un stockage temporaire privé hors de toute sauvegarde automatique.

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
* Le navigateur découpe chaque piste en blocs de 8 Mio pour rester sous la [limite de taille des requêtes Cloudflare](https://developers.cloudflare.com/support/troubleshooting/http-status-codes/4xx-client-error/error-413/). Le serveur public vérifie la plage, la longueur et le SHA-256 de chaque bloc avant de confirmer sa position. Il contrôle aussi le SHA-256 des trois pistes entières. Un bloc interrompu est tronqué jusqu’au dernier octet validé. Les transferts de pistes entières en une requête restent réservés au service local.
* Aucun nom de fichier fourni par le joueur ne sert de chemin local. Le service public accepte jusqu’à deux transferts actifs par adresse IPv4 ou préfixe IPv6 /64, huit transferts ou générations actifs au total et 64 dossiers en comptant les liens disponibles. Un seul disque est construit à la fois. Le service local accepte quatre dossiers. Voir les [recommandations OWASP sur les téléversements](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).
* Les copies serveur des trois entrées sont effacées dès la fin de la fabrication, y compris en cas d’échec. Après vérification et emballage, seuls l’archive et son état subsistent. La piste d’origine sur le poste du joueur reste intacte.
* Le lien cesse de fonctionner 24 heures après la mise à disposition. La purge automatique a lieu toutes les cinq secondes en production et toutes les quinze secondes en local. Les transferts abandonnés expirent après une heure d’inactivité. Le bouton de suppression interrompt aussi une génération en cours.
* La reprise fonctionne après une coupure réseau ou un rechargement du navigateur. Un redémarrage du service supprime toutes les tentatives inachevées et préserve uniquement les téléchargements terminés encore valides. Si le service est arrêté à l’échéance, la purge physique a lieu au redémarrage.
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

Les seeds sauvegardées dans le navigateur restent liées à leur origine. Pour transférer une seed de l’ancienne adresse vers la nouvelle, utiliser l’export du tournoi, puis l’import sur planetsechoes.com. Les fichiers statiques acceptent GET et HEAD. Les opérations de génération passent uniquement par les routes de l’API sous le préfixe relatif `api/v2/`. Caddy les transmet sur la boucle locale, avec une limite de 9 Mo par requête. Les écritures nécessitent l’origine HTTPS du site.

## Préparer une version pour le serveur

Sur la machine de compilation, après les tests, utiliser deux répertoires neufs. Le service de production utilise la même architecture et la même version mineure de Python que cette machine.

```sh
umask 077
.tmp/venv/bin/python -m server.static_release .tmp/site-release > .tmp/site.sha256
.tmp/venv/bin/python -m server.runtime_release .tmp/runtime-release > .tmp/runtime.sha256
```

Le premier répertoire contient uniquement les ressources Web autorisées. Le second contient les modules Python, les dépendances nécessaires, la bibliothèque de secteurs et les modules MIPS compilés. Sur la machine de compilation uniquement, le script lit les trois pistes de référence validées pour calculer les empreintes par bloc. Seules ces empreintes entrent dans la version du service.

Vérifier les deux manifestes avec `sha256sum -c` avant de changer les liens de version. Seul le premier répertoire est servi par Caddy. Le second est sélectionné par `/srv/ff7pe/generator`. L’[unité systemd](../ops/ff7pe.service) emploie un utilisateur dynamique et un répertoire d’état privé en dehors des deux versions. Exclure ce répertoire des sauvegardes. Reporter un changement du service tant qu’il existe des dossiers `discs/` actifs. La version Web peut changer indépendamment. Vérifier les sources [IPv4](https://www.cloudflare.com/ips-v4/) et [IPv6](https://www.cloudflare.com/ips-v6/) de Cloudflare lorsque les plages du CDN évoluent.
