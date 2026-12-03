# Écrans et e-mail de connexion

Ces templates communs aux conseillers et employeurs utilisent gettext et le
[layout public](../) du site. Ils ne proposent aucune inscription.

- [login.html](login.html) — Formulaire e-mail, confirmation, lien invalide et état de l’envoi.
- [account.html](account.html) — Résumé en lecture seule du compte actuellement connecté.
- [dashboard.html](dashboard.html) — Base commune des tableaux privés ; [tableau employeur](../employer/dashboard.html) pour les offres en lecture seule et tableau conseiller pour les invitations.
- [login_email.txt](login_email.txt) — Message de connexion personnel envoyé par SMTP.
- [README.md](README.md) — Présente ce dossier.
- [Accès à l’import employeur](../../../docs/EMPLOYER_IMPORT_ACCESS.md) — Connexion obligatoire et reprise du parcours.
- [adviser_matching_panel.html](adviser_matching_panel.html) — Critères du rapprochement, comparaison des déclarations et décisions ; points expérimentaux à la demande.
- [test_accounts.html](test_accounts.html) — Choix d’un compte fictif, uniquement en local/recette explicitement activé.

[Remonter au dossier parent](../).


- [adviser_matching_lifecycle_list.html](adviser_matching_lifecycle_list.html) — Suivi par matching.
- [adviser_matching_lifecycle_detail.html](adviser_matching_lifecycle_detail.html) — Étape, action, date et conclusion.
- [matching_lifeline.html](matching_lifeline.html) — Les huit étapes et leurs preuves disponibles.

L’éditeur conseiller et les liens depuis historique/matching permettent de compléter et confirmer les offres employeur, en indiquant le confirmateur distinct du déposant.

L’espace conseiller versionne la feuille partagée des invitations pour charger
les corrections de mise en page sans réutiliser une ancienne feuille en cache.

Le panneau de matching met la note sur 100 en évidence dans son en-tête,
avec le statut de précision séparé du calcul. Le détail des critères suit.
