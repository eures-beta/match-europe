# Coccinelle

[ladybird.css](ladybird.css) borne le trajet au viewport, réserve une cible de
44 px pour le dessin de 24 px et respecte les zones sûres, l'impression et la
réduction des mouvements. La pause arrête également le changement de direction.

[ladybird.js](ladybird.js) affiche le message fourni par gettext pendant une
seconde, relance ce délai à chaque clic et gère la pause sans stockage ni réseau.
Le composant reste masqué si JavaScript est désactivé. Les fragments sont dans
[les templates communs](../../templates/includes/).

Vérifier avec `make ladybird-test`. Vérifier aussi au navigateur le redimensionnement,
le clavier, le clic/toucher et `prefers-reduced-motion` en FR/EN/DE.

[Retour aux ressources](../)
