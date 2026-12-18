# Sauvegardes PS1

Chaque fichier occupe un bloc de carte mémoire. Le nom visible sur la carte commence par PE7. Le nom interne contient douze chiffres hexadécimaux de l'identifiant de la partie. Le jeu vérifie vingt octets de cette empreinte avant de charger le bloc ou d'écrire sur un fichier existant. Les noms de la version commerciale restent séparés.

- **Save** ouvre le sélecteur d'origine depuis le pont. Save Anywhere étend ce choix aux salles d'exploration.
- **Auto Save** réserve le fichier 15 de la carte 1. Une fois la progression modifiée, l’enregistrement se fait à l’entrée d’une région ou à bord du Highwind, hors événement. **Triangle → Echoes → Auto Save** permet de suspendre ou reprendre ces écritures. Une erreur les met en pause et affiche un avertissement. Continue présélectionne ce fichier si disponible. Les autres fichiers restent utilisables manuellement.
- **Ironman** remplace Save par Suspend et désactive Auto Save. La confirmation s’ouvre sur Cancel, même avec Remember Cursor. Croix annule la demande. Choisir Save and quit avec Haut puis Rond écrit le fichier 15 de la carte 1 et retourne au démarrage. Continue vérifie le bloc et inscrit un marqueur de reprise dans l'en-tête avant de restaurer l'équipe. Une nouvelle suspension réutilise ce bloc. Une défaite ne permet donc pas de reprendre une suspension déjà chargée.
- **No Saving** désactive aussi la suspension.

Le jeu vérifie aussi les changements d’équipement, les matérias, l’inventaire, les gils, les niveaux et l’équipe active au prochain arrêt sûr. Une rumeur inédite, un nouveau chocobo ou la première victoire finale comptent comme progression. Le temps passé en jeu et les déplacements seuls ne demandent aucune écriture. Pour quitter après un changement, revenir sur la passerelle et attendre la fin de l’écriture. En cas de doute, utiliser une sauvegarde manuelle dans un autre fichier.

Une nouvelle partie avec la même seed et les mêmes règles utilise les mêmes emplacements. Garder une copie de la carte pour conserver une ancienne partie. Une coupure pendant une écriture peut endommager le bloc en cours. Ne pas retirer la carte pendant l'enregistrement. Le jeu ne formate jamais la carte. Les états instantanés ou copies externes d'un émulateur sont en dehors des règles applicables par la console.

## Vérification

Dans DuckStation avec le BIOS US, une carte indépendante par profil et le jeu démarré depuis le CUE, les essais couvrent une sauvegarde manuelle, une réécriture du fichier 15 après un check à Kalm et une reprise de suspension. Les tests MIPS simulent également les cartes absentes, pleines, étrangères et tronquées. Sur PCSX-ReARMed, un test distinct en deux processus vérifie la rumeur de Kalm, l’équipement de Restore, l’EXP de l’entraînement et la reprise à bord du Highwind. Il compare aussi la carte entière avant et après un trajet sans changement et pendant la désactivation d’Auto Save. Le scénario utilise le préréglage Facile · Sprint avec la seed `Highwind 2`. La validation sur console physique reste à faire.
