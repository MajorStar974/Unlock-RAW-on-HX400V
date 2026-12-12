#!/bin/sh
# usage: dis_plt.sh <lib.so> <adresse_hex> <nb_instr> [bits]
#   Désassemblage rizin avec les noms des fonctions importées résolus (via plt.py).
#   bits : 16 = Thumb (défaut, c'est le mode du code des .so du HX400V), 32 = ARM.
LIB="$1"; ADDR="$2"; N="$3"; BITS="${4:-16}"; D="$(dirname "$0")"
if [ -z "$LIB" ] || [ -z "$ADDR" ] || [ -z "$N" ]; then
  sed -n '2,4p' "$0"; exit 2
fi
[ -f "$D/../../env.sh" ] && . "$D/../../env.sh" >/dev/null 2>&1
TXT=$(rizin -qc "e asm.arch=arm; e asm.bits=$BITS; e scr.color=0; pd $N @ $ADDR" "$LIB" 2>/dev/null)
STUBS=$(echo "$TXT" | grep -oE "blx? +0x[0-9a-f]+" | awk '{print $2}' | sed 's/0x//' | sort -u)
MAP=$(python3 -I "$D/plt.py" "$LIB" $STUBS 2>/dev/null)
echo "$TXT" | while IFS= read -r l; do
  t=$(echo "$l" | grep -oE "blx? +0x[0-9a-f]+" | awk '{print $2}' | sed 's/0x//')
  n=""
  [ -n "$t" ] && n=$(echo "$MAP" | grep "^0x$t " | grep -v "pas un stub\|hors du fichier" | sed 's/.*-> //; s/ *\[GOT.*//')
  if [ -n "$n" ]; then echo "$l   ; $n"; else echo "$l"; fi
done | cut -c1-190
