# Faire évoluer des données JSON persistées

Un `JSONField` accepte différentes formes sous un même schéma SQL. Le code de
lecture doit traiter les formes déjà écrites, notamment dans les historiques.

1. Relever les formes produites par les versions livrées, les clés obligatoires
   et facultatives, et les lecteurs. Inclure les entrées absentes ou nulles si
   elles sont possibles. Construire des fixtures fictives à partir de ces formes.
2. À la frontière de lecture, valider le type avant d’indexer une valeur et
   normaliser les formes reconnues. Préserver les données de l’historique.
   Pour une forme inconnue, signaler une information indisponible sur les écrans
   de lecture. Si une décision, un droit ou un consentement en dépend, refuser
   cette action en expliquant la donnée manquante.
3. Tester le véritable lecteur avec une ligne enregistrée dans l’ancien format,
   puis dans le nouveau. Si possible, faire échouer le premier test avec le code
   précédent. Une fixture créée uniquement par le nouveau code est insuffisante.
4. Si un format unique est nécessaire, déployer d’abord le lecteur compatible,
   puis le nouveau producteur et une migration de données explicite testée sur
   une copie isolée. Garder le lecteur compatible tant que d’anciennes lignes,
   des écritures concurrentes ou un retour arrière peuvent réintroduire ce format.

Exemples pour une page de suivi conseiller : `presented.expected` a pu être
enregistré comme texte de temps de travail alors qu’un lecteur attend désormais
un objet avec `arrangement`. Une activité technique peut porter `reference`
dans `presented` seulement. Tester les deux formes dans chaque cas : `TypeError`
et `KeyError` sont deux manifestations du même contrat de lecture incomplet.

Un correctif urgent indépendant d’une amélioration fonctionnelle a sa propre PR,
avec son test de régression et sa procédure de livraison. Avant ouverture,
vérifier si chaque changement peut être relu, livré ou annulé séparément. Si oui,
séparer les PR. Deux changements peuvent se suivre dans la pile si l’un dépend
de l’autre. Documenter une dépendance réelle lorsque la séparation est impossible.
