# Lecture du thème sur le site

La page attend l’acceptation des conditions et une piste BIN US choisie localement. Le lecteur utilise `File.slice` pour ouvrir les seuls secteurs nécessaires. La partition, les échantillons et le signal rendu ne transitent pas par Internet et ne sont pas conservés par l’interface.

Le lecteur décompresse localement la banque de la carte du monde, repère la séquence AKAO 14 et suit ses seize canaux. Il retrouve les quatorze instruments dans les banques du disque. Les adresses d’attaque et de boucle, les hauteurs par demi-ton et les échantillons ADPCM viennent des fichiers du joueur. Le mixage du navigateur reproduit le panoramique et les variations de volume. L’enveloppe, le vibrato, l’interpolation et la réverbération diffèrent de ceux de la puce SPU. Il s’agit d’un interpréteur spécialisé dans cette séquence.

Les points de repère ont été vérifiés sur les trois disques US. Le test du navigateur mesure la sortie du graphe Web Audio, l’absence de contexte audio avant le consentement et la suspension du contexte en mode muet. Le contrôle du mixeur sur une boucle complète mesure les crêtes et la continuité du signal. Il ne constitue pas une vérification à l’oreille sur le matériel d’un joueur.

Références techniques utilisées pour les formats et le minutage dans le code du lecteur — [séquences AKAO](https://wiki.ffrtt.ru/index.php?title=FF7%2FPSX%2FSound%2FAKAO_sequence), [lecture des séquences par VGMTrans](https://github.com/vgmtrans/vgmtrans/blob/master/src/main/formats/Akao/AkaoSeq.cpp) et [banques d’instruments](https://github.com/vgmtrans/vgmtrans/blob/master/src/main/formats/Akao/AkaoInstr.cpp).
