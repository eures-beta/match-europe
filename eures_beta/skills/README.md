# Compétences partagées

Cette application porte les catalogues ESCO de compétences, les suggestions par métier et le composant commun aux formulaires candidat et employeur. Les réponses personnelles restent dans ces applications métier.

- [data/](data/) : sélections et sources officielles.
- [models.py](models.py) : suggestions communes versionnées.
- [common_source.py](common_source.py) : sources vérifiées ; seuls les libellés
  demandés sont conservés en cache, sans charger l'index multilingue complet.
- [migrations/](migrations/) : transfert du modèle sans déplacement de sa table.
- [tests/skills/](../../tests/skills/) : services, formulaires intégrés et conservation des données.
- [../occupations/](../occupations/) : référentiels et recherche des métiers.

- [Catalogue commun](../../docs/COMMON_OCCUPATION_SKILLS.md) : regroupements exacts et choix de compétences ESCO/ROME, sources et limites.

- [offer_suggestions.py](offer_suggestions.py) : propositions propres au descriptif,
  extraits littéraux vérifiés et validation explicite ; aucun cache partagé du texte.
- [static/](static/) : composant de choix et propositions transitoires par offre.

- [job_details.py](job_details.py) : connaissances et extension chauffage versionnée, valeurs distinctes candidat/employeur, validation des réponses réutilisables.

`job_details.text_topic_reference` et `reusable` valident aussi les identités littérales des mentions de conversation : aucune équivalence par synonyme, traduction ou matériau voisin.
