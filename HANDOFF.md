# Coccinelle — interface transverse

Branche `Eric54800/ladybird`, depuis main : coccinelle de 24 px au bas des
pages web, conversations et administration. Cible tactile 44 px, trajet borné
par la largeur disponible, zones sûres mobiles, promenade sinueuse et pattes alternées. Arrêt au clic
sur la coccinelle uniquement, puis reprise automatique après le message
d’une seconde ; aucun arrêt au survol
ou au focus. Préférence de
réduction des mouvements respectée au chargement ; bouton ▶ pour lancer
explicitement la promenade, notamment sur Android. Au clic : « signaler un bug ou une suggestion » (FR/EN/DE), non bloquant,
effacé après une seconde ; clic répété : délai relancé. Aucun stockage ni
modèle, migration, droit ou logo officiel modifié. Les emails sont exclus.

Validation : `make ladybird-test`, `make test TESTS=tests.common` (96 tests,
9 ignorés), `make test-js` (54 tests), `make check`, format Python/HTML/JS/CSS,
syntaxe JS et traductions réussis. Les 9 tests de politique CSS ont aussi été
exécutés séparément avec succès par `make format-html-check`.
Environnement local isolé : dépendances exactes du dépôt, Python 3.14.5 car
le runtime déclaré 3.15.3 est indisponible sur cette machine. CI de référence
encore nécessaire. Navigateur : FR/EN/DE aux largeurs 320, 390, 768 et
1440 px, bornes du trajet, clavier, délai et réduction des mouvements vérifiés.
PR #375 réservée à la recette, sans fusion. Recette de 7 jours autorisée et
ouverte ; les nouvelles versions conservent son URL et son échéance.

# Reprise — parcours candidat Albert

Branche `codex/albert-conversation-clarity`, issue de main après #317.
Publication autorisée : PR indépendante directement sur main, titre validé
« Rendre le parcours candidat avec Albert plus naturel et fluide ».
La fusion et le déploiement ne sont pas autorisés par cette demande.

Accueil, accord avant questions et souhait de recontact visible au conseiller
(sans rappel automatique). Questions liées aux déclarations du profil et aux
conditions réelles ; la date refusée déclenche immédiatement la disponibilité.
Le refus d’une condition demande sa portée dans le fil, même déjà incompatible.
Une correction générale est montrée puis confirmée avant enregistrement ; retraits
et ajouts sont distincts. Un profil déjà conforme n’est pas réécrit. Si le dernier
créneau est retiré, demander les disponibilités restantes, sans les inventer.

Les activités acquises sont reconfirmées par groupes de cinq maximum, signés et
atomiques. Les activités nouvelles ou à apprendre passent une par une dans le fil avec des
boutons d’autonomie explicites ; aucun formulaire parallèle ni lien vers Albert.
Les réponses actuelles ne sont pas reposées (63 tests ciblés réussis).
Une seule langue exigée n’est pas interrogée ni implicitement confirmée ; plusieurs
langues sont expliquées en termes concrets avec leur niveau européen.
Après les questions : lire le descriptif employeur intégral ou continuer sans le
lire, puis explication des réserves et consentement explicite de mise en relation.
Les réponses restent dans le fil et accessibles depuis le tableau de bord.
L’étape active se place sous l’en-tête ; l’historique reste accessible au-dessus.

Eric Barthélémy, conseiller France Travail, est présenté une fois, puis nommé seul.
Le conseiller peut sonder l’employeur dès la prise en charge ; le fil à trois
exige toujours validation et accords actuels. Aucun envoi automatique ajouté.
Migration additive 0035 : dialogue_progress pour entrée, relance et clôture.
Pas de réécriture des anciens historiques ni de changement implicite de profil.

Recette locale 9077 : données fictives, Albert simulé, emails réels désactivés.
Le service Albert réel et un téléphone physique restent à vérifier.
Voir docs/ALBERT_DIALOGUE_ADAPTER.md pour le contrat et les commandes de contrôle.

Correctif local supplémentaire : ouverture conseiller avec activité technique dans
un événement historique (`KeyError: reference`, observé dans Clever sur 4b04c67).
Le rendu relit la référence conservée dans `presented`, sans réécriture des données.
Régression reproduite avant correction en FR/EN/DE ; 27 tests suivi/technique réussis.
Publication et déploiement des deux correctifs autorisés ; PR en préparation.

## Parcours candidat

Entrée publique unique, puis affichage adapté après sauvegarde. Sur ordinateur,
la reprise par QR nécessite une origine HTTPS configurée et une connexion normale
sur le téléphone ; l’installation et la demande de notifications sont réservées
aux mobiles et tablettes. Aucun envoi métier ni déploiement à ce stade.
Voir [le contrat](docs/CANDIDATE_AGENCY_APP.md).
