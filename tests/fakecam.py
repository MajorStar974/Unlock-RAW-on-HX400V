"""Faux boitier HX400V pour tester les outils hors appareil (aucune camera necessaire).

Importe par tests/test_fakecam.py. Lancement seul, pour essayer le panneau a la main :
    python3 -I tests/fakecam.py [--port 2323]
puis :
    python3 -I tools/hx400v_panneau.py --host 127.0.0.1 --telnet-port 2323

Ce qu'il imite (et seulement ca) :
  * un shell telnet : invite "/ # ", ECHO de la ligne tapee REPLIE tous les 40 caracteres (comme
    le terminal etroit du vrai boitier), commandes executees par bash sur le PC ; il accepte
    plusieurs connexions successives ;
  * bk.elf : reglages du backup gardes dans un JSON (format de sortie releve sur le vrai) ;
  * /proc/144/maps (avec une bibliotheque leurre dont le nom finit aussi par CautionConfig.so)
    et /proc/144/mem : fichier creux ou seuls quelques mots sont remplis, aux adresses tirees du
    firmware (noeud racine Qualite, listes Type01/Type02, nombres ; noeuds ISO et Drive mode,
    et un noeud leurre au mauvais nombre, pour menu-scan) ;
  * /tmp.
Il n'execute AUCUN code du firmware : il ne simule pas le menu ni la reaction du boitier.
"""
import json, os, re, shutil, socket, struct, subprocess, sys, tempfile, threading

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
sys.path.insert(0, TOOLS)
import raw_exfine_live as R  # noqa: E402

HERE = tempfile.mkdtemp(prefix="fakecam-")          # tout est cree ici ; cleanup() l'efface
STATE = os.path.join(HERE, "state.json")
BIN = os.path.join(HERE, "bin")
os.makedirs(BIN, exist_ok=True)
with open(os.path.join(BIN, "bk.elf"), "w") as f:
    f.write("""#!/usr/bin/env python3
import json, sys
st = json.load(open(%r))
c = sys.argv[1]
if c == "r":
    k = "%%08x" %% int(sys.argv[2], 16); v = st.get(k)
    print("id:%%s size:%%d data:" %% (k, len(v)//2 if v else 0)); print((" ".join(v[i:i+2] for i in range(0, len(v), 2)) if v else "") + ",")
elif c == "w":
    k = "%%08x" %% int(sys.argv[2], 16); st[k] = sys.argv[3].lower(); json.dump(st, open(%r, "w"))
    print("id:%%s size:1 data:%%s," %% (k, st[k]))
elif c == "s":
    print("done")
""" % (STATE, STATE))
os.chmod(os.path.join(BIN, "bk.elf"), 0o755)

# Comme le vrai HX400V (BusyBox 1.13.4) : pas d'od ni d'hexdump par defaut ; « busybox X » lance X.
SANS_OD = os.path.join(HERE, "sans-od")
for outil in ("od", "hexdump"):
    with open(os.path.join(BIN, outil), "w") as f:
        f.write('#!/bin/sh\nif [ -e %r ]; then echo "sh: %s: not found" >&2; exit 127; fi\n'
                'PATH=$(echo "$PATH" | sed "s|^%s:||"); exec %s "$@"\n' % (SANS_OD, outil, BIN, outil))
    os.chmod(os.path.join(BIN, outil), 0o755)
# dd de BusyBox 1.13.4 (vrai boitier) : pas de conv=, il affiche son aide et echoue. Le vrai
# /proc/<pid>/mem ne se tronque pas ; le faux est un fichier ordinaire : on ajoute conv=notrunc
# nous-memes pour imiter ce comportement.
with open(os.path.join(BIN, "dd"), "w") as f:
    f.write('#!/bin/sh\nfor a in "$@"; do case "$a" in conv=*) echo "BusyBox v1.13.4 multi-call binary  '
            'Usage: dd [if=FILE] [of=FILE] [bs=N] [count=N] [skip=N] [seek=N]" >&2; exit 1;; esac; done\n'
            'PATH=$(echo "$PATH" | sed "s|^%s:||"); exec dd "$@" conv=notrunc\n' % BIN)
os.chmod(os.path.join(BIN, "dd"), 0o755)
with open(os.path.join(BIN, "busybox"), "w") as f:
    f.write('#!/bin/sh\nexec "$@"\n')
os.chmod(os.path.join(BIN, "busybox"), 0o755)


def outils_complets(oui):
    """False (defaut) : comme le vrai boitier, sans od ni hexdump. True : avec."""
    if oui:
        if os.path.exists(SANS_OD):
            os.remove(SANS_OD)
    else:
        open(SANS_OD, "w").close()


outils_complets(False)

FAKE = os.path.join(HERE, "racine")                  # /proc et /tmp du faux boitier
BASE = 0x077fe000                                    # adresse de chargement (inventee)
MEM = os.path.join(FAKE, "proc", "144", "mem")
os.makedirs(os.path.dirname(MEM), exist_ok=True)
os.makedirs(os.path.join(FAKE, "tmp"), exist_ok=True)
with open(os.path.join(FAKE, "proc", "144", "maps"), "w") as f:
    f.write("0a88f000-0a891000 r-xp 00000000 1f:05 99 /usr/lib/libLeurreCautionConfig.so\n"
            "077fe000-07977000 r-xp 00000000 1f:05 1234 /usr/lib/CautionConfig.so\n"
            "07977000-0797f000 r--p 00179000 1f:05 1234 /usr/lib/CautionConfig.so\n"
            "0797f000-079a7000 rw-p 00181000 1f:05 1234 /usr/lib/CautionConfig.so\n")

MENUS = R.load_menus()
BSS = int(MENUS["sections"][".bss"]["adresse"], 16)
# Autres menus places dans le .bss du faux : (decalage, famille, variante, nombre force ou None)
AUTRES = [(0x100, "ISOSensitivity", "Type11", None),
          (0x140, "DriveMode", "Type08", None),
          (0x180, "ISOSensitivity", "Default", 3)]       # leurre : nombre faux -> ignore
VPTR_AUTRE = 0x182000 + 8                                # dans .data.rel.ro


def reset(**over):
    st = {"01070013": "00", "01070014": "01", "01070316": "11",
          "00050088": "c6990000", "000501bc": "c6990000", "003c03b4": "01"}
    st.update(over)
    json.dump(st, open(STATE, "w"))


def state():
    return json.load(open(STATE))


def mem_reset(vptr_ok=True, autres=True):
    with open(MEM, "wb") as f:
        f.truncate(BASE + 0x1d0000)                      # fichier creux
    with open(MEM, "r+b") as f:
        f.seek(BASE + R.VA_ROOT_QUALITY)
        f.write(struct.pack("<III", BASE + R.VA_VTABLE_QUALITY + 8 + (0 if vptr_ok else 4),
                            BASE + R.VA_LIST_TYPE02, 2))
        f.seek(BASE + R.VA_LIST_TYPE01)
        f.write(struct.pack("<6I", *[BASE + v for v in R.VA_TYPE01_NODES + R.VA_TYPE02_NODES]))
        f.seek(BASE + R.VA_NUM_TYPE01)
        f.write(struct.pack("<II", 4, 2))
        if autres:
            for off, fam, var, forced in AUTRES:
                v = MENUS["familles"][fam]["variantes"][var]
                f.seek(BASE + BSS + off)
                f.write(struct.pack("<IIi", BASE + VPTR_AUTRE, BASE + int(v["adresse"], 16),
                                    forced if forced is not None else v["nombre"]))


def mem_root():
    with open(MEM, "rb") as f:
        f.seek(BASE + R.VA_ROOT_QUALITY)
        return struct.unpack("<III", f.read(12))


def _handle(conn, env):
    conn.sendall(b"BusyBox\r\n/ # ")
    buf = b""
    while True:
        data = conn.recv(4096)
        if not data:
            break
        buf += data
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            s = line.decode()
            echo = "\r\n".join(s[i:i + 40] for i in range(0, len(s), 40))   # echo replie
            conn.sendall(echo.encode() + b"\r\n")
            s = re.sub(r"(?<![\w.-])/(proc|tmp)/", FAKE.replace("\\", "\\\\") + r"/\1/", s)   # une seule passe
            out = subprocess.run(["bash", "-c", s], capture_output=True, text=True, env=env).stdout
            conn.sendall(out.replace("\n", "\r\n").encode() + b"/ # ")
    conn.close()


def _serve(sock):
    env = dict(os.environ, PATH=BIN + ":" + os.environ["PATH"])
    while True:
        try:
            conn, _ = sock.accept()
        except OSError:
            return
        try:
            _handle(conn, env)
        except OSError:
            pass


def start(port=0):
    srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", port)); srv.listen(4)
    threading.Thread(target=_serve, args=(srv,), daemon=True).start()
    return srv.getsockname()[1]


def cleanup():
    shutil.rmtree(HERE, ignore_errors=True)


reset()
mem_reset()

if __name__ == "__main__":
    import argparse, signal, time
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))      # arret propre : dossier efface
    ap = argparse.ArgumentParser(description="faux boitier HX400V (telnet local)")
    ap.add_argument("--port", type=int, default=2323)
    a = ap.parse_args()
    p = start(a.port)
    print("faux boitier sur 127.0.0.1:%d (dossier %s) ; Ctrl+C pour arreter" % (p, HERE))
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
    finally:
        cleanup()
