# Ressources du parcours employeur

Feuilles et interactions de l'accueil, de l'import, du compte et de l'espace
employeur. Les styles communs sont partagés plutôt que copiés dans les templates.

[Retour aux ressources communes](../) · [Politique HTML/CSS](../../../docs/HTML_CSS.md)

## Dossier

- [assets/](assets/) — Images et ressources visuelles du parcours employeur.

## Fichiers

- [alternative.css](alternative.css) — Présentation des méthodes alternatives de saisie d'une offre.
- [auth-layout.css](auth-layout.css) — Compléments de mise en page des écrans d'authentification et du compte employeur.
- [condition-fields.js](condition-fields.js) — Affichage des champs conditionnels de l'offre.
- [contact.js](contact.js) — Édition des informations de contact de l'offre.
- [import-layout.css](import-layout.css) — Mise en page partagée de l'import et de la coque employeur.
- [import.js](import.js) — Orchestration du formulaire d'import d'offre.
- [landing-layout.css](landing-layout.css) — Variante de l'en-tête, des logos et du pied de page de l'accueil employeur.
- [language-fields.js](language-fields.js) — Sélecteur partagé des langues employeur/candidat ; niveaux explicites et accès depuis le rappel candidat.
- [layout.css](layout.css) — Logos, en-tête et pied de page communs à l'import et à la coque employeur.
- [occupation-picker.css](occupation-picker.css) — Présentation du sélecteur de métiers.
- [occupation-picker.js](occupation-picker.js) — Recherche et sélection de références métier.
- [offer-import-api.js](offer-import-api.js) — Échanges HTTP avec l'API d'import des offres.
- [profile.css](profile.css) — Présentation des habitudes de réponse de l'employeur.
- [profile.js](profile.js) — Enregistrement des habitudes de réponse dans le profil.
- [review-steps.css](review-steps.css) — Présentation des étapes de relecture de l'offre.
- [review-steps.js](review-steps.js) — Navigation entre ces étapes.
- [review.js](review.js) — Interactions de relecture et de validation des informations importées.
- [site.css](site.css) — Base historique des pages employeur et de plusieurs pages communes.
- [workspace.css](workspace.css) — Présentation des données et actions de l'espace employeur.

La relecture conserve le pays choisi et les valeurs source historiques ;
`review-steps.js` place le sélecteur pays avec le lieu de travail.

La relecture conserve `technicalDetails` séparément de `occupationSkills`, avec le composant partagé skills/job-details.js.
