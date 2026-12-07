# Retirer un parcours ou une route

Avant la revue, partir du point d’entrée retiré et examiner ses références dans le diff et dans le dépôt : liens, noms de routes, vues, formulaires, templates, ressources, services, données de démonstration et tests. Supprimer le code qui n’a plus de point d’entrée ni d’appelant utile dans le même changement. Suivre aussi les références indirectes (registre Django, signaux, tâches et commandes), les obligations de compatibilité et le graphe des migrations.

Pour chaque élément conservé, identifier son appelant actif ou documenter la raison du maintien. Vérifier la destination du parcours de remplacement, les droits et refus, et la réponse attendue de l’ancienne URL. Dans la PR, donner les points d’entrée vérifiés et les vestiges retirés.

Rejeu sur la PR #305 : l’ancienne liste et le détail par revue étaient sortis de la navigation. La règle demande de retirer les deux templates, l’adaptateur et la route remplacée, puis de remplacer l’appel du peuplement à l’ancien service de planification. Elle conserve le formulaire et les fonctions de relance parce que la fiche de suivi actuelle s’en sert.
