#!/bin/sh
# Lance le panneau de contrôle (page http://127.0.0.1:8765/ dans le navigateur).
# Usage : ./panneau.sh [adresse du boîtier]      (défaut : 192.168.0.30)
# Prérequis : boîtier allumé, telnet actif (OpenMemories), sur le même réseau. Ctrl+C pour arrêter.
cd "$(dirname "$0")" && exec python3 -I tools/hx400v_panneau.py --host "${1:-192.168.0.30}"
