# Icônes

Icônes de la [Europa Component Library](https://github.com/ec-europa/europa-component-library)
(paquet `@ecl/resources-eu-icons`, licence EUPL-1.2), reprises sans modification du tracé.

[Retour au design system](../)

Chaque fichier contient un seul tracé `id="icon"`, sans couleur : il prend la couleur du texte.
L'afficher avec le fragment [eures/icon.html](../../../templates/eures/icon.html) :

```django
{% include "eures/icon.html" with name="global" class="home-outlook-icon" %}
```

- [digital.svg](digital.svg) — Curseurs de réglage.
- [global.svg](global.svg) — Globe.
- [growth.svg](growth.svg) — Courbe de croissance.
- [logged-in.svg](logged-in.svg) — Personne validée.
- [organigram.svg](organigram.svg) — Organigramme.
