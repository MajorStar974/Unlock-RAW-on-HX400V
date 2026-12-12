"""Tests de tools/hx400v_declencheur.py contre un faux boitier (tests/fakeremote.py).
Aucune camera necessaire ; rien n'est laisse sur le disque.

usage : python3 -I tests/test_declencheur.py
"""
import contextlib, http.client, io, json, os, shutil, sys, tempfile, threading, time, urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, "..", "tools"))
import hx400v_declencheur as D  # noqa: E402
from fakeremote import FakeRemote  # noqa: E402

ok = True


def check(label, cond):
    global ok
    print(("  OK   " if cond else "  ECHEC ") + label)
    ok &= bool(cond)


print("A. decouverte : reponse SSDP et description")
rep = ("HTTP/1.1 200 OK\r\nCACHE-CONTROL: max-age=1800\r\nLOCATION: http://192.168.122.1:64321/DmsRmtDesc.xml\r\n"
       "ST: urn:schemas-sony-com:service:ScalarWebAPI:1\r\n\r\n")
check("LOCATION lue", D.lire_ssdp(rep) == "http://192.168.122.1:64321/DmsRmtDesc.xml")
check("autre service ignore", D.lire_ssdp(rep.replace("ScalarWebAPI:1", "Other:1")) is None)
f = FakeRemote().start()
xml = urllib.request.urlopen(f.base + "/DmsRmtDesc.xml").read().decode()
check("adresse de l'interface camera = %s" % f.endpoint,
      D.lire_description(xml, f.base + "/DmsRmtDesc.xml") == f.endpoint)
check("interface sur une autre machine que la description : refusee",
      D.lire_description(xml, "http://127.0.0.2:1/DmsRmtDesc.xml") is None)
check("adresse publique : refusee",
      D.lire_description(xml.replace("127.0.0.1", "8.8.8.8"), "http://8.8.8.8:1/DmsRmtDesc.xml") is None)

print("B. preparation, photo, copie reduite")
cam = D.Camera(f.endpoint)
apis = cam.preparer()
check("startRecMode envoye, actTakePicture disponible ensuite",
      "startRecMode" in f.appels and "actTakePicture" in apis)
check("mode film -> photo (setShootMode still)", f.mode == "still")
urls = cam.photo()
check("une photo, adresse de copie sur le boitier", f.photos == 1 and len(urls) == 1 and D.meme_hote(urls[0], f.endpoint))
img = cam.telecharger(urls[0])
check("copie reduite = JPEG", img[:2] == b"\xff\xd8")
cam.zoom("in"); cam.zoom("out")
check("zoom avant puis arriere", f.zooms == [("in", "1shot"), ("out", "1shot")])
try:
    cam.zoom("loin"); check("sens de zoom invalide refuse", False)
except D.CameraErreur:
    check("sens de zoom invalide refuse", True)

print("C. commandes hors liste : refusees sans rien envoyer")
avant = list(f.appels)
for m in ("actFormatStorage", "actShutdown", "setCurrentTime", "setStillSize"):
    try:
        cam.appel(m); check("%s refuse" % m, False)
    except D.CameraErreur:
        check("%s refuse" % m, True)
check("rien n'a ete envoye au boitier", f.appels == avant)
f.stop()

print("D. prise longue (40403 -> awaitTakePicture) et copie sur une autre machine")
f = FakeRemote(longue=True, mode="still").start()
cam = D.Camera(f.endpoint); cam.preparer()
urls = cam.photo()
check("awaitTakePicture utilise, une seule photo", "awaitTakePicture" in f.appels and f.photos == 1 and len(urls) == 1)
check("setShootMode non envoye (deja en photo)", "setShootMode" not in f.appels)
f.stop()
f = FakeRemote(postview_etranger=True).start()
cam = D.Camera(f.endpoint); cam.preparer()
check("adresse de copie sur une autre machine : ignoree", cam.photo() == [] and f.photos == 1)
try:
    cam.telecharger("http://10.9.9.9/x.jpg"); check("telechargement ailleurs refuse", False)
except D.CameraErreur:
    check("telechargement ailleurs refuse", True)
f.stop()

print("E. flux de visee")
f = FakeRemote().start()
cam = D.Camera(f.endpoint); cam.preparer()
url = cam.debut_visee()
with urllib.request.urlopen(url, timeout=5) as r:
    gen = D.images_visee(r)
    vues = [next(gen) for _ in range(4)]
check("4 images extraites (infos de cadre et bourrage ignores)",
      vues[:3] == f.vues and vues[3] == f.vues[0])
try:
    next(D.images_visee(io.BytesIO(b"\x00" * 200))); check("flux invalide refuse", False)
except ValueError:
    check("flux invalide refuse", True)
try:
    bad = b"\xff\x01" + b"\x00" * 6 + b"\x24\x35\x68\x79" + (D.MAX_IMAGE + 1).to_bytes(3, "big") + b"\x00" * 121
    next(D.images_visee(io.BytesIO(bad))); check("image annoncee trop grande refusee", False)
except ValueError:
    check("image annoncee trop grande refusee", True)

print("F. ligne de commande : serie de 3")
dossier = tempfile.mkdtemp(prefix="decl-")
avant = f.photos
with contextlib.redirect_stdout(io.StringIO()):
    D.cmd_photo(cam, 3, 0.0, 0.0, dossier)
check("3 photos prises, 3 copies enregistrees", f.photos == avant + 3 and len(os.listdir(dossier)) == 3)
shutil.rmtree(dossier, ignore_errors=True)

print("G. page locale")
srv = D.make_server(cam, 0)
port = srv.server_address[1]
srv.server_close()
srv = D.make_server(cam, port)
threading.Thread(target=srv.serve_forever, daemon=True).start()
J = srv.jeton


def appel(meth, chemin, corps=None, jeton=J, hote=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    h = {"Host": hote or "127.0.0.1:%d" % port}
    if jeton:
        h["X-Jeton"] = jeton
    data = None
    if corps is not None:
        data = json.dumps(corps).encode(); h["Content-Type"] = "application/json"
    c.request(meth, chemin, body=data, headers=h)
    r = c.getresponse(); raw = r.read(); ct = r.getheader("Content-Type"); c.close()
    try:
        return r.status, json.loads(raw)
    except ValueError:
        return r.status, (ct, raw)


st, page = appel("GET", "/", jeton=None)
check("page servie avec le jeton", st == 200 and J.encode() in page[1])
check("API sans jeton : 403", appel("GET", "/api/etat", jeton=None)[0] == 403)
check("Host etranger : 403", appel("GET", "/api/etat", hote="evil.example")[0] == 403)
check("image sans jeton : 403", appel("GET", "/derniere.jpg", jeton=None)[0] == 403)
avant = f.photos
st, r = appel("POST", "/api/photo", {})
check("bouton Declencher : une photo", st == 200 and f.photos == avant + 1)
st, r = appel("GET", "/derniere.jpg?jeton=" + J, jeton=None)
check("derniere copie servie (JPEG)", st == 200 and r[0] == "image/jpeg" and r[1][:2] == b"\xff\xd8")
st, r = appel("POST", "/api/zoom", {"sens": "in"})
check("zoom par la page", st == 200 and f.zooms[-1] == ("in", "1shot"))
check("intervalle 0 refuse", appel("POST", "/api/serie", {"nombre": 3, "intervalle": 0})[0] == 400)
avant = f.photos
check("serie de 3 lancee", appel("POST", "/api/serie", {"nombre": 3, "intervalle": 1})[0] == 200)
check("photo refusee pendant la serie", appel("POST", "/api/photo", {})[0] == 409)
for _ in range(60):
    if not appel("GET", "/api/etat")[1]["serie"]["en_cours"]:
        break
    time.sleep(0.1)
e = appel("GET", "/api/etat")[1]
check("serie terminee : 3 photos", f.photos == avant + 3 and e["serie"]["faites"] == 3)
avant = f.photos
appel("POST", "/api/serie", {"nombre": 50, "intervalle": 1})
time.sleep(0.3)
appel("POST", "/api/serie/arret", {})
for _ in range(40):
    if not appel("GET", "/api/etat")[1]["serie"]["en_cours"]:
        break
    time.sleep(0.1)
check("serie arretee avant la fin", 1 <= f.photos - avant < 50 and not appel("GET", "/api/etat")[1]["serie"]["en_cours"])

c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
c.request("GET", "/visee.mjpg?jeton=" + J, headers={"Host": "127.0.0.1:%d" % port})
r = c.getresponse()
debut = r.read(600)
statut, ctype = r.status, r.getheader("Content-Type")
r.close(); c.close()                      # la reponse garde la connexion : fermer les deux
check("visee : flux multipart d'images JPEG",
      statut == 200 and "multipart/x-mixed-replace" in ctype
      and b"Content-Type: image/jpeg" in debut and b"\xff\xd8" in debut)
for _ in range(30):
    if "stopLiveview" in f.appels:
        break
    time.sleep(0.1)
check("visee arretee quand la page se ferme (stopLiveview envoye)", "stopLiveview" in f.appels)
check("aucune commande hors liste envoyee au boitier", set(f.appels) <= D.METHODES)
srv.shutdown(); srv.server_close(); f.stop()

print("H. visee ouverte avant toute photo (boitier pas encore en mode prise de vue)")
f = FakeRemote().start()
srv = D.make_server(D.Camera(f.endpoint), port)
threading.Thread(target=srv.serve_forever, daemon=True).start()
c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
c.request("GET", "/visee.mjpg?jeton=" + srv.jeton, headers={"Host": "127.0.0.1:%d" % port})
r = c.getresponse(); debut = r.read(600); r.close(); c.close()
check("startRecMode avant startLiveview, images recues",
      f.appels.index("startRecMode") < f.appels.index("startLiveview") and b"\xff\xd8" in debut)
srv.shutdown(); srv.server_close(); f.stop()

print("I. proxy du systeme ignore")
f = FakeRemote().start()
sauve = {k: os.environ.get(k) for k in ("http_proxy", "HTTP_PROXY")}
os.environ["http_proxy"] = os.environ["HTTP_PROXY"] = "http://127.0.0.1:9"     # proxy mort
os.environ.pop("no_proxy", None); os.environ.pop("NO_PROXY", None)
try:
    check("boitier joint malgre un http_proxy mort", "getAvailableApiList" in D.Camera(f.endpoint).apis())
except D.CameraErreur as ex:
    check("boitier joint malgre un http_proxy mort (%s)" % ex, False)
for k, v in sauve.items():
    if v is None:
        os.environ.pop(k, None)
    else:
        os.environ[k] = v

print("J. sans reponse a la recherche : essai direct des adresses")
journal = []
check("trouve par la description", D.sonder(["127.0.0.1"], journal.append, ports_desc=[f.port], ports_api=[]) == f.endpoint)
journal = []
check("trouve par l'interface (description absente)",
      D.sonder(["127.0.0.1"], journal.append, ports_desc=[1], ports_api=[f.port]) == f.endpoint)
journal = []
r = D.sonder(["127.0.0.1"], journal.append, ports_desc=[1], ports_api=[2])
check("rien trouve : chaque echec est note (%d lignes)" % len(journal), r is None and len(journal) == 2)
loc = D.adresses_locales()
check("adresses locales : liste (interface, IPv4) sans 127.x",
      isinstance(loc, list) and all(isinstance(ip, str) and not ip.startswith("127.") for _, ip in loc))
cand = D.candidats()
check("candidats : adresses habituelles incluses, pas les adresses de cette machine",
      "192.168.122.1" in cand and not set(cand) & {ip for _, ip in loc})

print("K. diagnostic : lecture seule")
avant = list(f.appels)
out = io.StringIO()
with contextlib.redirect_stdout(out):
    D.cmd_diagnostic(f.endpoint)
nouveaux = f.appels[len(avant):]
check("diagnostic : liste des commandes affichee", "getAvailableApiList ->" in out.getvalue())
check("diagnostic : ni startRecMode ni prise de vue", not {"startRecMode", "actTakePicture"} & set(nouveaux))
f.stop()

print("\nRESULTAT :", "TOUS LES TESTS PASSENT" if ok else "DES TESTS ECHOUENT")
sys.exit(0 if ok else 1)
