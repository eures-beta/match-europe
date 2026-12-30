# Accueil général — 30 octobre 2026

À la demande d’Eric, le bouton Accueil ouvre une page du prototype reprenant
le contenu de la page publique historique, consultée dans le navigateur le
30 octobre 2026. Seule la racine `/` sert le template Django `home.html`,
en FR/EN/DE via gettext. L’ancienne adresse est réservée à une redirection
permanente vers la racine, avec conservation de la chaîne de requête. Le paramètre
`lang` prime sur la langue du navigateur ; une valeur invalide revient au français.

Contenu repris : introduction, contexte transfrontalier, chiffres clés, parcours
candidat et employeur, principes de l’expérimentation et perspectives. Les chiffres
reprennent la page de référence ; leur source statistique n’a pas été vérifiée.
Les versions anglaise et allemande sont des traductions de ce contenu français.

Présentation et logos officiels repris des pages existantes du prototype.
L’accueil est une page de présentation accessible hors démo ; il n’ouvre aucun
accès métier supplémentaire et ne crée aucun profil, import ou compte.
Les liens candidat et employeur mènent aux pages locales existantes et conservent
la langue. Les protections de ces parcours restent inchangées. Les autres liens
du menu (statistiques, projet, journal) disposent désormais de routes canoniques
avec des pages d’attente traduites. Leur contenu métier reste à construire.
Voir [le nettoyage des routes](PUBLIC_NAVIGATION.md).

Tests ciblés : contenu et liens dans les trois langues, priorité de la langue,
compatibilité des deux adresses, retour depuis les deux parcours, refus des
écritures et navigation linguistique existante. Pas de modèle ni migration.
Eric a ensuite autorisé le push et une nouvelle PR au-dessus de la pile,
intitulée « Mise en place page d'accueil ». Aucune fusion ni mise en production.

## Présentation modernisée — essai du 25 décembre 2026

Essai graphique destiné à une recette, sans décision de fusion. Textes, traductions
et liens inchangés ; aucun nouveau token. L'ouverture passe sur
le bleu d'action, avec les deux entrées en cartes cliquables à côté du titre.
Les repères, principes et perspectives utilisent des cartes ; les icônes restent
celles de l'ECL. Le cadre commun (en-tête, pied de page) n'est pas modifié.
Un dessin animé décoratif (`static/public/home-train.svg`, `alt` vide) ferme
l'ouverture : un train franchit la frontière. Ses couleurs copient la palette, car
un SVG chargé en image ne lit pas les tokens.

Sur demande explicite, cet essai humoristique reste animé même si l'appareil
préfère moins de mouvements : le bloc qui figeait le train et Merlin est retiré.
Cette exception concerne uniquement le dessin de cette PR de test, à ne pas
fusionner ni déployer en production. Les autres règles d'accessibilité restent
inchangées. Sur mobile, les six animations du cycle de 26 secondes commencent
ensemble à la neuvième seconde du cycle, pour montrer le mouvement dès l'affichage.
