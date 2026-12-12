"""Tests de tools/raw_exfine_live.py et tools/hx400v_panneau.py contre un faux boitier
(tests/fakecam.py). Aucune camera necessaire ; rien n'est laisse sur le disque.

usage : python3 -I tests/test_fakecam.py
"""
import contextlib, http.client, io, json, os, re, struct, sys, threading, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fakecam as FC  # noqa: E402
from fakecam import R, HERE, STATE, FAKE, BASE, MEM, reset, state, mem_reset, mem_root, start  # noqa: E402
import hx400v_panneau as P  # noqa: E402  (tools/ est deja dans sys.path via fakecam)


def check(label, cond):
    print(("  OK   " if cond else "  ECHEC ") + label)
    return cond


ok = True
save_dir = os.path.join(HERE, "sauvegardes")
os.system("rm -rf '%s'" % save_dir)
PORT = start()

print("A. run() avec echo replie : sortie exacte")
reset(); t = R.Telnet("127.0.0.1", port=PORT)
out = t.run("echo debut; echo " + "x" * 120 + "; echo fin")
ok &= check("sortie = 3 lignes attendues, sans echo", out == "debut\n" + "x" * 120 + "\nfin")
v, raw = R.bk_read(t, R.BK_FILETYPE)
ok &= check("bk_read 0x01070013 = 00", v == b"\x00")
v, raw = R.bk_read(t, 0x00050088)
ok &= check("bk_read 4 octets = c6990000", v == bytes.fromhex("c6990000"))
got = R.budget_octets(v)
ok &= check("c6990000 = 39366, soit 40310784 octets apres << 10",
            got == (39366, 5184 * 3888 * 2))
ok &= check("40310784 n'est pas stocke c6 99 00 00",
            (5184 * 3888 * 2).to_bytes(4, "little") != bytes.fromhex("c6990000"))

print("B. raw-on refuse sans --yes, n'ecrit rien")
try:
    R.cmd_bk_set(t, [(R.BK_FILETYPE, R.FILETYPE_RAW)], False, "x", save_dir); ok &= check("refus", False)
except SystemExit:
    ok &= check("refus sans --yes", state()["01070013"] == "00")

print("C. raw-on --yes : sauvegarde, ecrit 02, verifie")
with contextlib.redirect_stdout(io.StringIO()):
    R.cmd_bk_set(t, [(R.BK_FILETYPE, R.FILETYPE_RAW)], True, "x", save_dir)
saves = sorted(os.listdir(save_dir))
ok &= check("valeur ecrite = 02", state()["01070013"] == "02")
ok &= check("une sauvegarde creee", len(saves) == 1)
sv = json.load(open(os.path.join(save_dir, saves[0])))["valeurs"]
ok &= check("sauvegarde = valeurs d'avant (00 / 01)", sv == {"0x01070013": "00", "0x01070014": "01"})

print("D. restore-saved --yes : remet 00")
with contextlib.redirect_stdout(io.StringIO()):
    R.cmd_restore_saved(t, True, save_dir, None)
ok &= check("type de fichier revenu a 00", state()["01070013"] == "00")
ok &= check("qualite inchangee (01)", state()["01070014"] == "01")

print("E. qualite d'origine Standard (00) : restore-saved la preserve")
reset(**{"01070014": "00"}); os.system("rm -rf '%s'" % save_dir)
with contextlib.redirect_stdout(io.StringIO()):
    R.cmd_bk_set(t, [(R.BK_FILETYPE, R.FILETYPE_RAW)], True, "x", save_dir)
    time.sleep(1.1)
    R.cmd_restore_saved(t, True, save_dir, None)
ok &= check("qualite Standard preservee (00)", state()["01070014"] == "00")

print("F. lecture impossible avant ecriture : RIEN n'est ecrit")
reset(); st = state(); del st["01070014"]; json.dump(st, open(STATE, "w"))
try:
    with contextlib.redirect_stdout(io.StringIO()):
        R.cmd_bk_set(t, [(R.BK_FILETYPE, R.FILETYPE_RAW)], True, "x", save_dir)
    ok &= check("arret", False)
except SystemExit:
    ok &= check("arret, type de fichier toujours 00", state()["01070013"] == "00")

print("G. refus d'ecrire le selecteur (lecture seule)")
reset()
try:
    with contextlib.redirect_stdout(io.StringIO()):
        R.write_and_check(t, [(R.BK_SELECTOR, 0)])
    ok &= check("refus", False)
except SystemExit:
    ok &= check("refus, selecteur toujours 11", state()["01070316"] == "11")

print("H. menu : la bibliotheque leurre est ignoree")
maps = R.parse_maps(open(os.path.join(FAKE, "proc", "144", "maps")).read(), R.LIB)
ok &= check("base = 0x%x (pas le leurre 0xa88f000)" % BASE, R.lib_base(maps) == BASE)

print("I. menu-probe : lecture seule, etat d'origine")
mem_reset(); before = mem_root(); buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    R.cmd_menu(t, "probe", False)
ok &= check("etat lu = origine", "etat : origine" in buf.getvalue())
ok &= check("memoire inchangee", mem_root() == before)

print("J. menu-raw sans --yes : refus, rien d'ecrit")
try:
    with contextlib.redirect_stdout(io.StringIO()):
        R.cmd_menu(t, "raw", False)
    ok &= check("refus", False)
except SystemExit:
    ok &= check("refus, memoire inchangee", mem_root() == before)

print("K. menu-raw --yes : liste Type01 / 4, releve des reglages avant")
reset(**{"010708fd": "00", "01070832": "01", "01070ab1": "00", "01070ab2": "01"})   # aa9/aaa absents
os.system("rm -rf '%s'" % save_dir); before_bk = state()
with contextlib.redirect_stdout(io.StringIO()):
    R.cmd_menu(t, "raw", True, "x", save_dir)
r = mem_root()
snaps = [f for f in os.listdir(save_dir) if f.startswith("menu-")]
snap = json.load(open(os.path.join(save_dir, snaps[0])))["valeurs"] if len(snaps) == 1 else {}
ok &= check("un releve menu-*.json cree", len(snaps) == 1)
ok &= check("releve : type/qualite/copies lus, absents notes ILLISIBLE",
            snap.get("0x01070013") == "00" and snap.get("0x01070832") == "01"
            and snap.get("0x01070aa9") == "ILLISIBLE")
ok &= check("aucun reglage ecrit par menu-raw", state() == before_bk)
ok &= check("restore-saved ignore ce releve", R.latest_save(save_dir) is None)
ok &= check("liste = Type01, nombre = 4", r[1:] == (BASE + R.VA_LIST_TYPE01, 4))
ok &= check("vptr intact", r[0] == before[0])
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    R.cmd_menu(t, "raw", True)
ok &= check("2e menu-raw : deja patche, rien a faire", "deja" in buf.getvalue() and mem_root() == r)

print("L. menu-restore --yes : liste Type02 / 2")
with contextlib.redirect_stdout(io.StringIO()):
    R.cmd_menu(t, "restore", True)
ok &= check("retour exact a l'origine", mem_root() == before)

print("L2. aucun etat intermediaire dangereux (liste Type02 + nombre 4) entre les deux mots")
seen, orig_w = [], R.write_bytes_live
def spy(*a):
    out = orig_w(*a); seen.append(mem_root()[1:]); return out
R.write_bytes_live = spy
with contextlib.redirect_stdout(io.StringIO()):
    R.cmd_menu(t, "raw", True); R.cmd_menu(t, "restore", True)
R.write_bytes_live = orig_w
ok &= check("4 ecritures, jamais (Type02, 4) : %s" % [("0x%x" % a, n) for a, n in seen],
            len(seen) == 4 and (BASE + R.VA_LIST_TYPE02, 4) not in seen)

print("M0. liste Type01 alteree en memoire : RIEN n'est ecrit")
mem_reset()
with open(MEM, "r+b") as f:
    f.seek(BASE + R.VA_NUM_TYPE01); f.write(struct.pack("<I", 9))
before = mem_root()
try:
    with contextlib.redirect_stdout(io.StringIO()):
        R.cmd_menu(t, "raw", True)
    ok &= check("arret", False)
except SystemExit:
    ok &= check("arret, memoire inchangee", mem_root() == before)

print("M. vptr inattendu : RIEN n'est ecrit")
mem_reset(vptr_ok=False); before = mem_root()
try:
    with contextlib.redirect_stdout(io.StringIO()):
        R.cmd_menu(t, "raw", True)
    ok &= check("arret", False)
except SystemExit:
    ok &= check("arret, memoire inchangee", mem_root() == before)

print("N. menu-scan : lecture seule de tous les menus")
mem_reset()
with open(MEM, "rb") as f:
    snap_mem = f.read()
pid, base, res = R.scan_menus(t)
q, iso, drv = res["StlImageQuality"], res["ISOSensitivity"], res["DriveMode"]
ok &= check("Qualite : liste Type02, cachees = RAW, RAW+JPEG, Extra fine",
            q["utilisees"] == {"Type02": 1} and set(q["cachees"]) == {"RAW", "RAW_JPEG", "ExtraFine"})
iso_all = {e["nom"] for v in FC.MENUS["familles"]["ISOSensitivity"]["variantes"].values() for e in v["entrees"]}
iso_t11 = {e["nom"] for e in FC.MENUS["familles"]["ISOSensitivity"]["variantes"]["Type11"]["entrees"]}
ok &= check("ISO : Type11 seul (le noeud leurre au mauvais nombre est ignore)", iso["utilisees"] == {"Type11": 1})
ok &= check("ISO : cachees = toutes les autres entrees (%d)" % len(iso_all - iso_t11),
            set(iso["cachees"]) == iso_all - iso_t11)
ok &= check("Drive mode : Type08", drv["utilisees"] == {"Type08": 1})
ok &= check("menus non construits signales (cachees = None)",
            all(r["cachees"] is None for f, r in res.items() if not r["utilisees"]))
with open(MEM, "rb") as f:
    ok &= check("memoire inchangee par le scan", f.read() == snap_mem)
ok &= check("aucun fichier ecrit dans /tmp par le scan",
            os.listdir(os.path.join(FAKE, "tmp")) == [])
ok &= check("sans od ni hexdump (comme le HX400V) : lecture par busybox cmp", R.convertisseur(t)[0] == "cmp")
t.close()

print("N2. memes resultats avec od disponible")
FC.outils_complets(True)
t2 = R.Telnet("127.0.0.1", port=PORT)
pid2, base2, res2 = R.scan_menus(t2)
ok &= check("convertisseur od choisi", R.convertisseur(t2)[0] == "od")
ok &= check("scan identique (od / cmp)", res2 == res)
t2.close()
FC.outils_complets(False)
t = R.Telnet("127.0.0.1", port=PORT)
mem_reset()
with open(MEM, "r+b") as f:                       # octets delicats : \r \n \xff et zeros
    f.seek(BASE + 0x1000); f.write(b"\x0d\x0a\xff\x00\x00\x41\x00")
ok &= check("lecture exacte d'octets delicats par cmp (0d 0a ff 00 00 41 00)",
            R.read_bytes_live(t, "144", BASE + 0x1000, 7) == b"\x0d\x0a\xff\x00\x00\x41\x00")
ok &= check("lecture au-dela de la fin : refusee (b'')", R.read_bytes_live(t, "144", BASE + 0x1d0000 - 2, 8) == b"")
t.close()

print("O. panneau : securite de l'API")
mem_reset(); reset(); os.system("rm -rf '%s'" % save_dir)
srv = P.make_server(P.Panneau("127.0.0.1", PORT, save_dir), 0)
WPORT = srv.server_address[1]
srv.server_close()
PAN = P.Panneau("127.0.0.1", PORT, save_dir)
srv = P.make_server(PAN, WPORT)
threading.Thread(target=srv.serve_forever, daemon=True).start()
JETON = srv.jeton


def appel(method, path, body=None, jeton=JETON, host=None, ctype="application/json"):
    c = http.client.HTTPConnection("127.0.0.1", WPORT, timeout=300)
    h = {"Host": host or "127.0.0.1:%d" % WPORT}
    if jeton:
        h["X-Panneau-Jeton"] = jeton
    data = None
    if body is not None:
        data = json.dumps(body).encode(); h["Content-Type"] = ctype
    c.request(method, path, body=data, headers=h)
    r = c.getresponse(); raw = r.read(); c.close()
    try:
        return r.status, json.loads(raw)
    except ValueError:
        return r.status, raw.decode("utf-8", "replace")


st_, page = appel("GET", "/", jeton=None)
ok &= check("page servie, jeton dedans", st_ == 200 and JETON in page)
ok &= check("API sans jeton : 403", appel("GET", "/api/etat", jeton=None)[0] == 403)
ok &= check("API avec un faux jeton : 403", appel("GET", "/api/etat", jeton="x" * 32)[0] == 403)
ok &= check("Host etranger (rebinding DNS) : 403", appel("GET", "/api/etat", host="evil.example:80")[0] == 403)
ok &= check("POST sans JSON : 415",
            appel("POST", "/api/appliquer", {"a": 1}, ctype="text/plain")[0] == 415)

print("P. panneau : etat, avertissements et confirmations, patch, restauration, scan")
st_, e = appel("GET", "/api/etat")
ok &= check("etat : type 00, qualite 01, menu d'origine",
            st_ == 200 and e["type_fichier"] == "00" and e["qualite"] == "01" and e["menu_qualite"] == "origine")
ok &= check("etat : les avertissements sont fournis (RAW seul, Extra fine, menu)",
            set(e.get("avertissements", {})) == {"type_01", "qualite_02", "menu"})
st_, e = appel("POST", "/api/appliquer", {"type_fichier": "01", "qualite": "01", "menu_qualite": False})
ok &= check("RAW seul sans confirmation : refuse, rien d'ecrit, bug de place explique",
            st_ == 409 and state()["01070013"] == "00" and not os.path.isdir(save_dir)
            and "place" in e.get("erreur", "").lower())
st_, e = appel("POST", "/api/appliquer", {"type_fichier": "07", "qualite": "01", "menu_qualite": False})
ok &= check("valeur hors liste : refusee", st_ == 409 and state()["01070013"] == "00")
st_, e = appel("POST", "/api/appliquer", {"type_fichier": "01", "qualite": "01", "menu_qualite": False,
                                          "accepte_non_teste": True})
ok &= check("RAW seul confirme : ecrit 01", st_ == 200 and state()["01070013"] == "01")
st_, e = appel("POST", "/api/appliquer", {"type_fichier": "01", "qualite": "02", "menu_qualite": False})
ok &= check("Extra fine sans confirmation : refusee (non testee), qualite inchangee",
            st_ == 409 and "test" in e.get("erreur", "").lower() and state()["01070014"] == "01")
st_, e = appel("POST", "/api/appliquer", {"type_fichier": "02", "qualite": "01", "menu_qualite": False})
ok &= check("RAW+JPEG sans confirmation : ecrit 02 (pas d'avertissement), sauvegarde faite",
            st_ == 200 and state()["01070013"] == "02" and R.latest_save(save_dir) is not None)
before = mem_root()
st_, e = appel("POST", "/api/appliquer", {"type_fichier": "02", "qualite": "01", "menu_qualite": True})
ok &= check("RAW au menu sans confirmation : refuse, memoire inchangee", st_ == 409 and mem_root() == before)
st_, e = appel("POST", "/api/appliquer", {"type_fichier": "02", "qualite": "01", "menu_qualite": True,
                                          "accepte_non_teste": True})
ok &= check("RAW au menu confirme : liste Type01 / 4",
            st_ == 200 and mem_root()[1:] == (BASE + R.VA_LIST_TYPE01, 4))
st_, e = appel("POST", "/api/appliquer", {"type_fichier": "02", "qualite": "01", "menu_qualite": False})
ok &= check("menu decoche : liste d'origine", st_ == 200 and mem_root() == before)
time.sleep(1.1)
st_, e = appel("POST", "/api/restaurer", {})
ok &= check("restaurer : remet l'etat d'avant le dernier patch (type 01)",
            st_ == 200 and state()["01070013"] == "01")
st_, e = appel("POST", "/api/scan", {})
qs = [m for m in e.get("menus", []) if m["menu"] == "StlImageQuality"] if st_ == 200 else []
ok &= check("scan : Qualite avec RAW cache, resultat enregistre",
            len(qs) == 1 and "RAW" in qs[0]["cachees"] and os.path.exists(e["fichier"]))
print("Q. panneau : cas d'erreur")
mem_reset(vptr_ok=False); reset()
st_, e = appel("POST", "/api/appliquer", {"type_fichier": "02", "qualite": "01", "menu_qualite": True,
                                           "accepte_non_teste": True})
ok &= check("menu illisible + RAW au menu : refuse AVANT toute ecriture (type toujours 00)",
            st_ == 409 and state()["01070013"] == "00")
mem_reset()
PAN.scan = lambda: 1 / 0
st_, e = appel("POST", "/api/scan", {})
ok &= check("erreur inattendue : reponse 500 avec message", st_ == 500 and "ZeroDivisionError" in e.get("erreur", ""))
srv.shutdown(); srv.server_close()

FC.cleanup()
print("\nRESULTAT :", "TOUS LES TESTS PASSENT" if ok else "DES TESTS ECHOUENT")
sys.exit(0 if ok else 1)
