# Météo vélo

Page météo multi-modèles pour les sorties vélo autour d'Armentières (Nord) et de Vauxrenard (Beaujolais), régénérée automatiquement à 6 h 41 et 17 h 41 (heure de Paris)
par GitHub Actions (`velo_build.py`, données Open-Meteo, Yr, Bright Sky, MeteoAlarm). Aucune donnée personnelle, aucun secret.

- Un bouton en haut de la page change de région ; le choix est mémorisé sur l'appareil. Régions et zones : `REGIONS` et `ZONES` dans `velo_build.py`.
- La page s'installe comme une appli (Chrome › Installer) : manifeste, icônes et service worker dans `pwa/`.
