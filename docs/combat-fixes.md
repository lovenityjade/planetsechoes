# Correctifs de combat

Les options Recommended activent les cinq correctifs sur le disque US. Vanilla conserve les routines correspondantes. Custom les sélectionne une à une. Aucun raccourci de la logique d'exploration actuelle ne dépend de ces routines.

| Option | Changement | Essai de référence |
| --- | --- | --- |
| Magic Defense | Ajoute la défense magique de l'armure à l'esprit dans la fiche et en combat. | Cid avec Gold Armlet passe de 44 à 72. Sa défense physique reste à 93. |
| W-Item | Réserve la première unité jusqu'au choix définitif. En sortant de la liste, la réservation est remboursée une fois. | Trois Éthers donnent cinq unités après trois annulations en Vanilla. Le même parcours en garde trois avec le correctif. |
| Damage | Garde les deux moitiés du produit physique ou magique jusqu'à la division par 8 192. | Comparaison du code MIPS et du calcul entier avant les multiplicateurs. |
| Status | Applique Darkness aux attaques physiques des ennemis avec jet de précision. Les coups garantis et les armes des joueurs gardent leur traitement. | Une précision de 100 et un bonus de 14 donnent 64 au lieu de 114 pour un ennemi aveuglé. |
| Overflow | Préserve le produit entier de la variation aléatoire après les multiplicateurs jusqu'à la division par 4 096. | Vérification des tirages 0, 127 et 255 sur des dégâts de 0 à 2 000 000. |

Les deux premières lignes ont été comparées en combat dans DuckStation. Les valeurs extrêmes et les cas de Darkness sont des tests de routines MIPS sur des entrées contrôlées. Les corrections ont une portée précise. Elles ne couvrent pas chaque anomalie du moteur d'origine.

La comparaison s'appuie sur les routines de la version US et leur [décompilation](https://github.com/2ez4gcx/ff7-ps1-decomp), les [formules de combat documentées par Qhimm](https://qhimm-modding.fandom.com/wiki/FF7/Battle/Damage_Calculation) et la [description de Darkness dans les anomalies de FFVII](https://finalfantasy.fandom.com/wiki/List_of_bugs_and_glitches#Final_Fantasy_VII).

## Diamond WEAPON et les commandes d’attaque

Quand la puissance dépend du lieu, du groupe ou des deux, les commandes qui remplacent Attack peuvent également ouvrir le cœur de Diamond WEAPON. Le script reconnaît Slash-All, 2x-Cut, Flash et 4x-Cut. Les effets et immunités propres à ces commandes restent en vigueur. Le réglage de puissance Vanilla conserve la logique d’origine sauf si les restrictions de combat requièrent cette protection.

Sur PCSX-ReARMed, la sauvegarde de la seed `A676A864` a servi aux deux essais. Avec 4x-Cut sur toute l’équipe, les premières baisses de PV observées avant correction correspondaient à deux Limit Breaks. Après correction, 4x-Cut a vaincu le gardien de 15 000 PV et le compteur est passé de 146 à 147.
