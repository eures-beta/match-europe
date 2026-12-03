# Reprise — note actuelle en évidence

Branche `codex/emphasize-matching-header-score`, issue de `c4dadaf` livré.
Le score conseiller revient dans l’en-tête, en grand, avec le libellé validé
« Note actuelle » et la courte mention « Révisable après ajout d’informations. ».
Le statut de précision reste sous la note ; le corps ne répète pas la note.
Le composant de résultats conserve son affichage habituel sur les autres écrans.
Aucun calcul, modèle ou migration modifié. URL CSS versionnée contre le cache.

Le code existant déclenche le matching après sauvegarde confirmée du profil candidat
et après sauvegarde d’une offre éligible. Une offre téléphonique modifiée exige
sa reconfirmation pour redevenir éligible. Les réponses aux critères notés dans
la revue d’offre déclenchent également le recalcul ; les mentions techniques restent
hors score. Aucun rafraîchissement automatique d’une page déjà ouverte n’est promis.

Contrôle de rendu en FR/EN/DE, note et mention dans l’en-tête, navigateur local
sur données fictives ; contrôles Django, migrations, Black, HTML, CSS et gettext.
Aucune nouvelle livraison de cette correction d’affichage à ce stade.
