#!/usr/bin/env python3
"""Activer / desactiver le RAW sur un DSC-HX400V jailbreake (telnet OpenMemories: Tweak).

LA RECETTE (6 dec. 2026, voir docs/03 et docs/10) : le reglage backup 0x01070013
(type de fichier) passe de 00 (JPEG seul) a 02 (RAW + JPEG), puis synchronisation.
Rien n'est flashe, aucun code n'est modifie. Retour : remettre 00 (docs/12).

Commandes usuelles :
  status                  lit type de fichier, qualite, selecteur + ecritures
                          d'essais anterieurs (budgets RAW, gate)        [lecture]
  raw-on      --yes       type de fichier = 02 (RAW + JPEG)              [PERSISTANT]
  raw-off     --yes       type de fichier = 00 (JPEG seul)               [PERSISTANT]
  restore-saved --yes     remet les valeurs sauvegardees avant la derniere
                          ecriture (ou celles de --from FICHIER)         [PERSISTANT]

RAW au menu natif (EXPERIMENTAL, en memoire, efface au redemarrage ; voir docs/13) :
  menu-probe              verifie le noeud racine Qualite en memoire     [lecture]
  menu-raw     --yes      liste du menu -> Type01 (RAW, RAW+JPEG, Fine,
                          Standard ; sans Extra fine) ; 2 mots ecrits    [MEMOIRE]
  menu-restore --yes      liste d'origine (Fine, Standard)               [MEMOIRE]
  menu-scan [--out F]     lit, pour TOUS les menus, la liste utilisee par le
                          boitier et les entrees cachees                 [lecture]

Avant CHAQUE ecriture persistante, l'outil relit les valeurs actuelles et les
enregistre sur le PC dans ./sauvegardes-hx400v/bk-AAAAMMJJ-HHMMSS.json. Si une
lecture echoue, il n'ecrit rien. Apres l'ecriture, il relit et verifie.

Autres commandes :
  selftest [--lib CHEMIN] verifie la cible du patch dans CautionConfig.so extrait
  probe                   process im.elf, octet du selecteur en memoire, reglages
  patch / restore --yes   patch MEMOIRE du selecteur de liste (cmp r3,#0x1e <-> #0).
                          Aucun effet visible constate le 6 dec. : _getSubNode n'est
                          appele qu'une fois, par le constructeur (docs/13). Efface au
                          redemarrage. Inutile : utiliser raw-on, ou menu-raw.
  set-raw     --yes       = raw-on
  set-exfine  --yes       qualite = 02 (Extra fine, NON TESTE)           [PERSISTANT]
  bk-restore  --yes       = restore-saved s'il existe une sauvegarde ; sinon remet
                          type 00 et qualite 01 (suppose que la qualite d'origine
                          etait Fine)                                    [PERSISTANT]
  trace --tag avant|apres vidages des logs ulogio avant / apres une photo, compares
                          sur le PC. Ecrit de petits fichiers dans /tmp du boitier
                          (memoire interne, pas de la RAM).

Securite : ne jamais ecrire 0x01070316 (selecteur, lecture seule) ; ne jamais
utiliser `ulogio.elf telnet/crash/mb/mw/ml/mf/mu/uipc` ; ne jamais flasher.
Sauvegarder le backup complet avec ton outil habituel avant la premiere ecriture.
"""
import argparse, json, os, re, socket, struct, sys, time

HOST_DEFAULT = "192.168.0.30"
LIB = "CautionConfig.so"
FILE_OFF = 0x108cb0            # fichier : cmp r3,#0x1e  (octets 1e 2b)
ORIG, PATCHED = 0x1e, 0x00    # octet bas (immediat) de l'instruction cmp
OPCODE = 0x2b                 # octet haut de cmp r3,#imm (sert a verifier l'alignement)
LOCAL_LIB = "labo/a-analyser/firmware-hx400v-v210/n15-full/lib/" + LIB

BK = "bk.elf"                 # binaire backup sur le HX400V (/usr/bin/bk.elf)
BK_FILETYPE = 0x01070013      # 00 = JPEG ; 02 = RAW+JPEG (observe) ; 01 non teste ; attr 0x60
BK_QUALITY  = 0x01070014      # 0 = Standard, 1 = Fine, 2 = Extra fine ; attr 0x60
BK_SELECTOR = 0x01070316      # 0x11 sur le HX400V (liste Type02) ; READ_ONLY : NE JAMAIS ECRIRE
FILETYPE_RAW, FILETYPE_JPEG = 0x02, 0x00
QUALITY_EXFINE, QUALITY_FINE = 0x02, 0x01
WRITABLE = {BK_FILETYPE, BK_QUALITY}          # seuls reglages que l'outil ecrit / restaure

# Ecritures faites lors d'essais anterieurs (15-17 nov. 2026) sur le boitier de reference.
# Leur necessite pour le RAW n'est PAS isolee : `status` les affiche pour tracer l'etat.
BK_EXTRA = [("budget RAW", 0x00050088), ("budget RAW APS-C", 0x000501bc),
            ("gate dev RAW", 0x003c03b4)]
# Les deux budgets sont des entiers petit-boutistes. CalcStillData_RAW les decale de 10 bits
# (Exchg_Byte, voir docs/04) : c6 99 00 00 = 39366, et 39366 << 10 = 40310784 octets.
BUDGET_IDS = {0x00050088, 0x000501bc}
# Copies que le menu Qualite (CustomImageQuality::setValue, cmn_view_processDataMgr.so 0x65f1c)
# ecrit quand on y choisit une entree : si WrapperSettingUtil::isMR() est vrai, 8fd/ab1 (type) et
# 832/ab2 (qualite) ; sinon aa9 (type) et aaa (qualite). Leur role n'est pas etabli. L'outil ne les
# ECRIT jamais ; il les lit (status) et les note avant menu-raw.
BK_MENU_COPIES = [("isMR type 8fd", 0x010708fd), ("isMR qualite 832", 0x01070832),
                  ("isMR type ab1", 0x01070ab1), ("isMR qualite ab2", 0x01070ab2),
                  ("type aa9", 0x01070aa9), ("qualite aaa", 0x01070aaa)]

SAVE_DIR_DEFAULT = "sauvegardes-hx400v"

# Trace : vidages ulogio (voir docs/06). Commandes ulogio utilisees : `alog -p /tmp/...`
# et `lsnap 131 /tmp/...` UNIQUEMENT. JAMAIS : telnet up/down, crash, mb/mw/ml/mf/mu, uipc.
ULOGIO = "/usr/bin/ulogio.elf"
APP_SUBSYS = "131"            # 0x83 APPSYSTEM (appdbglv.sh)
TRACE_MARKERS = "STLREC|RAW|ARW|JPEG|imageType|[Ee]rr"


def _split_marker(m):
    """Coupe un marqueur par des guillemets vides : le shell l'affiche entier, mais la
    ligne tapee (et son echo, meme replie par le terminal) ne le contient jamais en clair."""
    return m[:3] + '""' + m[3:]


class Telnet:
    def __init__(self, host, port=23, timeout=8):
        try:
            self.s = socket.create_connection((host, port), timeout=timeout)
        except OSError as e:
            raise SystemExit(
                "Boitier injoignable sur %s:%d (%s).\n"
                "  -> reveille-le et relance sa fonction reseau (la session telnet tombe avec la\n"
                "     veille), verifie l'adresse (--host)." % (host, port, e))
        self.s.settimeout(timeout)
        self._n = 0
        self._read_until(b"# ", 6)

    def _read_until(self, marker, t):
        buf, end = b"", time.time() + t
        while time.time() < end:
            try:
                chunk = self.s.recv(65536)
            except socket.timeout:
                break
            if not chunk:
                break
            buf += chunk
            if marker in buf:
                break
        return buf

    def run(self, cmd, t=20):
        """Execute `cmd` et renvoie sa sortie, entre deux marqueurs imprimes par le shell.
        Robuste a l'echo de la ligne tapee, meme replie sur plusieurs lignes."""
        self._n += 1
        tag = "%d%03d" % (os.getpid() % 100000, self._n)
        start, end = "__S%s__" % tag, "__E%s__" % tag
        line = "echo %s; %s; echo %s\n" % (_split_marker(start), cmd, _split_marker(end))
        self.s.sendall(line.encode())
        buf = self._read_until(end.encode(), t)
        txt = buf.decode("latin-1", "replace").replace("\r", "")
        i = txt.find(start + "\n")
        j = txt.rfind(end)
        if i < 0 or j < 0 or j < i:
            return ""            # pas de reponse complete dans le delai
        return txt[i + len(start) + 1:j].rstrip("\n")

    def close(self):
        self.s.close()


def parse_maps(text, lib):
    """[(debut, fin, offset_fichier, permissions)] des mappings dont le fichier s'appelle
    EXACTEMENT `lib` (et pas seulement « se termine par »)."""
    out = []
    for l in text.splitlines():
        p = l.split()
        if len(p) < 6 or os.path.basename(p[5]) != lib:
            continue
        m = re.match(r"([0-9a-f]+)-([0-9a-f]+)$", p[0])
        if m and re.fullmatch(r"[0-9a-f]+", p[2]):
            out.append((int(m.group(1), 16), int(m.group(2), 16), int(p[2], 16), p[1]))
    return out


def lib_base(maps):
    """Adresse de chargement : debut du segment executable d'offset fichier 0. Les .so du
    HX400V ont leur premier segment a l'adresse virtuelle 0 : adresse = base + VA."""
    for s, e, o, perm in maps:
        if o == 0 and "x" in perm:
            return s
    return None


def live_addr(maps, file_off):
    """Adresse en memoire de l'offset fichier ; prefere le segment executable."""
    for want_x in (True, False):
        for s, e, o, perm in maps:
            if want_x and "x" not in perm:
                continue
            if o <= file_off < o + (e - s):
                return s + (file_off - o)
    return None


def find_process(t):
    out = t.run("grep -l %s /proc/[0-9]*/maps" % LIB)
    pids = re.findall(r"/proc/(\d+)/maps", out)
    if not pids:
        raise SystemExit(
            "%s n'est mappee dans aucun process.\n"
            "  -> ouvre une fois le menu de prise de vue sur le boitier, puis relance." % LIB)
    return pids[0]


# Conversion octets -> texte sur le boitier. Le HX400V (BusyBox 1.13.4) n'a ni od, ni hexdump, ni
# base64 ; il a « busybox cmp -l - /dev/zero », qui liste la position (1-based) et la valeur (octal)
# de chaque octet non nul : les octets absents valent 0. On choisit l'outil une fois par session.
_SONDE = "echo -ne '\\x01\\x00\\xff'"            # meme forme que write_bytes_live
_CONVERTISSEURS = (("od", "od -An -tx1 -v"),
                   ("hexdump", "hexdump -v -e '16/1 \"%02x \" \"\\n\"'"),
                   ("cmp", "busybox cmp -l - /dev/zero"))


def _decoder(nom, texte, n):
    """Texte produit par le convertisseur `nom` -> n octets, ou None si incomplet ou illisible."""
    if nom in ("od", "hexdump"):
        toks = texte.split()
        if len(toks) >= n and all(re.fullmatch(r"[0-9a-f]{2}", x) for x in toks[:n]):
            return bytes(int(x, 16) for x in toks[:n])
        return None
    data, fin = bytearray(n), False
    for ligne in texte.splitlines():
        p = ligne.split()
        if len(p) == 3 and p[0].isdigit() and re.fullmatch(r"[0-7]+", p[1]):
            off = int(p[0]) - 1
            if not 0 <= off < n:
                return None
            data[off] = int(p[1], 8)
        elif "EOF" in ligne:
            fin = True
    return bytes(data) if fin else None


def convertisseur(t):
    """(nom, commande) du premier convertisseur qui rend exactement 01 00 ff sur le boitier."""
    if getattr(t, "_conv", None):
        return t._conv
    for nom, cmd in _CONVERTISSEURS:
        if _decoder(nom, t.run("%s | %s 2>&1" % (_SONDE, cmd), 10), 3) == b"\x01\x00\xff":
            t._conv = (nom, cmd)
            return t._conv
    raise SystemExit("aucun outil pour lire de la memoire sur le boitier (od, hexdump, busybox cmp)")


def _lire_flux(t, dd, n, delai):
    """Lit n octets produits par la commande `dd` (envoyee dans un tube : aucun fichier ecrit).
    Avec cmp, le nombre d'octets est d'abord verifie par wc, pour ne pas confondre une lecture
    courte avec des zeros. Renvoie None si la lecture est incomplete."""
    nom, cmd = convertisseur(t)
    if nom == "cmp" and t.run("%s | busybox wc -c" % dd, delai).strip() != str(n):
        return None
    return _decoder(nom, t.run("%s | %s 2>&1" % (dd, cmd), delai), n)


def read_bytes_live(t, pid, addr, n=2):
    """Lit n octets de la memoire du process (lecture seule ; rien n'est ecrit sur le boitier).
    Renvoie b"" si la lecture est incomplete : la verification avant ecriture refuse alors."""
    data = _lire_flux(t, "dd if=/proc/%s/mem bs=1 skip=%d count=%d 2>/dev/null" % (pid, addr, n), n, 20)
    return data if data is not None else b""


def write_bytes_live(t, pid, addr, data):
    """Ecrit `data` a `addr`, octet par octet (bs=1) : forme qui a marche sur le HX400V le 6 dec.
    Son dd (BusyBox 1.13.4) ne connait pas conv=notrunc et affiche son aide a la place (essai du
    9 dec.) ; /proc/<pid>/mem ne se tronque pas. Pour le patch du menu, chaque mot ne change que
    d'un octet (liste ...a4 -> ...94, nombre 2 -> 4) : pas d'etat a moitie ecrit."""
    t.run("echo -ne '%s' > /tmp/_wb.bin" % "".join("\\x%02x" % b for b in data))
    out = t.run("dd if=/tmp/_wb.bin of=/proc/%s/mem bs=1 seek=%d count=%d 2>&1" % (pid, addr, len(data)))
    t.run("rm -f /tmp/_wb.bin")
    return out


def write_byte_live(t, pid, addr, value):
    return write_bytes_live(t, pid, addr, bytes([value]))


def _resolve_local():
    """LOCAL_LIB relatif au dossier courant ; sinon relatif au dossier du script (../..)."""
    if os.path.exists(LOCAL_LIB):
        return LOCAL_LIB
    here = os.path.dirname(os.path.abspath(__file__))
    cand = os.path.normpath(os.path.join(here, "..", "..", LOCAL_LIB))
    return cand if os.path.exists(cand) else LOCAL_LIB


def selftest(path=None):
    path = path or _resolve_local()
    if not os.path.exists(path):
        raise SystemExit("CautionConfig.so introuvable (%s) : extraire le firmware v2.10 "
                         "et passer --lib CHEMIN/CautionConfig.so" % path)
    d = open(path, "rb").read()
    got = d[FILE_OFF:FILE_OFF + 2]
    ctx = d[0x108cc4:0x108cc4 + 4]
    print("fichier : %s" % path)
    print("octets @ 0x%x : %s  (attendu 1e2b = cmp r3,#0x1e)" % (FILE_OFF, got.hex()))
    print("contexte @ 0x108cc4 : %s  (attendu 12f4702f = tst.w r2,#0xf0000)" % ctx.hex())
    if got != bytes([ORIG, OPCODE]) or ctx != bytes.fromhex("12f4702f"):
        raise SystemExit("le fichier ne correspond pas : arret (autre version de firmware ?)")
    print("OK — la cible du patch est bien celle analysee.")
    menu_selftest(d)


def _elf_dyn(d):
    """ELF32 little-endian : ({nom: (valeur, taille)} de .dynsym, {adresse: nom} des relocations
    REL de .rel.dyn). Lecture bornee ; leve ValueError si la structure est incoherente."""
    if d[:6] != b"\x7fELF\x01\x01":
        raise ValueError("pas un ELF32 little-endian")
    shoff, = struct.unpack_from("<I", d, 0x20)
    shentsize, shnum = struct.unpack_from("<HH", d, 0x2e)
    secs = [struct.unpack_from("<10I", d, shoff + i * shentsize) for i in range(shnum)]
    syms, names = {}, []
    for sh in secs:
        if sh[1] == 11:                                   # SHT_DYNSYM
            stroff = secs[sh[6]][4]
            for k in range(sh[5] // 16):
                st_name, st_value, st_size = struct.unpack_from("<III", d, sh[4] + 16 * k)
                end = d.index(b"\0", stroff + st_name)
                n = d[stroff + st_name:end].decode("latin-1")
                names.append(n)
                syms[n] = (st_value, st_size)
    rel = {}
    for sh in secs:
        if sh[1] == 9:                                    # SHT_REL
            for k in range(sh[5] // 8):
                r_off, r_info = struct.unpack_from("<II", d, sh[4] + 8 * k)
                if (r_info & 0xff) == 2 and (r_info >> 8) < len(names):   # R_ARM_ABS32
                    rel[r_off] = names[r_info >> 8]
    return syms, rel


def menu_selftest(d):
    """Verifie, dans le fichier, tout ce que menu-raw suppose (symboles, listes, nombres)."""
    try:
        syms, rel = _elf_dyn(d)
    except (struct.error, ValueError, IndexError) as ex:
        raise SystemExit("ELF illisible (%s) : arret" % ex)
    q = "cmnViewSettingNode%sStlImageQuality%s"
    want = {q % ("Root", ""): (VA_ROOT_QUALITY, 40),
            "_ZTV33CmnViewSettingNodeStlImageQuality": (VA_VTABLE_QUALITY, None),
            "cmnViewSettingNodesStlImageQualityType01": (VA_LIST_TYPE01, None),
            "cmnViewSettingNodesStlImageQualityType02": (VA_LIST_TYPE02, None),
            "cmnViewSettingNodesNumOfStlImageQualityType01": (VA_NUM_TYPE01, None),
            "cmnViewSettingNodesNumOfStlImageQualityType02": (VA_NUM_TYPE02, None)}
    order = ("RAW", "RAW_JPEG", "Fine", "Standard", "Fine", "Standard")
    problems = []
    for n, (va, size) in want.items():
        got = syms.get(n)
        if not got or got[0] != va or (size and got[1] != size):
            problems.append("%s : %s, attendu 0x%x" % (n, got, va))
    for i, (node, va) in enumerate(zip(order, VA_TYPE01_NODES + VA_TYPE02_NODES)):
        n = q % ("", node)
        if rel.get(VA_LIST_TYPE01 + 4 * i) != n or syms.get(n, (None,))[0] != va:
            problems.append("liste[%d] : %s, attendu %s @0x%x" % (i, rel.get(VA_LIST_TYPE01 + 4 * i), n, va))
    seg_delta = 0x181000 - 0x179000                       # 2e PT_LOAD : adresse - offset fichier
    nums = struct.unpack_from("<II", d, VA_NUM_TYPE01 - seg_delta)
    if nums != (4, 2):
        problems.append("nombres Type01/Type02 = %s, attendu (4, 2)" % (nums,))
    if problems:
        raise SystemExit("menu : le fichier ne correspond pas :\n  " + "\n  ".join(problems))
    print("OK — menu : noeud racine, listes Type01 (RAW, RAW+JPEG, Fine, Standard) / Type02 "
          "(Fine, Standard), nombres 4 / 2 : conformes.")


# --- Backup ------------------------------------------------------------------

def bk_hexid(bkid):
    return "%x" % bkid  # bk.elf veut l'id sans zeros de tete, ex 1070013


def bk_read(t, bkid):
    """(octets lus ou None, sortie brute). Sortie attendue : 'id:01070013 size:1 data: 00,'."""
    out = t.run("%s r %s" % (BK, bk_hexid(bkid)))
    flat = out.replace("\n", " ")
    m = re.search(r"id:\s*0*%x\b.*?data:\s*([0-9a-fA-F ,]*)" % bkid, flat)
    if not m:
        return None, flat.strip()
    toks = re.findall(r"[0-9a-fA-F]{2}", m.group(1))
    return (bytes(int(x, 16) for x in toks) if toks else None), flat.strip()


def budget_octets(data):
    """(entier petit-boutiste, taille en octets apres << 10) pour un budget de 4 octets.
    None si `data` n'a pas cette taille."""
    if not data or len(data) != 4:
        return None
    n = int.from_bytes(data, "little")
    return n, n << 10


def bk_show(t, items):
    for name, bkid in items:
        v, raw = bk_read(t, bkid)
        if v is None:
            shown = "ILLISIBLE -> " + raw
        else:
            shown = v.hex()
            if bkid in BUDGET_IDS:
                got = budget_octets(v)
                if got:
                    shown += "  (entier %d, %d octets apres decalage de 10 bits)" % got
        print("  %-17s (0x%08x) : %s" % (name, bkid, shown))


def cmd_status(t):
    bk_show(t, [("type de fichier", BK_FILETYPE), ("qualite", BK_QUALITY), ("selecteur", BK_SELECTOR)])
    print("ecritures d'essais anterieurs (necessite pour le RAW non isolee) :")
    bk_show(t, BK_EXTRA)
    print("copies ecrites par le menu Qualite quand on y choisit une entree :")
    bk_show(t, BK_MENU_COPIES)


def snapshot_menu(t, host, save_dir):
    """Note sur le PC (lecture seule) type, qualite et copies du menu, avant menu-raw : c'est la
    reference a retrouver apres un essai. Une valeur illisible est notee, pas bloquante (le patch
    du menu n'ecrit dans aucun reglage ; seul ton choix au menu le fera)."""
    vals = {}
    for name, bkid in [("type de fichier", BK_FILETYPE), ("qualite", BK_QUALITY)] + BK_MENU_COPIES:
        v, raw = bk_read(t, bkid)
        vals["0x%08x" % bkid] = v.hex() if v is not None else "ILLISIBLE"
    os.makedirs(save_dir, exist_ok=True)
    path = os.path.join(save_dir, "menu-%s.json" % time.strftime("%Y%m%d-%H%M%S"))
    with open(path, "w") as f:
        json.dump({"date": time.strftime("%Y-%m-%d %H:%M:%S"), "host": host,
                   "note": "releve avant menu-raw ; lecture seule, pas utilise par restore-saved",
                   "valeurs": vals}, f, indent=1)
    return path


def save_values(t, host, save_dir):
    """Relit et enregistre sur le PC les reglages que l'outil peut ecrire. None si echec."""
    vals = {}
    for bkid in sorted(WRITABLE):
        v, raw = bk_read(t, bkid)
        if v is None or len(v) != 1:
            print("lecture impossible de 0x%08x (%s)" % (bkid, raw))
            return None
        vals["0x%08x" % bkid] = v.hex()
    os.makedirs(save_dir, exist_ok=True)
    path = os.path.join(save_dir, "bk-%s.json" % time.strftime("%Y%m%d-%H%M%S"))
    with open(path, "w") as f:
        json.dump({"date": time.strftime("%Y-%m-%d %H:%M:%S"), "host": host, "valeurs": vals}, f, indent=1)
    return path


def latest_save(save_dir):
    if not os.path.isdir(save_dir):
        return None
    files = sorted(f for f in os.listdir(save_dir) if re.fullmatch(r"bk-\d{8}-\d{6}\.json", f))
    return os.path.join(save_dir, files[-1]) if files else None


def write_and_check(t, writes):
    """Ecrit, synchronise, relit. Renvoie True si toutes les valeurs relues sont bonnes."""
    for bkid, val in writes:
        if bkid not in WRITABLE:
            raise SystemExit("refus : 0x%08x n'est pas un reglage que cet outil ecrit" % bkid)
        cmd = "%s w %s %02x" % (BK, bk_hexid(bkid), val)
        print("%s -> %s" % (cmd, t.run(cmd).strip().replace("\n", " ")))
    print("%s s 0 -> %s" % (BK, t.run("%s s 0" % BK).strip()))
    ok = True
    for bkid, val in writes:
        v, raw = bk_read(t, bkid)
        good = v == bytes([val])
        ok &= good
        print("  relu 0x%08x : %s  %s" % (bkid, v.hex() if v is not None else raw,
                                          "OK" if good else "!! DIFFERENT de %02x" % val))
    return ok


def cmd_bk_set(t, writes, yes, host, save_dir):
    if not yes:
        raise SystemExit("ecriture PERSISTANTE : relancer avec --yes\n"
                         "  (sauvegarde le backup complet avant la premiere ecriture)")
    print("AVANT :")
    cmd_status(t)
    path = save_values(t, host, save_dir)
    if path is None:
        raise SystemExit("sauvegarde des valeurs actuelles impossible : RIEN n'a ete ecrit.")
    print("valeurs actuelles sauvegardees dans %s" % path)
    if write_and_check(t, writes):
        print("OK. Pour revenir en arriere : restore-saved --yes  (ou raw-off --yes)")
    else:
        raise SystemExit("ECHEC de verification : relance `restore-saved --yes --from %s`" % path)


def cmd_restore_saved(t, yes, save_dir, src):
    path = src or latest_save(save_dir)
    if not path or not os.path.exists(path):
        raise SystemExit("aucune sauvegarde trouvee (%s). Utilise raw-off --yes pour remettre le "
                         "JPEG seul." % (src or save_dir))
    data = json.load(open(path))
    writes = []
    for k, v in data.get("valeurs", {}).items():
        bkid = int(k, 16)
        if bkid in WRITABLE and v is not None and len(v) == 2:
            writes.append((bkid, int(v, 16)))
    if not writes:
        raise SystemExit("sauvegarde %s vide ou illisible" % path)
    print("sauvegarde utilisee : %s (%s)" % (path, data.get("date")))
    for bkid, val in writes:
        print("  0x%08x -> %02x" % (bkid, val))
    if not yes:
        raise SystemExit("ecriture PERSISTANTE : relancer avec --yes")
    if write_and_check(t, writes):
        print("OK, valeurs restaurees.")
    else:
        raise SystemExit("ECHEC de verification : refaire, ou remettre a la main avec bk.elf")


# --- Patch memoire (Voie 1, sans effet visible) ---------------------------------

def cmd_probe(t):
    pid = find_process(t)
    maps = parse_maps(t.run("cat /proc/%s/maps" % pid), LIB)
    addr = live_addr(maps, FILE_OFF)
    if addr is None:
        raise SystemExit("offset 0x%x hors des segments mappes de %s : %s" % (FILE_OFF, LIB, maps))
    print("process %s, %s mappee : %s" % (pid, LIB, [(hex(s), hex(e), hex(o), p) for s, e, o, p in maps]))
    cur = read_bytes_live(t, pid, addr, 2)
    etat = {bytes([ORIG, OPCODE]): "instruction d'origine (liste Type02)",
            bytes([PATCHED, OPCODE]): "instruction PATCHEE"}.get(cur, "INATTENDU")
    print("octet en memoire @ 0x%x (dec %d) : %s  -> %s" % (addr, addr, cur.hex(), etat))
    print("reglages :")
    cmd_status(t)


def cmd_patch(t, want):
    pid = find_process(t)
    maps = parse_maps(t.run("cat /proc/%s/maps" % pid), LIB)
    addr = live_addr(maps, FILE_OFF)
    if addr is None:
        raise SystemExit("offset 0x%x hors des segments mappes" % FILE_OFF)
    cur = read_bytes_live(t, pid, addr, 2)
    print("process %s ; octet en memoire @ 0x%x : %s" % (pid, addr, cur.hex()))
    expect_now = ORIG if want == PATCHED else PATCHED
    if cur != bytes([expect_now, OPCODE]):
        raise SystemExit("octet courant inattendu (%s, attendu %02x%02x) : arret SANS rien ecrire" % (
            cur.hex(), expect_now, OPCODE))
    out = write_byte_live(t, pid, addr, want)
    if out.strip():
        print("dd:", out.strip().replace("\n", " "))
    after = read_bytes_live(t, pid, addr, 2)
    print("apres ecriture @ 0x%x : %s" % (addr, after.hex()))
    if after != bytes([want, OPCODE]):
        raise SystemExit("ECHEC de verification — relancer `restore --yes` ou redemarrer l'appareil")
    if want == PATCHED:
        print("OK. Rappel : le 6 dec. 2026, ce patch n'a rien change au menu. Pour le RAW, "
              "utiliser raw-on. Un redemarrage efface le patch.")
    else:
        print("OK — instruction d'origine restauree.")


# --- RAW au menu : patch de DONNEES du noeud racine Qualite (en memoire) ----------
# Le noeud racine cmnViewSettingNodeRootStlImageQuality (CautionConfig.so, .bss 0x1c9f54) garde en
# [+4] le tableau de ses entrees et en [+8] leur nombre. Ils sont choisis UNE fois, par son
# constructeur (_getSubNode, au demarrage), d'apres le selecteur 0x01070316. Les vues du menu
# re-initialisent l'arbre (initSettingNode -> init) a partir de ces deux champs. Remplacer la liste
# Type02 (Fine, Standard) par la liste Type01 (RAW, RAW+JPEG, Fine, Standard), celle des modeles
# avec RAW et sans Extra fine, doit faire apparaitre RAW et RAW+JPEG a la prochaine initialisation
# de la vue. Chaque noeud porte sa propre valeur (PropertyList, proprietes 0xf/0x10 : RAW 0,
# RAW+JPEG 1, Extra fine 2, Fine 3, Standard 4) : la position dans la liste n'y change rien.
# Voir docs/13.
VA_ROOT_QUALITY = 0x1c9f54
VA_VTABLE_QUALITY = 0x18fa50       # _ZTV33CmnViewSettingNodeStlImageQuality ; vptr = vtable + 8
VA_LIST_TYPE01, VA_LIST_TYPE02 = 0x1a3f94, 0x1a3fa4     # cmnViewSettingNodesStlImageQualityType01/02
VA_NUM_TYPE01, VA_NUM_TYPE02 = 0x1a0c74, 0x1a0c78       # cmnViewSettingNodesNumOfStlImageQualityType01/02
VA_TYPE01_NODES = (0x1b088c, 0x1a9f04, 0x1bab7c, 0x1b6ea4)   # RAW, RAW+JPEG, Fine, Standard
VA_TYPE02_NODES = (0x1bab7c, 0x1b6ea4)                       # Fine, Standard


def menu_state(t):
    """Lit et verifie tout ce que le patch suppose. Renvoie (pid, base, etat) avec etat
    'origine' ou 'patche' ; s'arrete (SystemExit) au moindre ecart, sans rien ecrire."""
    pid = find_process(t)
    maps = parse_maps(t.run("cat /proc/%s/maps" % pid), LIB)
    base = lib_base(maps)
    if base is None:
        raise SystemExit("segment executable de %s introuvable : %s" % (LIB, maps))
    root = read_bytes_live(t, pid, base + VA_ROOT_QUALITY, 12)
    lst = read_bytes_live(t, pid, base + VA_LIST_TYPE01, 24)       # Type01 (4) puis Type02 (2)
    num = read_bytes_live(t, pid, base + VA_NUM_TYPE01, 8)         # nombres Type01, Type02
    if len(root) != 12 or len(lst) != 24 or len(num) != 8:
        raise SystemExit("lecture memoire incomplete (od / hexdump absents ?) : rien n'est ecrit")
    vptr, lp, cnt = struct.unpack("<III", root)
    print("process %s, %s chargee a 0x%x ; noeud racine Qualite @0x%x" % (pid, LIB, base, base + VA_ROOT_QUALITY))
    print("  vptr 0x%x  liste 0x%x  nombre %d" % (vptr, lp, cnt))
    problems = []
    if vptr != base + VA_VTABLE_QUALITY + 8:
        problems.append("vptr 0x%x, attendu 0x%x" % (vptr, base + VA_VTABLE_QUALITY + 8))
    if list(struct.unpack("<6I", lst)) != [base + v for v in VA_TYPE01_NODES + VA_TYPE02_NODES]:
        problems.append("listes Type01/Type02 inattendues : %s" % [hex(x) for x in struct.unpack("<6I", lst)])
    if struct.unpack("<II", num) != (4, 2):
        problems.append("nombres Type01/Type02 = %s, attendu (4, 2)" % (struct.unpack("<II", num),))
    if (lp, cnt) == (base + VA_LIST_TYPE02, 2):
        state = "origine"
    elif (lp, cnt) == (base + VA_LIST_TYPE01, 4):
        state = "patche"
    else:
        state = None
        problems.append("liste courante inattendue (0x%x, %d)" % (lp, cnt))
    if problems:
        raise SystemExit("verification echouee, RIEN n'est ecrit :\n  " + "\n  ".join(problems))
    print("  -> etat : %s (%s)" % (state, "Fine, Standard" if state == "origine"
                                     else "RAW, RAW+JPEG, Fine, Standard"))
    return pid, base, state


def cmd_menu(t, action, yes, host=None, save_dir=None):
    pid, base, state = menu_state(t)
    if action == "probe":
        return
    want = "patche" if action == "raw" else "origine"
    if state == want:
        print("deja dans cet etat : rien a faire.")
        return
    if not yes:
        raise SystemExit("ecriture en memoire : relancer avec --yes (effacee au redemarrage).\n"
                         "Avant : reste sur l'ecran de prise de vue, AUCUN menu ouvert.")
    if action == "raw" and save_dir:
        print("releve des reglages avant essai :", snapshot_menu(t, host, save_dir))
    target = (base + VA_LIST_TYPE01, 4) if action == "raw" else (base + VA_LIST_TYPE02, 2)
    a_list, a_num = base + VA_ROOT_QUALITY + 4, base + VA_ROOT_QUALITY + 8
    # Deux mots, dans l'ordre qui ne laisse jamais « liste a 2 entrees + nombre 4 » :
    #   raw     : liste Type01 d'abord (etat intermediaire Type01/2 : lit 2 entrees sur 4)
    #   restore : nombre 2 d'abord     (etat intermediaire Type01/2, idem)
    if action == "raw":
        steps = [(a_list, target[0]), (a_num, target[1])]
    else:
        steps = [(a_num, target[1]), (a_list, target[0])]
    for addr, val in steps:
        out = write_bytes_live(t, pid, addr, struct.pack("<I", val))
        if out.strip():
            print("dd:", out.strip().replace("\n", " "))
    after = read_bytes_live(t, pid, a_list, 8)
    if len(after) != 8 or struct.unpack("<II", after) != target:
        raise SystemExit("ECHEC de verification — relancer `menu-restore --yes` ou redemarrer le boitier")
    if action == "raw":
        print("OK. Sur le boitier : ouvre MENU > Qualite d'image.\n"
              "Si RAW n'apparait pas, change de mode (molette) et rouvre.\n"
              "Pour revenir : choisis d'abord Fine dans ce menu (il reecrit ses copies), ferme les\n"
              "menus, menu-restore --yes (ou redemarre), puis status (sinon raw-off). Voir docs/13.")
    else:
        print("OK, liste d'origine (Fine, Standard) remise.")


# --- Lecture de tous les menus (lecture seule) -------------------------------------
# Chaque noeud de menu garde en [+4] la liste d'entrees choisie pour ce modele et en [+8] son
# nombre (comme le menu Qualite). On lit d'un coup la zone .bss de CautionConfig.so et on y
# repere les noeuds dont [+4] pointe sur une liste connue (tools/data/menus-hx400v-v210.json,
# produit par map_menus.py), avec vptr dans .data.rel.ro et nombre egal a celui de la liste.
MENUS_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "menus-hx400v-v210.json")


def load_menus(path=MENUS_JSON):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as ex:
        raise SystemExit("carte des menus illisible (%s) : %s\n"
                         "  -> la regenerer : map_menus.py CautionConfig.so %s" % (path, ex, path))


def read_region_live(t, pid, addr, n):
    """Lit n octets (adresse et taille multiples de 4) de la memoire du process. Lecture seule ;
    rien n'est ecrit sur le boitier."""
    if addr % 4 or n % 4:
        raise SystemExit("lecture de zone non alignee : arret")
    data = _lire_flux(t, "dd if=/proc/%s/mem bs=4 skip=%d count=%d 2>/dev/null" % (pid, addr // 4, n // 4),
                      n, 600)
    if data is None:
        raise SystemExit("lecture de la zone memoire incomplete")
    return data


def scan_menus(t, menus=None):
    """Renvoie (pid, base, {famille: {"utilisees": {variante: nb_noeuds}, "cachees": [...],
    "variantes": [...]}}). Lecture seule : rien n'est ecrit."""
    menus = menus or load_menus()
    pid = find_process(t)
    base = lib_base(parse_maps(t.run("cat /proc/%s/maps" % pid), LIB))
    if base is None:
        raise SystemExit("segment executable de %s introuvable" % LIB)
    sec = menus["sections"]
    bss, bss_n = int(sec[".bss"]["adresse"], 16), int(sec[".bss"]["taille"], 16)
    ro, ro_n = int(sec[".data.rel.ro"]["adresse"], 16), int(sec[".data.rel.ro"]["taille"], 16)
    lists = {}
    for fam, f in menus["familles"].items():
        for var, v in f["variantes"].items():
            lists[int(v["adresse"], 16)] = (fam, var, v["nombre"])
    data = read_region_live(t, pid, base + bss, bss_n)
    found = {}
    for o in range(0, len(data) - 12 + 1, 4):
        vptr, lp, cnt = struct.unpack_from("<IIi", data, o)
        hit = lists.get(lp - base)
        if not hit or cnt != hit[2] or not (ro <= vptr - base < ro + ro_n):
            continue
        fam, var, _ = hit
        found.setdefault(fam, {}).setdefault(var, []).append(bss + o)
    res = {}
    for fam, f in menus["familles"].items():
        used = found.get(fam, {})
        if len(f["variantes"]) < 2 and not used:
            continue
        shown = set()
        for var in used:
            shown |= {e["nom"] for e in f["variantes"][var]["entrees"]}
        allnames = []
        for v in f["variantes"].values():
            for e in v["entrees"]:
                if e["nom"] not in allnames:
                    allnames.append(e["nom"])
        res[fam] = {"utilisees": {var: len(addrs) for var, addrs in used.items()},
                    "noeuds": {var: ["0x%x" % a for a in addrs] for var, addrs in used.items()},
                    "variantes": sorted(f["variantes"]),
                    "cachees": [n for n in allnames if n not in shown] if used else None}
    return pid, base, res


def cmd_menu_scan(t, out_path=None):
    pid, base, res = scan_menus(t)
    print("process %s, %s chargee a 0x%x" % (pid, LIB, base))
    seen = [f for f, r in res.items() if r["utilisees"]]
    print("%d familles a plusieurs listes ; %d familles trouvees en memoire\n" % (
        sum(1 for r in res.values() if len(r["variantes"]) > 1), len(seen)))
    for fam in sorted(res):
        r = res[fam]
        if not r["utilisees"]:
            print("%-28s non trouve dans .bss : inconnu (pas « rien de cache »)" % fam)
            continue
        used = ", ".join("%s%s" % (v, " x%d" % n if n > 1 else "") for v, n in sorted(r["utilisees"].items()))
        hidden = ", ".join(r["cachees"]) if r["cachees"] else "-"
        print("%-28s liste %-14s cachees : %s" % (fam, used, hidden))
    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump({"date": time.strftime("%Y-%m-%d %H:%M:%S"), "pid": pid, "base": "0x%x" % base,
                       "menus": res}, f, indent=1, ensure_ascii=False)
        print("\nresultat enregistre : %s" % out_path)


# --- Trace ulogio -----------------------------------------------------------------

def cmd_trace(t, tag):
    """Vide les logs ulogio dans /tmp/ulog_<tag> et compare `apres` a `avant` sur le PC."""
    if t.run("ls %s 2>/dev/null" % ULOGIO).strip() != ULOGIO:
        raise SystemExit("%s introuvable sur le boitier." % ULOGIO)
    d = "/tmp/ulog_%s" % tag
    t.run("rm -rf %s %s.txt; mkdir -p %s" % (d, d, d))
    for label, cmd, tmo in (("alog", "%s alog -p %s 2>&1" % (ULOGIO, d), 60),
                            ("lsnap", "%s lsnap %s %s/app131.bin 2>&1" % (ULOGIO, APP_SUBSYS, d), 30)):
        lines = t.run(cmd, tmo).splitlines()
        print("[%s] %s : %s" % (tag, label, " | ".join(lines[-3:]) or "(rien)"))
    print(t.run("ls -l %s" % d).strip())
    if t.run("strings /dev/null >/dev/null 2>&1 && echo OUI").strip() == "OUI":
        t.run('for f in %s/*; do strings -n 6 "$f"; done > %s.txt 2>/dev/null' % (d, d), 60)
    else:
        print("`strings` absent : seuls les fichiers texte du vidage sont lus.")
        t.run("cat %s/*.txt > %s.txt 2>/dev/null" % (d, d), 60)
    hits = [l for l in t.run("grep -E '%s' %s.txt 2>/dev/null" % (TRACE_MARKERS, d), 60).splitlines() if l.strip()]
    if tag == "apres":
        ref_out = t.run("grep -E '%s' /tmp/ulog_avant.txt 2>/dev/null" % TRACE_MARKERS, 60)
        if not ref_out.strip() and t.run("ls /tmp/ulog_avant.txt 2>/dev/null").strip() == "":
            print("pas de vidage `avant` sur le boitier : lancer d'abord trace --tag avant")
        ref = set(ref_out.splitlines())
        new = [l for l in hits if l not in ref]
        print("\n--- lignes NOUVELLES depuis `avant` (%d) ---" % len(new))
        print("\n".join(new[-60:]) or "(aucune)")
    else:
        print("\n--- dernieres lignes correspondantes (%d au total) ---" % len(hits))
        print("\n".join(hits[-30:]) or "(aucune)")
        print("\nReference enregistree. Prends la photo, puis : trace --tag apres")
    print("\nFichiers gardes sur le boitier dans %s. Pour les effacer : rm -rf /tmp/ulog_*" % d)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["status", "raw-on", "raw-off", "restore-saved", "selftest", "probe",
                                    "patch", "restore", "set-raw", "set-exfine", "bk-restore", "trace",
                                    "menu-probe", "menu-raw", "menu-restore", "menu-scan"])
    ap.add_argument("--host", default=HOST_DEFAULT)
    ap.add_argument("--yes", action="store_true", help="autorise les ecritures")
    ap.add_argument("--lib", help="selftest : chemin de CautionConfig.so (firmware v2.10 extrait)")
    ap.add_argument("--tag", choices=["avant", "apres"], default="apres",
                    help="trace : vidage de reference (avant) ou de comparaison (apres)")
    ap.add_argument("--save-dir", default=SAVE_DIR_DEFAULT,
                    help="dossier des sauvegardes de valeurs sur le PC (defaut: %(default)s)")
    ap.add_argument("--from", dest="src", help="restore-saved : fichier de sauvegarde precis")
    ap.add_argument("--out", help="menu-scan : enregistre le resultat (JSON) dans ce fichier")
    a = ap.parse_args()

    if a.cmd == "selftest":
        return selftest(a.lib)

    t = Telnet(a.host)
    try:
        if a.cmd == "status":
            return cmd_status(t)
        if a.cmd in ("raw-on", "set-raw"):
            return cmd_bk_set(t, [(BK_FILETYPE, FILETYPE_RAW)], a.yes, a.host, a.save_dir)
        if a.cmd == "raw-off":
            return cmd_bk_set(t, [(BK_FILETYPE, FILETYPE_JPEG)], a.yes, a.host, a.save_dir)
        if a.cmd == "restore-saved":
            return cmd_restore_saved(t, a.yes, a.save_dir, a.src)
        if a.cmd == "set-exfine":
            return cmd_bk_set(t, [(BK_QUALITY, QUALITY_EXFINE)], a.yes, a.host, a.save_dir)
        if a.cmd == "bk-restore":
            if a.src or latest_save(a.save_dir):
                return cmd_restore_saved(t, a.yes, a.save_dir, a.src)
            print("aucune sauvegarde : remise a type 00 et qualite 01 (Fine). Si ta qualite "
                  "d'origine n'etait pas Fine, corrige-la ensuite au menu.")
            return cmd_bk_set(t, [(BK_FILETYPE, FILETYPE_JPEG), (BK_QUALITY, QUALITY_FINE)],
                              a.yes, a.host, a.save_dir)
        if a.cmd == "menu-scan":
            return cmd_menu_scan(t, a.out)
        if a.cmd in ("menu-probe", "menu-raw", "menu-restore"):
            return cmd_menu(t, {"menu-probe": "probe", "menu-raw": "raw", "menu-restore": "restore"}[a.cmd],
                            a.yes, a.host, a.save_dir)
        if a.cmd == "probe":
            return cmd_probe(t)
        if a.cmd == "trace":
            return cmd_trace(t, a.tag)
        if a.cmd in ("patch", "restore"):
            if not a.yes:
                raise SystemExit("ecriture en memoire : relancer avec --yes (effacee au redemarrage)")
            return cmd_patch(t, PATCHED if a.cmd == "patch" else ORIG)
    finally:
        t.close()


if __name__ == "__main__":
    main()
