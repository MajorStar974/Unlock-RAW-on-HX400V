#!/bin/sh
# Lance le déclencheur à distance (page http://127.0.0.1:8766/ dans le navigateur).
# Avant : sur le boîtier, MENU -> « Commande via smartphone », et connecter cet appareil au
# Wi-Fi qu'il affiche. Arguments passés tels quels, par exemple : ./declencheur.sh diagnostic
cd "$(dirname "$0")" && exec python3 -I tools/hx400v_declencheur.py "$@"
