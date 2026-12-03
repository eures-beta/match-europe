# static/skills — compétences

Ce dossier contient le JavaScript de sélection des compétences dans les vrais formulaires.

`continuous.js` conserve les choix explicites et signale, côté employeur, les
métiers sans compétence ou savoir-être sélectionné. Les deux catégories sont
obligatoires côté employeur (1–5 compétences, 1–3 savoir-être par métier).
Le formulaire et la progression refusent une sélection incomplète ; aucune
déclaration n’est enregistrée automatiquement. Le serveur applique la même règle.

Voir [application skills](../../).

`offer-suggestions.js` affiche les propositions propres au descriptif et leurs
extraits justificatifs. Les cases proposées sont séparées des choix déclarés :
un clic explicite les ajoute sans écraser les choix existants. Un changement
de texte invalide les propositions non ajoutées ; les extraits restent transitoires.

`job-details.js` gère la rubrique facultative repliable et filtrable, ses valeurs indépendantes et les propositions de précisions, sans consommer les limites 5+3.
