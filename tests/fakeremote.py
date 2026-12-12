"""Faux boitier pour l'interface de prise de vue a distance (Wi-Fi), pour tester
tools/hx400v_declencheur.py sans appareil.

Lancement seul, pour essayer la page a la main :
    python3 -I tests/fakeremote.py [--port 8099]
puis :
    python3 -I tools/hx400v_declencheur.py --camera http://127.0.0.1:8099/sony/camera

Ce qu'il imite (et seulement ca) : POST /sony/camera (JSON-RPC 1.0, avec les commandes relevees
dans orb-server), GET /DmsRmtDesc.xml (description), GET /postview/N.jpg (copie reduite) et
GET /liveview/liveviewstream (flux de visee au format Sony). Les images sont des mires generees par
ffmpeg s'il est installe, sinon des donnees JPEG minimales. Il n'execute AUCUN code du firmware et
ne dit rien du comportement reel du boitier.
"""
import json, os, shutil, struct, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def _jpegs():
    """(liste d'images de visee, copie reduite) en JPEG."""
    d = tempfile.mkdtemp(prefix="fakeremote-")
    try:
        if shutil.which("ffmpeg"):
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=1",
                            "-frames:v", "3", "-q:v", "12", os.path.join(d, "v%d.jpg")], check=True, timeout=30)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "smptebars=size=320x240",
                            "-frames:v", "1", "-q:v", "10", os.path.join(d, "p.jpg")], check=True, timeout=30)
            vues = [open(os.path.join(d, "v%d.jpg" % i), "rb").read() for i in (1, 2, 3)]
            return vues, open(os.path.join(d, "p.jpg"), "rb").read()
    except (OSError, subprocess.SubprocessError):
        pass
    finally:
        shutil.rmtree(d, ignore_errors=True)
    vues = [b"\xff\xd8" + bytes([i]) * 64 + b"\xff\xd9" for i in (1, 2, 3)]
    return vues, b"\xff\xd8" + b"\x55" * 128 + b"\xff\xd9"


def paquet_visee(seq, typ, data, bourrage=0):
    commun = bytes([0xFF, typ]) + struct.pack(">HI", seq & 0xFFFF, seq * 33)
    charge = b"\x24\x35\x68\x79" + len(data).to_bytes(3, "big") + bytes([bourrage]) + b"\x00" * 120
    return commun + charge + data + b"\x00" * bourrage


class FakeRemote:
    def __init__(self, port=0, longue=False, postview_etranger=False, mode="movie"):
        self.appels, self.photos, self.zooms = [], 0, []
        self.rec, self.mode = False, mode
        self.longue, self.postview_etranger = longue, postview_etranger
        self.vues, self.postview = _jpegs()
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _envoi(self, code, data, ctype):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):
                if self.path != "/sony/camera":
                    return self._envoi(404, b"{}", "application/json")
                n = int(self.headers.get("Content-Length") or 0)
                req = json.loads(self.rfile.read(n))
                res = fake.repondre(req.get("method"), req.get("params") or [])
                res["id"] = req.get("id")
                self._envoi(200, json.dumps(res).encode(), "application/json")

            def do_GET(self):
                if self.path == "/DmsRmtDesc.xml":
                    return self._envoi(200, fake.description().encode(), "text/xml")
                if self.path.startswith("/postview/"):
                    return self._envoi(200, fake.postview, "image/jpeg")
                if self.path == "/liveview/liveviewstream":
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.end_headers()
                    seq = 0
                    try:
                        while True:
                            for img in fake.vues:
                                seq += 1
                                self.wfile.write(paquet_visee(seq, 0x01, img, bourrage=seq % 3))
                                self.wfile.write(paquet_visee(seq, 0x02, b"\x01\x00" + b"\x00" * 30))
                                self.wfile.flush()
                                time.sleep(0.15)
                    except (BrokenPipeError, ConnectionResetError, OSError):
                        return
                self._envoi(404, b"", "text/plain")

        self.srv = ThreadingHTTPServer(("127.0.0.1", port), H)
        self.srv.daemon_threads = True
        self.port = self.srv.server_address[1]

    @property
    def base(self):
        return "http://127.0.0.1:%d" % self.port

    @property
    def endpoint(self):
        return self.base + "/sony/camera"

    def description(self):
        svc = ("<av:X_ScalarWebAPI_Service><av:X_ScalarWebAPI_ServiceType>%s</av:X_ScalarWebAPI_ServiceType>"
               "<av:X_ScalarWebAPI_ActionList_URL>%s/sony</av:X_ScalarWebAPI_ActionList_URL>"
               "<av:X_ScalarWebAPI_AccessType /></av:X_ScalarWebAPI_Service>")
        return ('<?xml version="1.0"?><root xmlns="urn:schemas-upnp-org:device-1-0"><device>'
                '<friendlyName>FAUX-HX400V</friendlyName>'
                '<av:X_ScalarWebAPI_DeviceInfo xmlns:av="urn:schemas-sony-com:av">'
                '<av:X_ScalarWebAPI_Version>1.0</av:X_ScalarWebAPI_Version><av:X_ScalarWebAPI_ServiceList>'
                + svc % ("guide", self.base) + svc % ("camera", self.base) +
                '</av:X_ScalarWebAPI_ServiceList></av:X_ScalarWebAPI_DeviceInfo></device></root>')

    def apis(self):
        a = ["getAvailableApiList", "getApplicationInfo", "getVersions", "startRecMode", "getEvent"]
        if self.rec:
            a += ["stopRecMode", "actTakePicture", "awaitTakePicture", "actZoom", "startLiveview",
                  "stopLiveview", "getShootMode", "setShootMode"]
        return a

    def repondre(self, m, p):
        self.appels.append(m)
        if m not in self.apis():
            return {"error": [12, "No Such Method"]} if m not in (
                "actTakePicture", "actZoom", "startLiveview") else {"error": [1, "Not Available Now"]}
        if m == "getAvailableApiList":
            return {"result": [self.apis()]}
        if m == "getApplicationInfo":
            return {"result": ["FAUX Smart Remote", "0.0"]}
        if m == "getVersions":
            return {"result": [["1.0"]]}
        if m in ("startRecMode", "stopRecMode"):
            self.rec = m == "startRecMode"
            return {"result": [0]}
        if m == "getShootMode":
            return {"result": [self.mode]}
        if m == "setShootMode":
            self.mode = p[0]
            return {"result": [0]}
        if m == "actTakePicture" and self.longue:
            self.longue = False
            return {"error": [40403, "Long shooting"]}
        if m in ("actTakePicture", "awaitTakePicture"):
            self.photos += 1
            hote = "http://10.9.9.9" if self.postview_etranger else self.base
            return {"result": [["%s/postview/%d.jpg" % (hote, self.photos)]]}
        if m == "actZoom":
            self.zooms.append(tuple(p))
            return {"result": [0]}
        if m == "startLiveview":
            return {"result": [self.base + "/liveview/liveviewstream"]}
        return {"result": [0]}

    def start(self):
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return self

    def stop(self):
        self.srv.shutdown()
        self.srv.server_close()


if __name__ == "__main__":
    import argparse, signal
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
    ap = argparse.ArgumentParser(description="faux boitier (interface de prise de vue a distance)")
    ap.add_argument("--port", type=int, default=8099)
    a = ap.parse_args()
    f = FakeRemote(a.port).start()
    print("faux boitier : %s ; Ctrl+C pour arreter" % f.endpoint)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
