# Reprise — score de matching directement visible

Branche `codex/restore-visible-matching-score`, issue du commit livré `147988f`.
La capture d’Eric montre que la note sur 100 était masquée dans le volet fermé
« Points expérimentaux ». Le composant partagé `matching/evidence.html` affiche
maintenant « Score : … / 100 » avant les critères évalués ; les explications des
poids restent repliables. Aucun changement de calcul, de modèle ou de migration.

La régression de rendu vérifie en FR/EN/DE que la note apparaît avant les critères
et hors du volet. Neuf tests ciblés réussis, contrôles Django/migrations, Black,
HTML, JavaScript/CSS, syntaxe JS, gettext et budgets documentaires réussis.
Aucun contrôle visuel navigateur ni appel Albert réel pour cette correction.

La PR #313 reste une relecture rétrospective du lot déjà livré ; ne pas la fusionner.
Cette correction doit être revue dans une PR distincte vers `main`.
Aucune nouvelle livraison de cette correction n’a été effectuée.
