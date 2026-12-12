#!/usr/bin/env python3
"""Panneau de controle local du Sony DSC-HX400V (jailbreake, telnet actif).

usage : python3 -I tools/hx400v_panneau.py [--host 192.168.0.30] [--port 8765]
                                         [--telnet-port 23] [--save-dir DOSSIER]
                                         [--pas-de-navigateur]

Ouvre une page dans le navigateur (http://127.0.0.1:8765/) qui :
  * affiche l'etat des reglages du boitier (type de fichier, qualite, selecteur, copies du menu,
    ecritures d'essais anterieurs) et l'etat du menu Qualite ;
  * permet de cocher type de fichier, qualite et « RAW au menu », puis de tout appliquer d'un
    bouton « Patcher » : les valeurs actuelles sont sauvegardees sur le PC avant chaque ecriture,
    puis ecrites, synchronisees et relues (memes fonctions que raw_exfine_live.py) ;
  * remet les valeurs d'avant le dernier patch (derniere sauvegarde) ;
  * lit, en lecture seule, la liste utilisee par chaque menu et les entrees cachees (menu-scan).

Seuls les reglages identifies sont modifiables : type de fichier (JPEG / RAW+JPEG / RAW seul),
qualite JPEG, RAW au menu Qualite. RAW+JPEG est verifie et sans probleme. RAW seul, Extra fine et
RAW au menu affichent un avertissement et demandent une confirmation (RAW seul : le boitier peut
annoncer « plus de place » ; Extra fine : non testee ; RAW au menu : sans effet visible). Les
entrees cachees des autres menus sont affichees en lecture seule (voir docs/14).

Securite : le serveur n'ecoute que sur 127.0.0.1 ; chaque appel a l'API exige un jeton aleatoire
tire au lancement (present seulement dans la page), et l'en-tete Host doit etre le sien. Une page
d'un autre site ne peut donc pas declencher d'ecriture. Les requetes sont traitees une par une.
"""
import argparse, contextlib, io, json, os, secrets, sys, time, webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import raw_exfine_live as R  # noqa: E402

TYPES = {"00": "JPEG seul", "01": "RAW seul", "02": "RAW + JPEG"}
QUALITES = {"00": "Standard", "01": "Fine", "02": "Extra fine"}
# Changements qui affichent un avertissement et demandent une confirmation, avec leur message.
# RAW+JPEG (02) est verifie et sans probleme (6 et 9 dec. 2026). RAW seul (01) prend bien des RAW,
# mais declenche un bug de place (voir le message). Extra fine reste non testee.
AVERTISSEMENTS = {
    ("type_fichier", "01"):
        "RAW seul : le 9 décembre 2026, après le passage en RAW seul, le boîtier a annoncé « plus "
        "de place » malgré une grande carte (il n'estime pas la taille d'un fichier RAW seul ; son "
        "budget de taille RAW est à zéro). Les RAW sortent, mais le boîtier peut bloquer la prise "
        "de vue. Conseil : préfère RAW+JPEG, où ce bug n'apparaît pas. Pour débloquer : choisis "
        "Fine dans le menu Qualité du boîtier (retour au JPEG).",
    ("qualite", "02"):
        "Extra fine : jamais testée sur le boîtier. Effet inconnu.",
    ("menu_qualite", True):
        "RAW au menu : le patch s'écrit bien, mais le menu du boîtier n'affiche pas encore RAW "
        "(la vue garde une copie de la liste faite au démarrage). Sans effet visible pour l'instant.",
}


class Erreur(Exception):
    pass


class Panneau:
    """Logique du panneau, sans HTTP (testable directement)."""

    def __init__(self, host, telnet_port=23, save_dir=R.SAVE_DIR_DEFAULT):
        self.host, self.telnet_port, self.save_dir = host, telnet_port, save_dir

    # -- outils
    def _connexion(self):
        try:
            return R.Telnet(self.host, port=self.telnet_port)
        except SystemExit as ex:
            raise Erreur(str(ex))

    @staticmethod
    def _capture(fn, *a):
        """Appelle une fonction de raw_exfine_live ; renvoie (resultat, journal). Un arret
        (SystemExit) devient une Erreur portant le journal."""
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                res = fn(*a)
        except SystemExit as ex:
            raise Erreur((buf.getvalue() + "\n" + str(ex)).strip())
        return res, buf.getvalue()

    @staticmethod
    def _lire(t, bkid):
        v, raw = R.bk_read(t, bkid)
        return v.hex() if v is not None else None, raw

    def _etat_menu(self, t):
        try:
            (pid, base, state), _ = self._capture(R.menu_state, t)
            return state, None
        except Erreur as ex:
            return None, str(ex)

    # -- API
    def etat(self):
        t = self._connexion()
        try:
            regl = []
            copies = [(n.replace("qualite", "qualité"), b) for n, b in R.BK_MENU_COPIES]
            groupes = [("principaux", [("Type de fichier", R.BK_FILETYPE), ("Qualité JPEG", R.BK_QUALITY),
                                       ("Sélecteur de modèle (lecture seule)", R.BK_SELECTOR)]),
                       ("copies écrites par le menu Qualité", copies),
                       ("écritures d'essais antérieurs", R.BK_EXTRA)]
            for groupe, items in groupes:
                for nom, bkid in items:
                    val, raw = self._lire(t, bkid)
                    sens = ""
                    if bkid == R.BK_FILETYPE:
                        sens = TYPES.get(val, "valeur inconnue")
                    elif bkid == R.BK_QUALITY:
                        sens = QUALITES.get(val, "valeur inconnue")
                    elif bkid == R.BK_SELECTOR:
                        sens = "HX400V (menu Qualité : Fine, Standard)" if val == "11" else "inattendu"
                    regl.append({"groupe": groupe, "nom": nom, "id": "0x%08x" % bkid,
                                 "valeur": val, "sens": sens, "brut": None if val else raw})
            menu, menu_msg = self._etat_menu(t)
        finally:
            t.close()
        val = {r["id"]: r["valeur"] for r in regl}
        sauv = R.latest_save(self.save_dir)
        return {"host": self.host, "reglages": regl,
                "type_fichier": val["0x%08x" % R.BK_FILETYPE], "qualite": val["0x%08x" % R.BK_QUALITY],
                "menu_qualite": menu, "menu_message": menu_msg,
                "avertissements": {"type_01": AVERTISSEMENTS[("type_fichier", "01")],
                                   "qualite_02": AVERTISSEMENTS[("qualite", "02")],
                                   "menu": AVERTISSEMENTS[("menu_qualite", True)]},
                "derniere_sauvegarde": os.path.basename(sauv) if sauv else None}

    def appliquer(self, req):
        want_type, want_q, want_menu = req.get("type_fichier"), req.get("qualite"), req.get("menu_qualite")
        if want_type not in TYPES or want_q not in QUALITES or not isinstance(want_menu, bool):
            raise Erreur("demande invalide : %r" % req)
        t = self._connexion()
        journal = []
        try:
            cur_type, raw1 = self._lire(t, R.BK_FILETYPE)
            cur_q, raw2 = self._lire(t, R.BK_QUALITY)
            if cur_type is None or cur_q is None:
                raise Erreur("lecture impossible des reglages actuels : rien n'est ecrit.\n%s\n%s" % (raw1, raw2))
            cur_menu, menu_msg = self._etat_menu(t)
            # Avertissements pour les changements reellement demandes.
            avert = []
            if want_type != cur_type and ("type_fichier", want_type) in AVERTISSEMENTS:
                avert.append(AVERTISSEMENTS[("type_fichier", want_type)])
            if want_q != cur_q and ("qualite", want_q) in AVERTISSEMENTS:
                avert.append(AVERTISSEMENTS[("qualite", want_q)])
            if want_menu and cur_menu != "patche" and ("menu_qualite", True) in AVERTISSEMENTS:
                avert.append(AVERTISSEMENTS[("menu_qualite", True)])
            if avert and not req.get("accepte_non_teste"):
                raise Erreur("A lire avant de continuer :\n- " + "\n- ".join(avert)
                             + "\nCoche la case de confirmation pour continuer.")
            if want_menu and cur_menu is None:
                raise Erreur("menu Qualite illisible : rien n'est ecrit.\n" + (menu_msg or ""))
            writes = []
            if want_type != cur_type:
                writes.append((R.BK_FILETYPE, int(want_type, 16)))
            if want_q != cur_q:
                writes.append((R.BK_QUALITY, int(want_q, 16)))
            if writes:
                path, log = self._capture(R.save_values, t, self.host, self.save_dir)
                journal.append(log)
                if not path:
                    raise Erreur("\n".join(journal) + "\nsauvegarde impossible : rien n'est ecrit.")
                journal.append("valeurs d'avant sauvegardees : %s" % path)
                ok, log = self._capture(R.write_and_check, t, writes)
                journal.append(log)
                if not ok:
                    raise Erreur("\n".join(journal) + "\nECHEC de verification : utilise « Restaurer ».")
            want_state = "patche" if want_menu else "origine"
            if cur_menu is not None and cur_menu != want_state:
                try:
                    _, log = self._capture(R.cmd_menu, t, "raw" if want_menu else "restore", True,
                                           self.host, self.save_dir)
                except Erreur as ex:
                    deja = ("Reglages du backup DEJA modifies :\n" + "\n".join(journal) + "\n\n") if writes else ""
                    raise Erreur(deja + "menu Qualite : " + str(ex))
                journal.append(log)
            if not writes and (cur_menu is None or cur_menu == want_state):
                journal.append("rien a changer.")
        finally:
            t.close()
        return {"journal": "\n".join(x.strip() for x in journal if x.strip())}

    def restaurer(self):
        t = self._connexion()
        try:
            _, log = self._capture(R.cmd_restore_saved, t, True, self.save_dir, None)
        finally:
            t.close()
        return {"journal": log.strip()}

    def scan(self):
        t = self._connexion()
        try:
            (pid, base, res), _ = self._capture(R.scan_menus, t)
        finally:
            t.close()
        os.makedirs(self.save_dir, exist_ok=True)
        path = os.path.join(self.save_dir, "menus-%s.json" % time.strftime("%Y%m%d-%H%M%S"))
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"date": time.strftime("%Y-%m-%d %H:%M:%S"), "pid": pid, "base": "0x%x" % base,
                       "menus": res}, f, indent=1, ensure_ascii=False)
        menus = [{"menu": fam, "utilisees": r["utilisees"], "variantes": r["variantes"],
                  "cachees": r["cachees"]} for fam, r in sorted(res.items(), key=lambda x: x[0].lower())]
        return {"menus": menus, "fichier": path}


def make_server(panneau, port=8765):
    jeton = secrets.token_urlsafe(24)
    hosts = {"127.0.0.1:%d" % port, "localhost:%d" % port}

    class H(BaseHTTPRequestHandler):
        server_version = "hx400v-panneau"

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
                             "connect-src 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def _garde(self, api=True):
            if self.headers.get("Host") not in hosts:
                self._send(403, {"erreur": "hote refuse"})
                return False
            origin = self.headers.get("Origin")
            if origin and origin not in ("http://" + h for h in hosts):
                self._send(403, {"erreur": "origine refusee"})
                return False
            if api and not secrets.compare_digest(self.headers.get("X-Panneau-Jeton", ""), jeton):
                self._send(403, {"erreur": "jeton manquant ou faux"})
                return False
            return True

        def _api(self, fn, *a):
            try:
                self._send(200, fn(*a))
            except Erreur as ex:
                self._send(409, {"erreur": str(ex)})
            except Exception as ex:          # connexion coupee en cours de route, etc.
                self._send(500, {"erreur": "erreur inattendue (%s: %s). Relis l'etat avant de "
                                           "recommencer." % (type(ex).__name__, ex)})

        def do_GET(self):
            if self.path == "/":
                if self._garde(api=False):
                    self._send(200, PAGE.replace("__JETON__", jeton).encode(), "text/html; charset=utf-8")
            elif self.path == "/api/etat":
                if self._garde():
                    self._api(panneau.etat)
            else:
                self._send(404, {"erreur": "inconnu"})

        def do_POST(self):
            routes = {"/api/appliquer": panneau.appliquer, "/api/restaurer": panneau.restaurer,
                      "/api/scan": panneau.scan}
            if self.path not in routes:
                return self._send(404, {"erreur": "inconnu"})
            if not self._garde():
                return
            if not (self.headers.get("Content-Type") or "").startswith("application/json"):
                return self._send(415, {"erreur": "JSON attendu"})
            try:
                n = int(self.headers.get("Content-Length") or 0)
                req = json.loads(self.rfile.read(n).decode() or "{}") if 0 <= n <= 65536 else None
            except (ValueError, UnicodeDecodeError):
                req = None
            if not isinstance(req, dict):
                return self._send(400, {"erreur": "requete invalide"})
            fn = routes[self.path]
            self._api(fn, req) if fn == panneau.appliquer else self._api(fn)

    srv = HTTPServer(("127.0.0.1", port), H)
    srv.jeton = jeton
    return srv


PAGE = r"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="jeton" content="__JETON__">
<title>HX400V Panneau</title>
<style>
:root{--bg:#f6f6f3;--card:#fff;--ink:#1d1d1b;--mute:#6b6b66;--line:#e2e1dc;--acc:#2b5fd9;--acc-ink:#fff;
--ok:#1f7a4d;--warn:#a5620c;--bad:#b3261e;--chip:#eef1fb}
@media (prefers-color-scheme:dark){:root{--bg:#141413;--card:#1e1e1c;--ink:#ecebe6;--mute:#a3a29b;--line:#34332f;
--acc:#7aa2ff;--acc-ink:#0d1220;--ok:#5cc48d;--warn:#e0a24a;--bad:#f2867d;--chip:#232838}}
*{box-sizing:border-box}[hidden]{display:none!important}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:980px;margin:0 auto;padding:20px 16px 48px}
header{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;margin-bottom:16px}
h1{font-size:20px;margin:0}h2{font-size:16px;margin:0 0 10px}
.pill{font-size:13px;padding:4px 10px;border-radius:99px;background:var(--chip);color:var(--mute)}
.pill.ok{color:var(--ok)}.pill.bad{color:var(--bad)}
section{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin-bottom:14px}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--mute);font-weight:600}td.mono,.mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:13px}
.grp td{color:var(--mute);font-size:12px;text-transform:uppercase;letter-spacing:.04em;padding-top:12px}
fieldset{border:0;padding:0;margin:0 0 14px}legend{font-weight:600;margin-bottom:6px}
label{display:flex;gap:8px;align-items:flex-start;padding:4px 0;cursor:pointer}
.tag{font-size:12px;border-radius:6px;padding:1px 6px;margin-left:6px;white-space:nowrap}
.tag.t{background:color-mix(in srgb,var(--ok) 15%,transparent);color:var(--ok)}
.tag.n{background:color-mix(in srgb,var(--warn) 18%,transparent);color:var(--warn)}
.row{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
button{font:inherit;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--ink);padding:8px 14px;cursor:pointer}
button.main{background:var(--acc);border-color:var(--acc);color:var(--acc-ink);font-weight:600}
button:disabled{opacity:.45;cursor:not-allowed}
.note{color:var(--mute);font-size:13px}.warn{color:var(--warn)}.err{color:var(--bad)}
.avert{border:1px solid var(--warn);border-radius:8px;padding:10px 12px;margin:8px 0;background:color-mix(in srgb,var(--warn) 10%,transparent);font-size:13.5px}
.avert div+div{margin-top:6px}
#changes{margin:8px 0 12px;padding-left:18px}
pre{white-space:pre-wrap;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:10px;font-size:12.5px;max-height:320px;overflow:auto;margin:0}
input[type=search]{font:inherit;padding:6px 10px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--ink);min-width:0;flex:1}
.tablewrap{overflow-x:auto}
@media (max-width:560px){#tetat th:nth-child(2),#tetat td:nth-child(2){display:none}}
</style></head><body><main>
<header><h1>HX400V — panneau de contrôle</h1><span id="conn" class="pill">connexion…</span></header>

<section><div class="row" style="justify-content:space-between"><h2>État du boîtier</h2><button id="relire">Relire</button></div>
<div class="tablewrap"><table id="tetat"><thead><tr><th>Réglage</th><th>Identifiant</th><th>Valeur</th><th>Signification</th></tr></thead><tbody id="etat"></tbody></table></div>
<p class="note" id="menuetat"></p></section>

<section><h2>Réglages à appliquer</h2>
<fieldset><legend>Type de fichier <span class="note">(enregistré, tient au redémarrage)</span></legend>
<label><input type="radio" name="type" value="00">JPEG seul<span class="tag t">d'origine</span></label>
<label><input type="radio" name="type" value="02">RAW + JPEG<span class="tag t">testé · conseillé</span></label>
<label><input type="radio" name="type" value="01">RAW seul<span class="tag n">bug « plus de place »</span></label></fieldset>
<fieldset><legend>Qualité JPEG <span class="note">(enregistrée)</span></legend>
<label><input type="radio" name="q" value="00">Standard</label>
<label><input type="radio" name="q" value="01">Fine</label>
<label><input type="radio" name="q" value="02">Extra fine<span class="tag n">non testée</span></label></fieldset>
<fieldset><legend>Menu Qualité du boîtier <span class="note">(en mémoire, effacé au redémarrage)</span></legend>
<label><input type="checkbox" id="menu">Proposer RAW et RAW+JPEG dans le menu<span class="tag n">expérimental · sans effet visible</span></label>
<p class="note">Pour revenir : choisis Fine dans ce menu sur le boîtier, puis décoche et patche (ou redémarre).</p></fieldset>
<div id="avertbox" class="avert" hidden></div>
<label id="acceptwrap" hidden><input type="checkbox" id="accept"><span class="warn">J'ai lu l'avertissement ci-dessus et je continue.</span></label>
<p class="note">Avant de patcher : boîtier sur l'écran de prise de vue, <b>aucun menu ouvert</b>. Les valeurs actuelles sont sauvegardées sur le PC avant chaque écriture.</p>
<div id="changesbox" hidden><b>Ce qui va changer :</b><ul id="changes"></ul></div>
<div class="row"><button class="main" id="patcher" disabled>Patcher</button><button id="restaurer">Annuler le dernier patch</button><span class="note" id="sauv"></span></div></section>

<section><div class="row" style="justify-content:space-between"><h2>Menus du boîtier <span class="note">(lecture seule)</span></h2><button id="scan">Lire les menus</button></div>
<p class="note">Lit dans la mémoire du boîtier la liste utilisée par chaque menu, et les entrées que le modèle cache. Une entrée cachée n'est pas forcément une fonction que le boîtier sait faire (voir docs/14).</p>
<div class="row" id="filtrewrap" hidden style="margin-bottom:8px"><input type="search" id="filtre" placeholder="Filtrer (ISO, Drive, Movie…)"><label style="padding:0"><input type="checkbox" id="seulcache" checked>seulement les menus avec des entrées cachées</label></div>
<div class="tablewrap"><table id="menus" hidden><thead><tr><th>Menu</th><th>Liste utilisée</th><th>Entrées cachées</th></tr></thead><tbody></tbody></table></div></section>

<section><h2>Journal</h2><pre id="journal">—</pre></section>
</main>
<script>
const J=document.querySelector('meta[name=jeton]').content;
let cur=null,menusData=[];
const $=s=>document.querySelector(s);
function log(t){$('#journal').textContent=t||'—'}
async function api(p,body){const o={headers:{'X-Panneau-Jeton':J}};
 if(body!==undefined){o.method='POST';o.headers['Content-Type']='application/json';o.body=JSON.stringify(body)}
 const r=await fetch(p,o);let j={};try{j=await r.json()}catch(e){}
 if(!r.ok)throw new Error(j.erreur||('erreur '+r.status));return j}
function busy(b){for(const id of['#relire','#patcher','#restaurer','#scan'])$(id).disabled=b;if(!b)diff()}
function want(){return{type_fichier:(document.querySelector('input[name=type]:checked')||{}).value,
 qualite:(document.querySelector('input[name=q]:checked')||{}).value,menu_qualite:$('#menu').checked}}
function diff(){const w=want(),ch=[],av=[];if(!cur){$('#patcher').disabled=true;return}
 const T={'00':'JPEG seul','01':'RAW seul','02':'RAW + JPEG'},Q={'00':'Standard','01':'Fine','02':'Extra fine'};
 const A=cur.avertissements||{};
 if(w.type_fichier&&w.type_fichier!==cur.type_fichier){ch.push('Type de fichier : '+(T[cur.type_fichier]||cur.type_fichier)+' → '+T[w.type_fichier]);if(w.type_fichier==='01'&&A.type_01)av.push(A.type_01)}
 if(w.qualite&&w.qualite!==cur.qualite){ch.push('Qualité : '+(Q[cur.qualite]||cur.qualite)+' → '+Q[w.qualite]);if(w.qualite==='02'&&A.qualite_02)av.push(A.qualite_02)}
 const m=cur.menu_qualite==='patche';if(cur.menu_qualite!==null&&w.menu_qualite!==m){ch.push(w.menu_qualite?'Menu Qualité : proposer RAW et RAW+JPEG':'Menu Qualité : liste d\'origine');if(w.menu_qualite&&A.menu)av.push(A.menu)}
 $('#changes').innerHTML='';for(const c of ch){const li=document.createElement('li');li.textContent=c;$('#changes').appendChild(li)}
 $('#changesbox').hidden=!ch.length;
 const risk=av.length>0;
 $('#avertbox').innerHTML='';for(const a of av){const d=document.createElement('div');d.textContent='⚠ '+a;$('#avertbox').appendChild(d)}
 $('#avertbox').hidden=!risk;$('#acceptwrap').hidden=!risk;
 $('#patcher').disabled=!ch.length||(risk&&!$('#accept').checked)}
function render(e){cur=e;const tb=$('#etat');tb.innerHTML='';let g=null;
 for(const r of e.reglages){if(r.groupe!==g){g=r.groupe;const tr=tb.insertRow();tr.className='grp';const td=tr.insertCell();td.colSpan=4;td.textContent=g}
  const tr=tb.insertRow();tr.insertCell().textContent=r.nom;const a=tr.insertCell();a.className='mono';a.textContent=r.id;
  const v=tr.insertCell();v.className='mono';v.textContent=r.valeur===null?'illisible':r.valeur;const s=tr.insertCell();s.textContent=r.sens||''}
 for(const el of document.querySelectorAll('input[name=type]'))el.checked=el.value===e.type_fichier;
 for(const el of document.querySelectorAll('input[name=q]'))el.checked=el.value===e.qualite;
 $('#menu').checked=e.menu_qualite==='patche';$('#menu').disabled=e.menu_qualite===null;
 $('#menuetat').textContent=e.menu_qualite===null?'Menu Qualité : état illisible — '+(e.menu_message||''):'Menu Qualité en mémoire : '+(e.menu_qualite==='patche'?'RAW proposé (patché)':'d\'origine (Fine, Standard)');
 $('#sauv').textContent=e.derniere_sauvegarde?'dernière sauvegarde : '+e.derniere_sauvegarde:'aucune sauvegarde';
 $('#conn').textContent='connecté à '+e.host;$('#conn').className='pill ok';$('#accept').checked=false;diff()}
async function relire(){busy(true);try{render(await api('/api/etat'))}catch(x){cur=null;$('#conn').textContent='boîtier injoignable';$('#conn').className='pill bad';log(x.message)}finally{busy(false)}}
$('#relire').onclick=relire;
for(const el of document.querySelectorAll('input'))el.addEventListener('change',diff);
$('#patcher').onclick=async()=>{const lines=[...document.querySelectorAll('#changes li')].map(l=>'• '+l.textContent).join('\n');
 if(!confirm('Appliquer sur le boîtier ?\n\n'+lines+'\n\nAucun menu ne doit être ouvert sur le boîtier.'))return;
 busy(true);try{const r=await api('/api/appliquer',{...want(),accepte_non_teste:$('#accept').checked});log(r.journal)}catch(x){log(x.message)}
 await relire()};
$('#restaurer').onclick=async()=>{if(!confirm('Remettre le type de fichier et la qualité d\'avant le dernier patch (dernière sauvegarde) ?'))return;
 busy(true);try{const r=await api('/api/restaurer',{});log(r.journal)}catch(x){log(x.message)}await relire()};
function drawMenus(){const tb=$('#menus tbody');tb.innerHTML='';const f=$('#filtre').value.toLowerCase(),only=$('#seulcache').checked;
 for(const m of menusData){const cach=m.cachees||[];if(only&&!cach.length)continue;if(f&&!(m.menu.toLowerCase().includes(f)||cach.join(' ').toLowerCase().includes(f)))continue;
  const tr=tb.insertRow();const a=tr.insertCell();a.className='mono';a.textContent=m.menu;
  const u=tr.insertCell();u.textContent=Object.keys(m.utilisees).length?Object.entries(m.utilisees).map(([k,n])=>k+(n>1?' ×'+n:'')).join(', '):'non trouvé';
  const c=tr.insertCell();c.className='mono';c.textContent=m.cachees===null?'—':(cach.join(', ')||'aucune')}
 $('#menus').hidden=false}
$('#filtre').oninput=drawMenus;$('#seulcache').onchange=drawMenus;
$('#scan').onclick=async()=>{busy(true);log('lecture des menus… (quelques secondes à une minute)');
 try{const r=await api('/api/scan',{});menusData=r.menus;$('#filtrewrap').hidden=false;drawMenus();
  const n=r.menus.filter(m=>(m.cachees||[]).length).length;log(n+' menus avec des entrées cachées. Résultat enregistré : '+r.fichier)}
 catch(x){log(x.message)}finally{busy(false)}};
relire();
</script></body></html>
"""


def main():
    ap = argparse.ArgumentParser(description="Panneau de controle local du HX400V")
    ap.add_argument("--host", default=R.HOST_DEFAULT, help="adresse du boitier (defaut %(default)s)")
    ap.add_argument("--telnet-port", type=int, default=23)
    ap.add_argument("--port", type=int, default=8765, help="port local de la page (defaut %(default)s)")
    ap.add_argument("--save-dir", default=R.SAVE_DIR_DEFAULT)
    ap.add_argument("--pas-de-navigateur", action="store_true")
    a = ap.parse_args()
    try:
        srv = make_server(Panneau(a.host, a.telnet_port, a.save_dir), a.port)
    except OSError as ex:
        raise SystemExit("port local %d indisponible (%s) : relance avec --port AUTRE" % (a.port, ex))
    url = "http://127.0.0.1:%d/" % a.port
    print("Panneau : %s   (boitier %s:%d ; Ctrl+C pour arreter)" % (url, a.host, a.telnet_port))
    if not a.pas_de_navigateur:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\narret.")


if __name__ == "__main__":
    main()
