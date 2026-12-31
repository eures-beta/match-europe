# Recette jetable — assistant conseiller Albert

**Ne jamais fusionner cette branche de test ni la déployer en production.**
Le laboratoire est un outil de démonstration isolé (pas un parcours métier).
Il utilise exclusivement un compte conseiller fictif dans une base de recette
ou locale, avec envoi réel d'e-mails désactivé. Aucun modèle et aucune migration.
Le texte fictif saisi est envoyé à Albert API avec le transport partagé.
La conversation est conservée uniquement dans la mémoire de l'onglet. La
reconnaissance et la synthèse vocales utilisent les capacités du navigateur,
qui peut recourir à des services en ligne. Ne jamais saisir de données réelles.

## Tester

1. Sur la recette HTTPS, ouvrir `/adviser/albert-lab/`. Si nécessaire, choisir
   « Laboratoire vocal Albert » dans le sélecteur de comptes de démonstration.
2. Choisir GPT-OSS 120B ou le modèle configuré. Confirmer l'usage de données
   fictives, puis écrire ou parler. Le microphone seul permet de vérifier le
   texte reconnu avant envoi ; les options lecture et mains libres permettent
   de poursuivre à voix haute. Utiliser Chrome ou Safari. Les autorisations
   et la compatibilité dépendent du navigateur. Le texte reste disponible.
   Déplier « Choisir la voix et le débit » pour comparer les voix disponibles
   sur l'appareil à l'aide d'un extrait. Les voix locales améliorées sont
   préférées en mode automatique si elles sont exposées par le navigateur ;
   une voix en ligne est un choix explicite. Ce n'est pas une nouvelle API
   de synthèse neuronale.
3. Jouer un serveur près de Jarny (trois ans d'expérience, dernière expérience
   il y a deux ans, sans coupures, 2 000 € nets, voiture/train une heure).
   Vérifier naturel, précision des questions, ouverture transfrontalière et
   restauration collective. Donner les compétences plutôt que les supposer.
4. Si intéressé par une piste, demander une présentation du profil. Le brouillon
   employeur apparaît séparément. Donner l'accord fictif dans l'interface et
   écrire la réponse employeur (18 h-minuit, 30 h du mardi au samedi,
   2 500 € brut, stationnement à confirmer). L'assistant revient au candidat.
   Aucun message n'est réellement transmis, aucun CV n'est téléchargé.
5. Poser les questions sur les allocations, coûts de trajet et revenu disponible.
   Les montants, entreprises et trajets du catalogue sont des hypothèses
   d'évaluation, pas des offres/droits réels ni des recherches en ligne.
   Vérifier qu'Albert distingue faits, hypothèses et inconnus.
6. Recommencer avec l'autre modèle. Le référentiel d'entretien privilégie une
   information ou une piste concrète, une seule question si nécessaire, et
   évite le questionnaire. Le montant net illustratif de cette offre n'est
   fourni au modèle qu'après les conditions fictives correspondantes de
   l'employeur. Le repère 40 h est distinct de toute offre.
   Observer le temps de réponse HTTP affiché,
   le ton, les oublis, le nombre de relances, les erreurs et la durée vocale.

La limite par worker (cinq tours/minute et 90/heure, au plus deux appels
modèle par tour) protège la recette partagée. La fermeture de l'onglet efface les messages locaux et interrompt
l'écoute. Les outils de catalogue, trajet et revenu du jeu de test sont déterministes.
Albert extrait des citations des réponses du candidat ; Match Europe ne retient
que des citations présentes dans l’historique, choisit le prochain critère utile,
calcule les estimations et produit le brouillon anonyme sur accord explicite.
Le modèle formule la transition, une seule question est ajoutée par l’application.
Déplier « Ce que Match Europe a retenu et vérifié » pour observer les éléments
retenus et l’outil choisi. Une question directe de trajet interrompt la collecte.
Pas de recherche en temps réel, de rendez-vous, de matching ou de messagerie
connecté au laboratoire ; aucune candidature réelle. Le test porte sur le raisonnement et
la conversation, pas encore sur la fiabilité des données temps réel.

Tests ciblés : `make test TESTS=tests.introductions.test_adviser_lab`.
