# Reprise — cases à cocher et formulaire conseiller

Branche `codex/fix-adviser-checkbox-layout`, issue du `main` livré `e34ccbf`.
La règle des champs pleine largeur dans `invitations.css` exclut désormais
checkbox/radio et inclut les zones de texte pour éviter leur débordement mobile.
L’espace conseiller versionne l’URL CSS afin d’écarter l’ancienne feuille en cache.
Aucun calcul, modèle, migration ou donnée métier modifié.

Défaut reproduit en local sur une offre fictive : case 818,8 px et texte 16,25 px.
Après correction : case 13 px ; ligne 36,8 px de haut sur ordinateur (718 px avant).
Contrôle navigateur FR/EN/DE, sélection et désélection au clavier sans enregistrer.
À largeur mobile 375 px : page de 375 px et aucun champ/fieldset débordant.
Les captures du navigateur montrent les compétences lisibles sur ordinateur/mobile.

Contrôles Django/migrations, format et lint HTML, CSS/JS et syntaxe JS réussis.
Aucun nouveau test ajouté pour cette correction CSS limitée ; neuf tests de
politique des styles existants exécutés via le contrôle HTML.
PR corrective indépendante vers main ; aucune nouvelle fusion ou livraison.
