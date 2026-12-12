#!/usr/bin/env python3
"""Test en direct EXFINE sur le DSC-HX400V jailbreaké (telnet Tweak) — voir
labo/output/HX400V-EXFINE-FAISABILITE.md §5.

PISTE SECONDAIRE, INUTILE SEULE SUR LE HX400V : l'entrée « Extra fine » n'existe pas dans
la liste du menu de ce modèle (liste Type02, voir docs/04). Ce patch de grisage ne servirait
que si l'entrée existait. Pour tester Extra fine : `raw_exfine_live.py set-exfine --yes`.

Principe : UN octet en RAM (réversible par redémarrage) dans cmn_view_processDataMgr.so :
  CmnViewProcessDataElementCustomImageQuality::isValueGrayedOut, cas « Extra fine » :
  `movs r2,#0x9a` (octets 9a 22, fichier 0x65eca)  ->  `movs r2,#0x9c` (9c 22).
Raisonnement (non testé en direct) : 0x9c est l'inhibition commune aux 3 qualités JPEG ; comme
Fine et Standard s'affichent, 0x9c est « libre », donc tester 0x9c à la place de 0x9a rendrait
Extra fine non grisée.

Sous-commandes (lecture seule sauf mention) :
  selftest                 vérifie l'octet attendu dans le fichier local (hors appareil)
  probe                    trouve le process/la base, lit l'octet live, lit 0x9a/0x9c libre ou non
  patch   --yes            écrit 9c à la place de 9a (RAM)            [ÉCRITURE]
  restore --yes            remet 9a                                   [ÉCRITURE]
  budget-plan              affiche les `bk.elf w` prévus (jamais envoyés)
  budget-read              lit les 2 BKID EXFINE visés (`bk.elf r`)
  budget-apply   --yes     écrit EXFINE_TGT/MAX puis `bk.elf s 0`         [ÉCRITURE PERSISTANTE]
  budget-restore --yes     remet 0 puis `bk.elf s 0`                      [ÉCRITURE PERSISTANTE]
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# Code telnet et memoire partage avec raw_exfine_live.py (version corrigee : robuste a l'echo
# replie, lecture d'octets par od, choix du segment executable).
from raw_exfine_live import Telnet, parse_maps, live_addr, read_bytes_live, write_byte_live  # noqa: E402

HOST_DEFAULT = "192.168.0.30"
LIB = "cmn_view_processDataMgr.so"
FILE_OFF = 0x65eca            # fichier : movs r2,#0x9a
ORIG, PATCHED = 0x9a, 0x9c     # octet bas de l'instruction
LOCAL_LIB = "labo/a-analyser/firmware-hx400v-v210/n15-full/lib/" + LIB

# Combinaison visée par défaut : L 4:3 (réglage d'usine du HX400V), ID issus de BKID-IMAGING-DATSZ.txt
# (0x0005001b/0x0005001a/... pour L_4_3 : voir budget_plan) — remplacés à la volée par lecture du fichier.
BKID_TXT = "labo/output/BKID-IMAGING-DATSZ.txt"


def _need(path):
    if not os.path.exists(path):
        raise SystemExit("fichier introuvable : %s\n  (outil prévu pour être lancé depuis le dossier "
                         "rea/ du projet d'origine, avec le firmware extrait)" % path)
    return path


def find_process(t):
    out = t.run("grep -l %s /proc/[0-9]*/maps" % LIB)
    pids = re.findall(r"/proc/(\d+)/maps", out)
    if not pids:
        raise SystemExit("%s n'est mappée dans aucun process (menu pas encore chargé ? ouvrir le menu Qualité d'image)" % LIB)
    return pids[0]


def read_byte_live(t, pid, addr):
    return read_bytes_live(t, pid, addr, 2)


def selftest():
    d = open(_need(LOCAL_LIB), "rb").read()
    got = d[FILE_OFF:FILE_OFF + 2]
    print("octets fichier à 0x%x : %s (attendu 9a22)" % (FILE_OFF, got.hex()))
    assert got == bytes([ORIG, 0x22]), "le fichier ne correspond pas : arrêt"
    print("OK")


def load_exfine_ids():
    """{(taille,ratio): (id_tgt, id_max)} pour EXFINE, depuis BKID-IMAGING-DATSZ.txt."""
    ids = {}
    for l in open(_need(BKID_TXT)):
        m = re.match(r"(0x[0-9a-f]+)\s+BKID_IMAGING_DATSZ_JPG_(\w+?)_(\d+_\d+)_EXFINE_(TGT|MAX)$", l.strip())
        if m:
            ids.setdefault((m.group(2), m.group(3)), {})[m.group(4)] = int(m.group(1), 16)
    return ids


def budget_values(size, ratio):
    """valeurs en Kio (le firmware multiplie par 1024) : TGT = FINE_MAX, MAX = 1,25 x FINE_MAX
    d'après Backup-210.json local. HYPOTHÈSE à valider en live, pas une valeur Sony."""
    import json
    bk = json.load(open(_need("labo/a-analyser/firmware-hx400v-v210/backup-live/Backup-210.json")))
    idx = {int(p["id"], 16): int.from_bytes(bytes(int(x, 16) for x in p["hex"].split()), "little") for p in bk["properties"]}
    fine_max = None
    for l in open(BKID_TXT):
        m = re.match(r"(0x[0-9a-f]+)\s+BKID_IMAGING_DATSZ_JPG_%s_%s_FINE_MAX$" % (size, ratio), l.strip())
        if m:
            fine_max = idx.get(int(m.group(1), 16))
    if not fine_max:
        raise SystemExit("pas de FINE_MAX non nul pour %s %s" % (size, ratio))
    return fine_max, int(fine_max * 1.25)


def le32hex(v):
    return "".join("%02X" % b for b in v.to_bytes(4, "little"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["selftest", "probe", "patch", "restore", "budget-plan", "budget-read",
                                    "budget-apply", "budget-restore"])
    ap.add_argument("--host", default=HOST_DEFAULT)
    ap.add_argument("--yes", action="store_true", help="autorise les écritures")
    ap.add_argument("--size", default="L")
    ap.add_argument("--ratio", default="4_3")
    a = ap.parse_args()

    if a.cmd == "selftest":
        return selftest()

    if a.cmd.startswith("budget"):
        all_ids = load_exfine_ids()
        if (a.size, a.ratio) not in all_ids:
            raise SystemExit("combinaison inconnue %s %s ; disponibles : %s" % (
                a.size, a.ratio, ", ".join("%s %s" % k for k in sorted(all_ids))))
        ids = all_ids[(a.size, a.ratio)]
        print("ATTENTION : la syntaxe de `bk.elf w` pour une valeur de 4 octets n'a pas été "
              "vérifiée sur le boîtier ; relire chaque valeur avant `bk.elf s 0`.")
        tgt_v, max_v = budget_values(a.size, a.ratio)
        plan = [("bk.elf w %x %s" % (ids["TGT"], le32hex(tgt_v)), "bk.elf r %x" % ids["TGT"]),
                ("bk.elf w %x %s" % (ids["MAX"], le32hex(max_v)), "bk.elf r %x" % ids["MAX"])]
        undo = ["bk.elf w %x 00000000" % ids["TGT"], "bk.elf w %x 00000000" % ids["MAX"]]
        if a.cmd == "budget-plan":
            print("combinaison %s %s : TGT=0x%x -> %d Kio, MAX=0x%x -> %d Kio (hypothèse)" % (
                a.size, a.ratio, ids["TGT"], tgt_v, ids["MAX"], max_v))
            for w, _ in plan: print("  ", w)
            print("  puis: bk.elf s 0     (annulation:", "; ".join(undo), "; bk.elf s 0 )")
            return
        t = Telnet(a.host)
        try:
            if a.cmd == "budget-read":
                for _, r in plan: print(r, "->", t.run(r))
                return
            if not a.yes:
                raise SystemExit("écriture persistante : relancer avec --yes "
                                 "(sauvegarder le backup complet avant)")
            cmds = [w for w, _ in plan] if a.cmd == "budget-apply" else undo
            for c in cmds:
                print(c, "->", t.run(c))
            print("bk.elf s 0 ->", t.run("bk.elf s 0"))
            for _, r in plan: print(r, "->", t.run(r))
        finally:
            t.close()
        return

    t = Telnet(a.host)
    try:
        pid = find_process(t)
        maps = parse_maps(t.run("cat /proc/%s/maps" % pid), LIB)
        addr = live_addr(maps, FILE_OFF)
        if addr is None:
            raise SystemExit("offset 0x%x hors des segments mappés de %s : %s" % (FILE_OFF, LIB, maps))
        print("process %s, %s mappée : %s ; octet visé @ 0x%x (décimal %d)" % (
            pid, LIB, [(hex(s), hex(e), hex(o), p) for s, e, o, p in maps], addr, addr))
        cur = read_byte_live(t, pid, addr)
        print("octets live :", cur.hex(), "(9a22 = d'origine, 9c22 = patché)")
        if a.cmd == "probe":
            return
        if not a.yes:
            raise SystemExit("écriture : relancer avec --yes")
        want = PATCHED if a.cmd == "patch" else ORIG
        expect_now = ORIG if a.cmd == "patch" else PATCHED
        if cur != bytes([expect_now, 0x22]):
            raise SystemExit("octets courants inattendus (%s, attendu %02x22) : arrêt sans rien écrire"
                             % (cur.hex(), expect_now))
        write_byte_live(t, pid, addr, want)
        after = read_byte_live(t, pid, addr)
        print("après écriture :", after.hex())
        if after != bytes([want, 0x22]):
            raise SystemExit("ÉCHEC de vérification — relancer `restore --yes` ou redémarrer l'appareil")
        print("OK")
    finally:
        t.close()


if __name__ == "__main__":
    main()
