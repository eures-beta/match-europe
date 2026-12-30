# Coccinelle

[ladybird.css](ladybird.css) borne le trajet au viewport, réserve une cible de
44 px pour le dessin de 24 px et respecte les zones sûres, l'impression et la
réduction des mouvements. Le trajet sinueux comprend de petits retours et des rotations du corps ; les
pattes alternent. Le clic arrête tout le mouvement pendant le message ; la marche reprend
automatiquement après une seconde. Sous réduction des mouvements (notamment
Android), un bouton de reprise permet de lancer volontairement l’animation.
Le survol et le focus clavier ne suspendent pas la promenade.

[ladybird.js](ladybird.js) affiche le message fourni par gettext pendant une
seconde, relance ce délai à chaque clic et gère la pause sans stockage ni réseau.
Le composant reste masqué si JavaScript est désactivé. Les fragments sont dans
[les templates communs](../../templates/includes/).

Vérifier avec `make ladybird-test`. Vérifier aussi au navigateur le redimensionnement,
le clavier, le clic/toucher et `prefers-reduced-motion` en FR/EN/DE.

[Retour aux ressources](../)
