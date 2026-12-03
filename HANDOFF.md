# Reprise — mentions techniques du descriptif dans le dialogue

Branche locale `codex/matching-evidence-occupation`, worktree
`/Users/ericbarthelemy/Documents/EURES-beta-matching-evidence`.
Ce lot prolonge le commit local `5ad05da` (précisions métier et confirmations v9).
Publication directe sur `main` demandée par Eric, sans PR. Les commits métier sont
conservés sans squash. Le push déclenche les contrôles GitHub puis, en cas de
succès, le relais automatique de production prévu par le dépôt ; aucun déploiement
manuel n’est lancé dans cette demande. Vérifier séparément CI et livraison effective.

## Comportement actuel

Les formulaires gardent le catalogue commun candidat/employeur et les limites 5+3.
À l’ouverture du dialogue ou du formulaire guidé candidat, Albert peut extraire
jusqu’à huit mentions techniques explicites, même absentes du catalogue. Libellé
littéral et citation vérifiés, qualifications conservées ; aucun besoin employeur
validé, compétence de catalogue, point, pénalité ou rejet n’en est déduit.
Les mentions identiques aux priorités déjà demandées ne sont pas redemandées.

Les réponses restent propres à l’offre. Une case distincte autorise la conservation
d’un oui/non général dans `matching_answers` (`offer_topic`). Une autre offre avec
le même libellé littéral peut rappeler cette réponse et demande sa reconfirmation.
Aucun synonyme, traduction, matériau ou équipement voisin n’est assimilé. Le candidat
peut retirer cette réponse depuis son profil ; ses réponses passées restent tracées.

`matching/description_topics.py` prépare un cache interne par offre, versionné,
avec bail et appel réseau hors transaction. Une modification du texte invalide
le cache ; une citation et question inchangées gardent leur confirmation. Les
retours périmés sont refusés. Échec explicite, nouvel essai après cinq minutes.
Le score et les services de réponse n’appellent pas Albert.

## Données et vérification

Migration additive employers.0014 : `JobOffer.conversation_topics`, JSON vide et
régénérable, distinct des exigences de l’offre. Pas de remplissage historique.
119 tests ciblés réussis : extraction littérale, cache, réponses, rappel sur une
autre offre, retrait, invalidation ciblée, droits, CSRF, profil et migrations non vides.
Les 12 cas extraction/conversation ont été revérifiés après le dernier ajustement
d’identité littérale. Contrôles Django, absence de migration manquante, Black,
HTML et gettext FR/DE réussis. Aucun JavaScript n’est modifié par ce lot.

Recette navigateur locale en simulation explicite : ajout de « Soudage TIG sur
aluminium » au descriptif fictif, question avec citation et avertissement hors score,
réponse confirmée et conservée volontairement dans le profil. Albert réel non testé.
Aucune donnée réelle ni production modifiée.

Serveur local : `http://127.0.0.1:9072/`, base fictive propre au worktree.
`.env` ignoré : e-mails désactivés et `ALBERT_SIMULATED=1`. Pour les tests :
`make test 'MANAGE=$(LOAD_ENV) ALBERT_SIMULATED=0 REQUEST_METRICS_ENABLED=1 "$(PYTHON)" manage.py'`.
Voir [matching](docs/MATCHING.md#mentions-du-descriptif-hors-catalogue),
[catalogue](docs/COMMON_OCCUPATION_SKILLS.md) et [confirmations](docs/CANDIDATE_OFFER_CONFIRMATIONS.md).
