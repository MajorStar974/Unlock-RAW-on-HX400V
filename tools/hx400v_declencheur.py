#!/usr/bin/env python3
"""Declencheur a distance du HX400V par son propre Wi-Fi (« Commande via smartphone »), sans telnet
ni box : marche n'importe ou.

Sur le boitier : MENU -> « Commande via smartphone ». Il cree son reseau Wi-Fi (nom et mot de passe
affiches a l'ecran). Connecte le PC (ou le telephone, avec Termux) a ce reseau, puis :

  python3 -I tools/hx400v_declencheur.py                  page locale : declencheur, zoom, visee
  python3 -I tools/hx400v_declencheur.py info             ce que le boitier accepte
  python3 -I tools/hx400v_declencheur.py diagnostic       chaque etape de la recherche (lecture seule)
  python3 -I tools/hx400v_declencheur.py photo [--nombre N] [--intervalle S] [--delai S]
                                                [--telecharger DOSSIER]

Options : --camera URL   adresse de l'interface (ex. http://192.168.122.1:8080/sony/camera) ;
                         sans elle, le boitier est trouve automatiquement (SSDP).
          --port P       port local de la page (defaut 8766).

Ce qui est utilise (verifie dans le firmware v2.10) : la decouverte SSDP
« urn:schemas-sony-com:service:ScalarWebAPI:1 » (libNetCommon.so) et la description
/DmsRmtDesc.xml ; les commandes de orb-server (startRecMode, actTakePicture, awaitTakePicture,
actZoom, startLiveview, stopLiveview, getEvent, setShootMode...). L'outil n'envoie QUE des
commandes d'une liste fermee : jamais actFormatStorage, actShutdown ni aucun reglage.

La photo est enregistree sur la carte par le boitier, avec ses reglages ; l'outil ne recoit
qu'une copie reduite (« postview »). Bibliotheque standard uniquement. Les reponses du boitier sont
des donnees non fiables : tailles bornees, adresses verifiees.
"""
import argparse, ipaddress, json, os, re, secrets, select, socket, struct, sys, threading, time, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SSDP_ST = "urn:schemas-sony-com:service:ScalarWebAPI:1"
SSDP_ADDR = ("239.255.255.250", 1900)
# Port de l'interface : 10000, d'apres /usr/bin/WebApiLauncher.sh du firmware v2.10
# (« orb-server -f /usr/share/network/remotecontrol -p 10000 »). L'adresse IP du boitier sur son
# propre Wi-Fi n'est PAS verifiee : 192.168.122.1 est celle d'autres modeles Sony.
DEFAUT = "http://192.168.122.1:10000/sony/camera"
# Si la recherche ne repond pas : hotes a essayer, port de description habituel chez Sony (non
# verifie pour le HX400V), puis l'interface sur 10000 (firmware) et 8080 (autres modeles Sony).
HOTES_HABITUELS = ("192.168.122.1", "10.0.0.1")
PORTS_DESC = (64321,)
PORTS_API = (10000, 8080)
# HTTP sans proxy : le boitier est sur le reseau local ; un http_proxy du systeme (que urllib suit
# par defaut) empecherait de l'atteindre.
_HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
METHODES = {"getAvailableApiList", "getApplicationInfo", "getVersions", "getMethodTypes",
            "startRecMode", "stopRecMode", "actTakePicture", "awaitTakePicture", "actZoom",
            "startLiveview", "stopLiveview", "getEvent", "getShootMode", "setShootMode",
            "getAvailableShootMode"}
MAX_REPONSE = 1 << 20
MAX_IMAGE = 4 << 20


class CameraErreur(Exception):
    def __init__(self, msg, code=None):
        super().__init__(msg)
        self.code = code


def _lire_borne(rep, limite):
    data = rep.read(limite + 1)
    if len(data) > limite:
        raise CameraErreur("reponse trop grande (> %d octets)" % limite)
    return data


def _hote_prive(url):
    """True si l'URL est en http vers une adresse IPv4 privee ou locale."""
    p = urllib.parse.urlsplit(url)
    if p.scheme != "http" or not p.hostname:
        return False
    try:
        ip = ipaddress.ip_address(p.hostname)
    except ValueError:
        return False
    return ip.version == 4 and (ip.is_private or ip.is_loopback)


def meme_hote(a, b):
    pa, pb = urllib.parse.urlsplit(a), urllib.parse.urlsplit(b)
    return pa.scheme == pb.scheme == "http" and pa.hostname == pb.hostname


# --- Decouverte -------------------------------------------------------------------

def lire_ssdp(texte):
    """Adresse LOCATION d'une reponse SSDP qui annonce l'interface Sony, sinon None."""
    entetes = {}
    for ligne in texte.split("\r\n")[1:]:
        if ":" in ligne:
            k, v = ligne.split(":", 1)
            entetes[k.strip().lower()] = v.strip()
    if entetes.get("st") != SSDP_ST:
        return None
    return entetes.get("location")


def lire_description(xml, location):
    """Adresse de l'interface « camera » dans la description du boitier. Lecture par expressions
    regulieres (pas d'analyseur XML) ; l'adresse doit etre sur la meme machine que la description."""
    for bloc in re.findall(r"<av:X_ScalarWebAPI_Service>(.*?)</av:X_ScalarWebAPI_Service>", xml, re.S):
        typ = re.search(r"<av:X_ScalarWebAPI_ServiceType>\s*([^<\s]+)\s*<", bloc)
        url = re.search(r"<av:X_ScalarWebAPI_ActionList_URL>\s*([^<\s]+)\s*<", bloc)
        if typ and url and typ.group(1) == "camera":
            ep = url.group(1).rstrip("/") + "/camera"
            if _hote_prive(ep) and meme_hote(ep, location):
                return ep
    return None


def adresses_locales():
    """[(interface, adresse IPv4)] de cette machine, hors 127.x."""
    vues = []
    try:
        import fcntl                                    # Linux, Android (Termux)
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            for _, nom in socket.if_nameindex():
                try:
                    r = fcntl.ioctl(s.fileno(), 0x8915, struct.pack("256s", nom[:15].encode()))  # SIOCGIFADDR
                except OSError:
                    continue
                ip = socket.inet_ntoa(r[20:24])
                if not ip.startswith("127.") and (nom, ip) not in vues:
                    vues.append((nom, ip))
        finally:
            s.close()
    except (ImportError, OSError, AttributeError):
        pass
    if not vues:                                        # repli : adresse source vers quelques cibles
        for cible in HOTES_HABITUELS + (SSDP_ADDR[0],):
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.connect((cible, 9))
                ip = s.getsockname()[0]
                if not ip.startswith("127.") and all(ip != v[1] for v in vues):
                    vues.append(("?", ip))
            except OSError:
                pass
            finally:
                s.close()
    return vues


def passerelles():
    """Passerelles par defaut lues dans /proc/net/route (Linux) ; liste vide ailleurs."""
    out = []
    try:
        with open("/proc/net/route") as f:
            for ligne in f.read().splitlines()[1:]:
                c = ligne.split()
                if len(c) > 2 and c[1] == "00000000" and c[2] != "00000000":
                    ip = socket.inet_ntoa(struct.pack("<I", int(c[2], 16)))
                    if ip not in out:
                        out.append(ip)
    except (OSError, ValueError):
        pass
    return out


def candidats():
    """Hotes a essayer si la recherche ne repond pas : passerelle, adresse .1 du reseau de chaque
    interface privee, puis les adresses habituelles de Sony. Sans les adresses de cette machine."""
    locales = [ip for _, ip in adresses_locales()]
    out = list(passerelles())
    for ip in locales:
        if ipaddress.ip_address(ip).is_private:
            out.append(".".join(ip.split(".")[:3] + ["1"]))
    out += list(HOTES_HABITUELS)
    vus = []
    for h in out:
        if h not in vus and h not in locales:
            vus.append(h)
    return vus


def _lire_description_url(loc, log, delai=4):
    try:
        with _HTTP.open(loc, timeout=delai) as r:
            ep = lire_description(_lire_borne(r, 65536).decode("utf-8", "replace"), loc)
    except (OSError, CameraErreur) as ex:
        log("%s : %s" % (loc, ex))
        return None
    if not ep:
        log("%s : pas de service « camera » valable dans la description" % loc)
    return ep


def decouvrir(delai=3.0, journal=None):
    """Recherche SSDP, envoyee depuis CHAQUE interface IPv4. `journal` (liste) recoit le detail ;
    aucune erreur n'est passee sous silence."""
    log = journal.append if journal is not None else (lambda m: None)
    msg = ("M-SEARCH * HTTP/1.1\r\nHOST: %s:%d\r\nMAN: \"ssdp:discover\"\r\nMX: 2\r\nST: %s\r\n\r\n"
           % (SSDP_ADDR[0], SSDP_ADDR[1], SSDP_ST)).encode()
    locales = adresses_locales()
    log("adresses de cette machine : %s" % (", ".join("%s (%s)" % (ip, nom) for nom, ip in locales)
                                            or "aucune (pas de reseau ?)"))
    socks = []
    for nom, ip in locales or [("defaut", None)]:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        try:
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
            if ip:
                s.bind((ip, 0))
                s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
            s.setblocking(False)
            socks.append((ip or "defaut", s))
        except OSError as ex:
            log("interface %s (%s) : %s" % (ip, nom, ex))
            s.close()
    vus, erreurs = [], set()
    try:
        fin, envoi = time.time() + delai, 0.0
        while socks and time.time() < fin:
            if time.time() - envoi > 1.0:
                for ip, s in socks:
                    try:
                        s.sendto(msg, SSDP_ADDR)
                    except OSError as ex:
                        if ip not in erreurs:
                            erreurs.add(ip)
                            log("envoi de la recherche depuis %s impossible : %s" % (ip, ex))
                envoi = time.time()
            prets, _, _ = select.select([s for _, s in socks], [], [], 0.3)
            for s in prets:
                try:
                    data, src = s.recvfrom(4096)
                except OSError:
                    continue
                loc = lire_ssdp(data.decode("latin-1", "replace"))
                if not loc or loc in vus:
                    continue
                vus.append(loc)
                log("reponse de %s : description %s" % (src[0], loc))
                if not _hote_prive(loc):
                    log("  refusee : adresse non privee")
                    continue
                ep = _lire_description_url(loc, log)
                if ep:
                    log("  interface camera : %s" % ep)
                    return ep
    finally:
        for _, s in socks:
            s.close()
    if not vus:
        log("aucune reponse a la recherche en %.0f s" % delai)
    return None


def sonder(hotes, log, ports_desc=PORTS_DESC, ports_api=PORTS_API, delai=1.5):
    """Sans reponse a la recherche : essaie la description puis l'interface aux ports habituels.
    Une reponse JSON du boitier, meme une erreur, prouve que l'interface est la."""
    for h in hotes:
        for p in ports_desc:
            ep = _lire_description_url("http://%s:%d/DmsRmtDesc.xml" % (h, p), log, delai)
            if ep:
                return ep
        for p in ports_api:
            ep = "http://%s:%d/sony/camera" % (h, p)
            try:
                Camera(ep).appel("getAvailableApiList", timeout=delai)
                return ep
            except CameraErreur as ex:
                if ex.code is not None:
                    return ep
                log("%s : %s" % (ep, ex))
    return None


# --- Interface de prise de vue ------------------------------------------------------

class Camera:
    def __init__(self, endpoint):
        if urllib.parse.urlsplit(endpoint).scheme != "http":
            raise CameraErreur("adresse de l'interface invalide : %s" % endpoint)
        self.endpoint = endpoint
        self._id = 0
        self._verrou = threading.Lock()

    def appel(self, methode, params=None, timeout=10):
        if methode not in METHODES:
            raise CameraErreur("commande refusee par l'outil : %s" % methode)
        with self._verrou:
            self._id += 1
            corps = json.dumps({"method": methode, "params": params or [], "id": self._id,
                                "version": "1.0"}).encode()
            req = urllib.request.Request(self.endpoint, data=corps,
                                         headers={"Content-Type": "application/json"})
            try:
                with _HTTP.open(req, timeout=timeout) as r:
                    rep = json.loads(_lire_borne(r, MAX_REPONSE).decode("utf-8", "replace"))
            except (OSError, ValueError) as ex:
                raise CameraErreur("boitier injoignable ou reponse illisible (%s : %s)"
                                   % (methode, ex))
        if not isinstance(rep, dict):
            raise CameraErreur("reponse inattendue a %s" % methode)
        if "error" in rep:
            err = rep["error"] if isinstance(rep["error"], list) else [None, rep["error"]]
            raise CameraErreur("%s : erreur %s %s" % (methode, err[0], err[1] if len(err) > 1 else ""),
                               err[0])
        return rep.get("result") or []

    def apis(self):
        r = self.appel("getAvailableApiList")
        return list(r[0]) if r and isinstance(r[0], list) else []

    def preparer(self):
        """Passe le boitier en mode prise de vue a distance si besoin. Renvoie la liste des
        commandes disponibles."""
        apis = self.apis()
        if "actTakePicture" not in apis and "startRecMode" in apis:
            self.appel("startRecMode")
            for _ in range(24):
                time.sleep(0.25)
                apis = self.apis()
                if "actTakePicture" in apis:
                    break
        if "getShootMode" in apis and "setShootMode" in apis:
            mode = self.appel("getShootMode")
            if mode and mode[0] != "still":
                self.appel("setShootMode", ["still"])
        if "actTakePicture" not in apis:
            raise CameraErreur("le boitier ne propose pas la prise de vue a distance "
                               "(commandes : %s)" % ", ".join(apis))
        return apis

    def photo(self):
        """Declenche. Renvoie la liste des adresses de copies reduites (« postview »)."""
        try:
            r = self.appel("actTakePicture", timeout=40)
        except CameraErreur as ex:
            if ex.code != 40403:                 # 40403 : prise longue, a attendre
                raise
            r = self.appel("awaitTakePicture", timeout=70)
        urls = r[0] if r and isinstance(r[0], list) else []
        return [u for u in urls if isinstance(u, str) and meme_hote(u, self.endpoint)]

    def zoom(self, sens):
        if sens not in ("in", "out"):
            raise CameraErreur("sens de zoom invalide")
        self.appel("actZoom", [sens, "1shot"])

    def telecharger(self, url):
        if not meme_hote(url, self.endpoint):
            raise CameraErreur("adresse d'image refusee (autre machine) : %s" % url)
        try:
            with _HTTP.open(url, timeout=15) as r:
                data = _lire_borne(r, MAX_IMAGE)
        except OSError as ex:
            raise CameraErreur("copie reduite illisible (%s)" % ex)
        if data[:2] != b"\xff\xd8":
            raise CameraErreur("la copie reduite n'est pas un JPEG")
        return data

    def debut_visee(self):
        r = self.appel("startLiveview")
        url = r[0] if r and isinstance(r[0], str) else None
        if not url or not meme_hote(url, self.endpoint):
            raise CameraErreur("adresse de visee invalide : %r" % url)
        return url


def _exact(f, n):
    buf = b""
    while len(buf) < n:
        c = f.read(n - len(buf))
        if not c:
            raise EOFError("flux de visee termine")
        buf += c
    return buf


def images_visee(f):
    """Decoupe le flux de visee Sony : en-tete commun (8 octets, 0xFF, type), en-tete de charge
    (128 octets, code 24 35 68 79, taille sur 3 octets, bourrage), puis les donnees. Renvoie les
    images JPEG (type 0x01) ; ignore les informations de cadre (type 0x02)."""
    while True:
        commun = _exact(f, 8)
        if commun[0] != 0xFF:
            raise ValueError("flux de visee desynchronise")
        charge = _exact(f, 128)
        if charge[:4] != b"\x24\x35\x68\x79":
            raise ValueError("en-tete de visee invalide")
        taille, bourrage = int.from_bytes(charge[4:7], "big"), charge[7]
        if taille > MAX_IMAGE:
            raise ValueError("image de visee trop grande")
        data = _exact(f, taille)
        if bourrage:
            _exact(f, bourrage)
        if commun[1] == 0x01:
            yield data


class Visee:
    """Une seule lecture du flux du boitier, partagee entre les pages ouvertes."""

    def __init__(self, cam, preparer=None):
        self.cam, self.preparer = cam, preparer
        self.cond = threading.Condition()
        self.image, self.num, self.abonnes, self.fil, self.erreur = None, 0, 0, None, None

    def abonner(self):
        with self.cond:
            self.abonnes += 1
            if self.fil is None:
                self.erreur = None
                self.fil = threading.Thread(target=self._lire, daemon=True)
                self.fil.start()

    def desabonner(self):
        with self.cond:
            self.abonnes -= 1

    def attendre(self, num, delai=5.0):
        with self.cond:
            self.cond.wait_for(lambda: self.num != num or self.fil is None, delai)
            return self.num, self.image, self.fil is None

    def _lire(self):
        try:
            if self.preparer:
                self.preparer()                  # startRecMode d'abord, sinon startLiveview est refuse
            url = self.cam.debut_visee()
            with _HTTP.open(url, timeout=10) as f:
                for img in images_visee(f):
                    with self.cond:
                        self.image, self.num = img, self.num + 1
                        self.cond.notify_all()
                        if self.abonnes <= 0:
                            break
        except Exception as ex:          # flux coupe, boitier en veille...
            self.erreur = str(ex)
        finally:
            try:
                self.cam.appel("stopLiveview")
            except CameraErreur:
                pass
            with self.cond:
                self.fil = None
                self.cond.notify_all()


# --- Ligne de commande --------------------------------------------------------------

class _Affiche(list):
    def append(self, m):
        print("  " + m)
        super().append(m)


def trouver(camera_url, bavard=False):
    if camera_url:
        return Camera(camera_url)
    journal = _Affiche() if bavard else []
    print("recherche du boitier sur le reseau Wi-Fi...")
    ep = decouvrir(journal=journal)
    if not ep:
        hotes = candidats()
        print("pas de reponse a la recherche ; essai direct de : %s" % ", ".join(hotes))
        ep = sonder(hotes, journal.append)
    if ep:
        print("boitier trouve : %s" % ep)
        return Camera(ep)
    detail = "" if bavard else "\n  " + "\n  ".join(journal[-20:])
    raise SystemExit("boitier introuvable.%s\n"
                     "Sur le boitier : MENU -> « Commande via smartphone », connecte cet appareil a son\n"
                     "reseau Wi-Fi, puis relance. Detail complet : diagnostic ; ou donne --camera URL." % detail)


def cmd_diagnostic(camera_url):
    """Lecture seule : montre chaque etape, sans passer le boitier en mode prise de vue."""
    import platform
    print("python %s, %s" % (platform.python_version(), platform.platform()))
    prox = [k for k in os.environ if k.lower() in ("http_proxy", "https_proxy", "all_proxy", "no_proxy")]
    print("variables de proxy : %s" % (", ".join(prox) + " (ignorees par l'outil)" if prox else "aucune"))
    print("adresses de cette machine :", ", ".join("%s (%s)" % (ip, n) for n, ip in adresses_locales()) or "aucune")
    print("passerelles :", ", ".join(passerelles()) or "aucune")
    try:
        cam = trouver(camera_url, bavard=True)
    except SystemExit as ex:
        print(ex)
        return
    for m in ("getApplicationInfo", "getAvailableApiList"):
        try:
            print("%s -> %s" % (m, cam.appel(m)))
        except CameraErreur as ex:
            print("%s -> %s" % (m, ex))


def cmd_info(cam):
    try:
        print("application :", cam.appel("getApplicationInfo"))
    except CameraErreur as ex:
        print("application : ?", ex)
    print("commandes disponibles :", ", ".join(cam.apis()))


def cmd_photo(cam, nombre, intervalle, delai, dossier):
    try:
        cam.preparer()
        if delai > 0:
            for s in range(int(round(delai)), 0, -1):
                print("  %d..." % s)
                time.sleep(1)
        for i in range(nombre):
            debut = time.time()
            urls = cam.photo()
            print("photo %d/%d prise%s" % (i + 1, nombre, "" if urls else " (pas de copie reduite)"))
            if dossier and urls:
                os.makedirs(dossier, exist_ok=True)
                chemin = os.path.join(dossier, "postview-%s-%03d.jpg" % (time.strftime("%Y%m%d-%H%M%S"), i + 1))
                with open(chemin, "wb") as fo:
                    fo.write(cam.telecharger(urls[0]))
                print("  copie reduite :", chemin)
            if i + 1 < nombre:
                time.sleep(max(0.0, intervalle - (time.time() - debut)))
    except CameraErreur as ex:
        raise SystemExit("ECHEC : %s" % ex)
    except KeyboardInterrupt:
        print("\narrete.")


# --- Page locale --------------------------------------------------------------------

class Serie:
    def __init__(self):
        self.fil, self.arret, self.faites, self.total, self.message = None, threading.Event(), 0, 0, ""


def make_server(cam, port=8766, dossier=None):
    jeton = secrets.token_urlsafe(24)
    hotes = {"127.0.0.1:%d" % port, "localhost:%d" % port}
    etat = {"derniere": None, "num": 0, "pret": False}
    serie = Serie()
    verrou_etat = threading.Lock()

    def preparer_une_fois():
        if not etat["pret"]:
            cam.preparer()
            etat["pret"] = True

    visee = Visee(cam, preparer_une_fois)

    def une_photo():
        preparer_une_fois()
        urls = cam.photo()
        if urls:
            img = cam.telecharger(urls[0])
            with verrou_etat:
                etat["derniere"], etat["num"] = img, etat["num"] + 1
            if dossier:
                os.makedirs(dossier, exist_ok=True)
                with open(os.path.join(dossier, "postview-%s-%d.jpg" % (time.strftime("%Y%m%d-%H%M%S"), etat["num"])), "wb") as fo:
                    fo.write(img)
        return bool(urls)

    def boucle_serie(nombre, intervalle):
        serie.faites, serie.total, serie.message = 0, nombre, ""
        try:
            for i in range(nombre):
                if serie.arret.is_set():
                    serie.message = "serie arretee"
                    break
                debut = time.time()
                une_photo()
                serie.faites = i + 1
                if i + 1 < nombre:
                    serie.arret.wait(max(0.0, intervalle - (time.time() - debut)))
            else:
                serie.message = "serie terminee"
        except CameraErreur as ex:
            serie.message = "serie interrompue : %s" % ex
        finally:
            serie.fil = None

    class H(BaseHTTPRequestHandler):
        server_version = "hx400v-declencheur"

        def log_message(self, fmt, *a):
            pass

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                             "img-src 'self'; connect-src 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def _garde(self, api=True):
            if self.headers.get("Host") not in hotes:
                self._send(403, {"erreur": "hote refuse"})
                return False
            origin = self.headers.get("Origin")
            if origin and origin not in ("http://" + h for h in hotes):
                self._send(403, {"erreur": "origine refusee"})
                return False
            if api:
                q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                donne = self.headers.get("X-Jeton") or (q.get("jeton") or [""])[0]
                if not secrets.compare_digest(donne, jeton):
                    self._send(403, {"erreur": "jeton manquant ou faux"})
                    return False
            return True

        def do_GET(self):
            chemin = urllib.parse.urlsplit(self.path).path
            if chemin == "/":
                if self._garde(api=False):
                    self._send(200, PAGE.replace("__JETON__", jeton).encode(), "text/html; charset=utf-8")
            elif chemin == "/api/etat":
                if self._garde():
                    self._send(200, {"camera": cam.endpoint, "num": etat["num"],
                                     "serie": {"en_cours": serie.fil is not None, "faites": serie.faites,
                                               "total": serie.total, "message": serie.message},
                                     "visee_erreur": visee.erreur})
            elif chemin == "/derniere.jpg":
                if self._garde():
                    img = etat["derniere"]
                    self._send(200, img, "image/jpeg") if img else self._send(404, {"erreur": "aucune photo"})
            elif chemin == "/visee.mjpg":
                if self._garde():
                    self._visee()
            else:
                self._send(404, {"erreur": "inconnu"})

        def _visee(self):
            visee.abonner()
            try:
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=img")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                num = 0
                while True:
                    num, img, fini = visee.attendre(num)
                    if fini and img is None:
                        break
                    if img:
                        self.wfile.write(b"--img\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(img))
                        self.wfile.write(img + b"\r\n")
                    if fini:
                        break
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                visee.desabonner()

        def do_POST(self):
            chemin = urllib.parse.urlsplit(self.path).path
            if chemin not in ("/api/photo", "/api/zoom", "/api/serie", "/api/serie/arret"):
                return self._send(404, {"erreur": "inconnu"})
            if not self._garde():
                return
            if not (self.headers.get("Content-Type") or "").startswith("application/json"):
                return self._send(415, {"erreur": "JSON attendu"})
            try:
                n = int(self.headers.get("Content-Length") or 0)
                req = json.loads(self.rfile.read(n).decode() or "{}") if 0 <= n <= 4096 else None
            except (ValueError, UnicodeDecodeError):
                req = None
            if not isinstance(req, dict):
                return self._send(400, {"erreur": "requete invalide"})
            try:
                if chemin == "/api/photo":
                    if serie.fil is not None:
                        return self._send(409, {"erreur": "une serie est en cours"})
                    ok = une_photo()
                    self._send(200, {"ok": True, "num": etat["num"], "copie": ok})
                elif chemin == "/api/zoom":
                    preparer_une_fois()
                    cam.zoom(req.get("sens"))
                    self._send(200, {"ok": True})
                elif chemin == "/api/serie":
                    nombre, intervalle = req.get("nombre"), req.get("intervalle")
                    if not (isinstance(nombre, int) and 1 <= nombre <= 9999
                            and isinstance(intervalle, (int, float)) and 1 <= intervalle <= 86400):
                        return self._send(400, {"erreur": "nombre (1-9999) ou intervalle (1-86400 s) invalide"})
                    if serie.fil is not None:
                        return self._send(409, {"erreur": "une serie est deja en cours"})
                    serie.arret.clear()
                    serie.fil = threading.Thread(target=boucle_serie, args=(nombre, float(intervalle)), daemon=True)
                    serie.fil.start()
                    self._send(200, {"ok": True})
                else:
                    serie.arret.set()
                    self._send(200, {"ok": True})
            except CameraErreur as ex:
                self._send(409, {"erreur": str(ex)})
            except Exception as ex:
                self._send(500, {"erreur": "erreur inattendue (%s: %s)" % (type(ex).__name__, ex)})

    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    srv.daemon_threads = True
    srv.jeton = jeton
    return srv


PAGE = r"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="jeton" content="__JETON__">
<title>HX400V Déclencheur</title>
<style>
:root{--bg:#f6f6f3;--card:#fff;--ink:#1d1d1b;--mute:#6b6b66;--line:#e2e1dc;--acc:#d93a2b;--acc-ink:#fff;--ok:#1f7a4d;--bad:#b3261e;--chip:#eeeeea}
@media (prefers-color-scheme:dark){:root{--bg:#121211;--card:#1d1d1b;--ink:#ecebe6;--mute:#a3a29b;--line:#34332f;--acc:#ff6a55;--acc-ink:#1a0b08;--ok:#5cc48d;--bad:#f2867d;--chip:#2a2a27}}
*{box-sizing:border-box}[hidden]{display:none!important}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:620px;margin:0 auto;padding:16px 16px 40px}
header{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;margin-bottom:14px}
h1{font-size:19px;margin:0}h2{font-size:15px;margin:0 0 10px}
.pill{font-size:13px;padding:4px 10px;border-radius:99px;background:var(--chip);color:var(--mute)}
.pill.ok{color:var(--ok)}.pill.bad{color:var(--bad)}
section{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px;margin-bottom:12px}
.shoot{display:flex;flex-direction:column;align-items:center;gap:10px;padding:8px 0}
#declencher{width:132px;height:132px;border-radius:50%;border:6px solid color-mix(in srgb,var(--acc) 30%,transparent);background:var(--acc);color:var(--acc-ink);font:600 18px system-ui,sans-serif;cursor:pointer;box-shadow:0 2px 0 rgba(0,0,0,.08)}
#declencher:active{transform:scale(.97)}#declencher:disabled{opacity:.45;cursor:not-allowed}
#compte{font-size:28px;font-weight:700;min-height:34px;font-variant-numeric:tabular-nums}
.row{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
button{font:inherit;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--ink);padding:8px 14px;cursor:pointer}
button:disabled{opacity:.45;cursor:not-allowed}
select,input[type=number]{font:inherit;padding:6px 8px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--ink);width:96px}
label.f{display:flex;flex-direction:column;gap:4px;font-size:13px;color:var(--mute)}
.view{background:#000;border-radius:10px;overflow:hidden;aspect-ratio:4/3;display:flex;align-items:center;justify-content:center}
.view img{width:100%;height:100%;object-fit:contain}
.note{color:var(--mute);font-size:13px}
#derniere{max-width:100%;border-radius:10px;display:block}
pre{white-space:pre-wrap;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:10px;font-size:12.5px;max-height:200px;overflow:auto;margin:0}
</style></head><body><main>
<header><h1>HX400V — déclencheur</h1><span id="conn" class="pill">…</span></header>
<section><div class="shoot"><div id="compte"></div><button id="declencher">Déclencher</button>
<div class="row"><label class="f">Retardateur<select id="delai"><option value="0">aucun</option><option value="2">2 s</option><option value="5">5 s</option><option value="10">10 s</option></select></label></div>
<p class="note">La photo est enregistrée sur la carte, avec les réglages du boîtier.</p></div></section>
<section><div class="row" style="justify-content:space-between"><h2>Visée</h2><div class="row"><button id="zout" title="Zoom arrière">−</button><button id="zin" title="Zoom avant">+</button><button id="bvisee">Afficher</button></div></div>
<div class="view" id="vbox" hidden><img id="visee" alt="visée en direct"></div></section>
<section><h2>Série (intervallomètre)</h2>
<div class="row"><label class="f">Nombre<input type="number" id="nombre" min="1" max="9999" value="10"></label><label class="f">Intervalle (s)<input type="number" id="intervalle" min="1" max="86400" value="5"></label>
<button id="bserie">Lancer</button><button id="barret" hidden>Arrêter</button></div><p class="note" id="sinfo"></p></section>
<section id="sder" hidden><h2>Dernière photo <span class="note">(copie réduite)</span></h2><img id="derniere" alt="dernière photo"></section>
<section><h2>Journal</h2><pre id="journal">—</pre></section>
</main><script>
const J=document.querySelector('meta[name=jeton]').content;const $=s=>document.querySelector(s);
let enSerie=false,num=0,vErr=null;
function log(t){$('#journal').textContent=new Date().toLocaleTimeString()+'  '+t+'\n'+($('#journal').textContent==='—'?'':$('#journal').textContent)}
async function api(p,body){const o={headers:{'X-Jeton':J}};if(body!==undefined){o.method='POST';o.headers['Content-Type']='application/json';o.body=JSON.stringify(body)}
 const r=await fetch(p,o);let j={};try{j=await r.json()}catch(e){}if(!r.ok)throw new Error(j.erreur||('erreur '+r.status));return j}
function majDerniere(n){if(n&&n!==num){num=n;$('#derniere').src='/derniere.jpg?jeton='+J+'&n='+n;$('#sder').hidden=false}}
async function etat(){try{const e=await api('/api/etat');$('#conn').textContent='boîtier : '+new URL(e.camera).host;$('#conn').className='pill ok';
 enSerie=e.serie.en_cours;$('#bserie').hidden=enSerie;$('#barret').hidden=!enSerie;$('#declencher').disabled=enSerie;
 $('#sinfo').textContent=enSerie?('en cours : '+e.serie.faites+' / '+e.serie.total):(e.serie.message?e.serie.message+' ('+e.serie.faites+' / '+e.serie.total+')':'');
 if(e.visee_erreur&&e.visee_erreur!==vErr&&!$('#vbox').hidden)log('visée : '+e.visee_erreur);vErr=e.visee_erreur;
 majDerniere(e.num)}catch(x){$('#conn').textContent='hors ligne';$('#conn').className='pill bad'}}
$('#declencher').onclick=async()=>{const b=$('#declencher');b.disabled=true;try{let d=+$('#delai').value;
 while(d>0){$('#compte').textContent=d;await new Promise(r=>setTimeout(r,1000));d--}$('#compte').textContent='';
 const r=await api('/api/photo',{});log('photo prise'+(r.copie?'':' (pas de copie réduite)'));majDerniere(r.num)}
 catch(x){$('#compte').textContent='';log(x.message)}finally{b.disabled=enSerie}};
async function zoom(s){try{await api('/api/zoom',{sens:s})}catch(x){log(x.message)}}
$('#zin').onclick=()=>zoom('in');$('#zout').onclick=()=>zoom('out');
$('#bvisee').onclick=()=>{const on=$('#vbox').hidden;$('#vbox').hidden=!on;$('#bvisee').textContent=on?'Masquer':'Afficher';
 $('#visee').src=on?('/visee.mjpg?jeton='+J+'&t='+Date.now()):''};
$('#visee').onerror=()=>{if(!$('#vbox').hidden)log('visée interrompue (boîtier en veille ?)')};
$('#bserie').onclick=async()=>{try{await api('/api/serie',{nombre:parseInt($('#nombre').value,10),intervalle:parseFloat($('#intervalle').value)});log('série lancée');etat()}catch(x){log(x.message)}};
$('#barret').onclick=async()=>{try{await api('/api/serie/arret',{});log('arrêt demandé')}catch(x){log(x.message)}};
etat();setInterval(etat,2000);
</script></body></html>
"""


def main():
    ap = argparse.ArgumentParser(description="declencheur a distance du HX400V (Wi-Fi du boitier)")
    ap.add_argument("cmd", nargs="?", default="page", choices=["page", "info", "photo", "diagnostic"])
    ap.add_argument("--camera", help="adresse de l'interface, ex. http://192.168.122.1:8080/sony/camera")
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--nombre", type=int, default=1)
    ap.add_argument("--intervalle", type=float, default=5.0)
    ap.add_argument("--delai", type=float, default=0.0)
    ap.add_argument("--telecharger", metavar="DOSSIER", help="enregistre les copies reduites ici")
    ap.add_argument("--pas-de-navigateur", action="store_true")
    a = ap.parse_args()
    if a.nombre < 1 or a.intervalle < 0 or a.delai < 0:
        raise SystemExit("--nombre >= 1, --intervalle et --delai >= 0")
    if a.cmd == "diagnostic":
        return cmd_diagnostic(a.camera)
    try:
        cam = trouver(a.camera)
    except CameraErreur as ex:
        raise SystemExit(str(ex))
    if a.cmd == "info":
        return cmd_info(cam)
    if a.cmd == "photo":
        return cmd_photo(cam, a.nombre, a.intervalle, a.delai, a.telecharger)
    try:
        srv = make_server(cam, a.port, a.telecharger)
    except OSError as ex:
        raise SystemExit("port local %d indisponible (%s) : relance avec --port AUTRE" % (a.port, ex))
    url = "http://127.0.0.1:%d/" % a.port
    print("Declencheur : %s   (boitier %s ; Ctrl+C pour arreter)" % (url, cam.endpoint))
    if not a.pas_de_navigateur:
        import webbrowser
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\narret.")


if __name__ == "__main__":
    main()
