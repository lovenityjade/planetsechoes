# Sauvegardes PS1

Chaque fichier occupe un bloc de carte mémoire. Le nom visible sur la carte commence par PE7. Le nom interne contient douze chiffres hexadécimaux de l'identifiant de la partie. Le jeu vérifie vingt octets de cette empreinte avant de charger le bloc ou d'écrire sur un fichier existant. Les noms de la version commerciale restent séparés.

- **Save** ouvre le sélecteur d'origine depuis le pont. Save Anywhere étend ce choix aux salles d'exploration.
- **Auto Save** réserve le fichier 15 de la carte 1. Une fois la progression modifiée, l’enregistrement se fait à l’entrée d’une région ou à bord du Highwind, hors événement. **Triangle → Echoes → Auto Save** permet de suspendre ou reprendre ces écritures. Une erreur les met en pause et affiche un avertissement. Continue présélectionne ce fichier si disponible. Les autres fichiers restent utilisables manuellement.
- **Ironman** remplace Save par Suspend et désactive Auto Save. La confirmation s’ouvre sur Cancel, même avec Remember Cursor. Croix annule la demande. Choisir Save and quit avec Haut puis Rond écrit le fichier 15 de la carte 1 et retourne au démarrage. Continue vérifie le bloc et inscrit un marqueur de reprise dans l'en-tête avant de restaurer l'équipe. Une nouvelle suspension réutilise ce bloc. Une défaite ne permet donc pas de reprendre une suspension déjà chargée.
- **No Saving** désactive aussi la suspension.

Une nouvelle partie avec la même seed et les mêmes règles utilise les mêmes emplacements. Garder une copie de la carte pour conserver une ancienne partie. Une coupure pendant une écriture peut endommager le bloc en cours. Ne pas retirer la carte pendant l'enregistrement. Le jeu ne formate jamais la carte. Les états instantanés ou copies externes d'un émulateur sont en dehors des règles applicables par la console.

## Vérification

Dans DuckStation avec le BIOS US, une carte indépendante par profil et le jeu démarré depuis le CUE, les essais couvrent une sauvegarde manuelle, une réécriture du fichier 15 après un check à Kalm et une reprise de suspension. Les tests MIPS simulent également les cartes absentes, pleines, étrangères et tronquées. La validation sur console physique reste à faire.
