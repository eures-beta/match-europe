# Installation dans le parcours candidat

Le lien public unique est `/candidate/` : un conseiller peut le partager ou
l’encoder en QR sans créer de parcours distinct. L’ancienne URL
`/candidate/agency/` redirige vers cette même entrée.

Après confirmation de l’adresse et enregistrement du projet, le candidat arrive
sur `/candidate/app/`. Un profil préexistant est d’abord soumis au choix de
conserver ou de remplacer ses réponses. Aucune source d’entrée n’est exigée pour l’installation. Les compteurs de QR partenaires restent indépendants de cet affichage.
L’édition ultérieure d’un profil retourne directement à celui-ci.

Sur ordinateur, l’écran affiche un QR et un lien de reprise vers l’origine HTTPS
configurée (`LOGIN_EMAIL_ORIGIN`). Le QR contient uniquement l’URL commune et la
langue. Le candidat se connecte sur son téléphone avec la même adresse ; le QR ne
transmet ni session, ni adresse, ni jeton, et aucune requête n’est envoyée à un
service de QR. Sans origine HTTPS exploitable, notamment en local sur loopback,
l’écran propose simplement de consulter le profil. Sur mobile ou tablette,
seul le parcours d’installation est affiché. Les signaux du navigateur servent
uniquement à l’affichage, jamais à accorder des droits.

Sous Safari sur iPhone/iPad, le candidat suit l’instruction de partage puis ouvre
l’icône créée. Si le navigateur expose sa boîte d’installation, un bouton la
déclenche. Le candidat peut toujours passer à son profil. L’autorisation de
notification n’est demandée qu’après ouverture en mode application et clic
explicite. Au premier lancement depuis l’icône, une phrase explique l’intérêt et
le bouton ouvre directement la demande du système. « Plus tard » mène au profil
sans interrompre les prochains lancements ; les réglages restent accessibles.
Un refus ne bloque rien. Les appareils s’abonnent séparément avec un
compte candidat actif et un profil vérifié ; le candidat peut retirer son accord
sur cet appareil. Si la session n’est pas partagée entre le navigateur et la PWA,
la connexion existante s’applique sans copier de jeton dans le manifeste.

`CANDIDATE_PUSH_PUBLIC_KEY` est la clé publique VAPID de l’environnement. Sans
elle, l’installation reste possible, mais l’activation est indisponible.
L’abonnement est distinct des réponses du questionnaire. Les pages métier ne
sont pas stockées hors ligne par le service worker. Un futur avis Push restera
neutre sur l’écran verrouillé. Ce lot n’envoie pas encore de notifications liées
aux offres ou aux messages : raccordement des événements, gestion de l’expiration
des abonnements et recette réelle iOS/Android restent à faire avant un pilote.
Rien n’est déployé par ce changement.

```bash
make test TESTS=tests.candidates.test_agency_app
make test-js JS_TESTS=tests/candidates/agency_app.test.cjs
make run PORT=9068
```

Essai local : `http://127.0.0.1:9068/candidate/`. Aucun mail réel dans une
recette fictive ; pour voir le dernier écran indépendamment du mail, se connecter
avec un candidat de démonstration puis ouvrir `/candidate/app/`.

## Recette sur iPhone

Utiliser une origine HTTPS de recette, une clé publique Web Push propre à cet
environnement et un compte candidat fictif. Partir de l’écran d’installation
après confirmation du projet. Dans Safari, ajouter l’application à l’écran
d’accueil, conserver « Ouvrir comme app web », puis ouvrir la nouvelle icône.
Vérifier que :

1. à l’ouverture, une phrase, « Activer les notifications » et « Plus tard »
   sont visibles, sans demande système automatique ;
2. « Activer les notifications » déclenche la demande ; un refus laisse le
   profil accessible ;
3. après accord et inscription de cet appareil, le profil s’ouvre et les
   réglages permettent de vérifier le statut ;
4. une notification de test envoyée à cet appareil arrive écran verrouillé.
   L’acceptation par le service push ne suffit pas à valider la réception ;
5. le retrait des notifications désabonne cet appareil sans modifier le projet.

Ne pas tester avec des données réelles ni inclure de clé privée, d’abonnement
ou de lien de connexion dans les preuves de recette.
