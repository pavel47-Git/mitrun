"""
Captures d'écran du site MITRUN pour le guide utilisateur (livrable 2).

Prérequis : le serveur de développement tourne (python manage.py runserver) avec les
données de démonstration. Les comptes de démonstration sont connectés par une session
créée directement en base (aucun mot de passe n'est saisi). Rien n'est modifié sur le site :
le script ne fait qu'ouvrir des pages et, au besoin, déplier un menu ou une fenêtre.

    python docs/soutenance/_outils/captures.py            (toutes les captures)
    python docs/soutenance/_outils/captures.py 05 12      (seulement celles-ci)
"""
from __future__ import annotations

import base64
import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE.parent / "captures"
SITE = "http://localhost:8000"
PORT = 9339
BROWSER = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")


# --------------------------------------------------------------------------- Sessions de démonstration

def session_for(username: str) -> str:
    import django

    django.setup()
    from importlib import import_module

    from django.conf import settings
    from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY, get_user_model

    user = get_user_model().objects.get(username=username)
    store = import_module(settings.SESSION_ENGINE).SessionStore()
    store[SESSION_KEY] = str(user.pk)
    store[BACKEND_SESSION_KEY] = settings.AUTHENTICATION_BACKENDS[0]
    store[HASH_SESSION_KEY] = user.get_session_auth_hash()
    store.create()
    return store.session_key


def lookup() -> dict:
    """Références réelles des données de démonstration (paiement en attente, reçu…)."""
    import django

    django.setup()
    from apps.finance.models import Receipt
    from apps.payments.models import Payment

    payer_field = next(f.name for f in Payment._meta.fields if f.name in ("payer", "user", "member", "client"))
    pending = Payment.objects.filter(**{f"{payer_field}__username": "awa_ngono"}, status=Payment.Status.PENDING).first()
    receipt = Receipt.objects.order_by("number").first()
    # Comptes réels (hors démonstration) : pseudo et nom affiché, masqués sur toutes les captures.
    from django.contrib.auth import get_user_model

    private = set()
    for user in get_user_model().objects.exclude(email__iendswith="@demo.mitrun.cm").select_related("profile"):
        private.add(user.username)
        name = getattr(getattr(user, "profile", None), "display_name", "")
        if name and len(name) >= 4:
            private.add(name)
    return {
        "pending": pending.reference if pending else "",
        "receipt": receipt.number if receipt else "",
        "receipt_owner": getattr(receipt, "owner", None) and receipt.owner.username,
        "private": sorted(private),
    }


# --------------------------------------------------------------------------- Mini client DevTools (WebSocket)

class DevTools:
    def __init__(self, ws_url: str):
        host_port, path = ws_url.removeprefix("ws://").split("/", 1)
        host, port = host_port.split(":")
        self.sock = socket.create_connection((host, int(port)), timeout=60)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall(
            f"GET /{path} HTTP/1.1\r\nHost: {host_port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode()
        )
        response = b""
        while b"\r\n\r\n" not in response:
            response += self.sock.recv(1)
        if b" 101 " not in response.split(b"\r\n")[0]:
            raise RuntimeError(response.decode(errors="replace"))
        self.next_id = 0

    def _send(self, text: str) -> None:
        data = text.encode()
        header = bytearray([0x81])
        if len(data) < 126:
            header.append(0x80 | len(data))
        elif len(data) < 65536:
            header += bytes([0x80 | 126]) + struct.pack(">H", len(data))
        else:
            header += bytes([0x80 | 127]) + struct.pack(">Q", len(data))
        mask = os.urandom(4)
        self.sock.sendall(bytes(header) + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _exact(self, n: int) -> bytes:
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("connexion DevTools fermée")
            buf += chunk
        return buf

    def _recv(self) -> str:
        message = b""
        while True:
            b1, b2 = self._exact(2)
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack(">H", self._exact(2))[0]
            elif length == 127:
                length = struct.unpack(">Q", self._exact(8))[0]
            message += self._exact(length)
            if b1 & 0x80:
                return message.decode()

    def call(self, method: str, **params):
        self.next_id += 1
        my_id = self.next_id
        self._send(json.dumps({"id": my_id, "method": method, "params": params}))
        while True:
            msg = json.loads(self._recv())
            if msg.get("id") == my_id:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def js(self, expression: str):
        result = self.call("Runtime.evaluate", expression=expression, awaitPromise=True, returnByValue=True)
        return result.get("result", {}).get("value")


# --------------------------------------------------------------------------- Liste des captures

DESKTOP = (1440, 900)
MOBILE = (390, 844)

OPEN_DROPDOWN = "document.querySelector('[data-dropdown-toggle]').click()"
OPEN_LOGIN = "document.querySelector('a.btn--ghost[data-modal-url*=\"connexion\"]').click()"
OPEN_REGISTER = "document.querySelector('a[data-modal-url*=\"inscription\"]').click()"
# Seuls les comptes de démonstration apparaissent : les comptes réels (dont pavel47) sont retirés de la page.
HIDE_PERSONAL = "true"


def hide_private(names: list[str]) -> str:
    needles = json.dumps(sorted(set(names) | {"pavel47"}))
    return (
        f"const needles = {needles};"
        "const hit = s => needles.some(n => s.includes(n));"
        "for (const e of [...document.querySelectorAll('body *')]) {"
        " if (!e.isConnected) continue;"
        " const inAttr = [...e.attributes].some(a => hit(a.value));"
        " const inText = [...e.childNodes].some(n => n.nodeType === 3 && hit(n.textContent));"
        " if (inAttr || inText) (e.closest('li, article, tr') || e).remove(); } true"
    )


def click_text(selector: str, text: str) -> str:
    return f"[...document.querySelectorAll('{selector}')].find(e => e.textContent.trim().startsWith('{text}')).click()"


def scroll_to(selector: str, offset: int = 110) -> str:
    return f"window.scrollTo(0, document.querySelector('{selector}').getBoundingClientRect().top + scrollY - {offset})"


def shots(refs: dict) -> list[dict]:
    return [
        dict(id="01", name="accueil", user=None, path="/"),
        dict(id="02", name="inscription", user=None, path="/", action=OPEN_REGISTER, wait=1.5),
        dict(id="03", name="connexion", user=None, path="/", action=OPEN_LOGIN, wait=1.5),
        dict(id="04", name="mon-espace", user="awa_ngono", path="/mon-espace/"),
        dict(id="05", name="profil-modifier", user="awa_ngono", path="/profil/modifier/"),
        dict(id="06", name="fil", user="awa_ngono", path="/publications/", action=HIDE_PERSONAL, wait=0.5),
        dict(id="07", name="nouvelle-publication", user="awa_ngono", path="/publications/nouvelle/"),
        dict(id="08", name="publication-commentaires", user="awa_ngono", path="/publications/1/", action=scroll_to("#commentaires", 260), wait=1),
        dict(id="09", name="messagerie", user="arsene237", path="/messages/3/"),
        dict(id="10", name="communaute", user="awa_ngono", path="/communautes/runners-de-bonamoussadi/"),
        dict(id="11", name="coachs", user="awa_ngono", path="/coachs/"),
        dict(id="12", name="offre-coach", user="awa_ngono", path="/offres/1/"),
        dict(id="13", name="espace-reservation", user="awa_ngono", path="/espaces/1/", action="window.scrollTo(0, [...document.querySelectorAll('h2,h3')].find(e => e.textContent.includes('Réserver un créneau')).getBoundingClientRect().top + scrollY - 140)", wait=1),
        dict(id="14", name="paiement", user="awa_ngono", path=f"/paiement/{refs['pending']}/") if refs["pending"] else None,
        dict(id="15", name="boutique", user="awa_ngono", path="/boutique/"),
        dict(id="16", name="produit", user="awa_ngono", path="/boutique/produits/1/"),
        dict(id="17", name="recus", user="awa_ngono", path="/recus/"),
        dict(id="18", name="devenir-pro", user="awa_ngono", path="/devenir-pro/"),
        dict(id="19", name="selecteur-mode", user="coach_paul", path="/espace-pro/", action=OPEN_DROPDOWN, wait=0.8),
        dict(id="20", name="espace-pro", user="coach_paul", path="/espace-pro/", wait=0, action="true", settle=4),
        dict(id="21", name="revenus", user="coach_paul", path="/espace-pro/revenus/"),
        dict(id="22", name="offres-pro", user="coach_paul", path="/espace-pro/offres/"),
        dict(id="23", name="reservations-recues", user="five_arena", path="/espace-pro/reservations/?vue=historique"),
        dict(id="24", name="produits-vendeur", user="kmer_sport", path="/espace-pro/produits/"),
        dict(id="25", name="evenements-organisateur", user="douala_running", path="/espace-pro/evenements/"),
        dict(id="26", name="booster-verifie", user="coach_paul", path="/espace-pro/booster-verifie/"),
        dict(id="27", name="backoffice", user="equipe", path="/back-office/", action="true", settle=4),
        dict(id="28", name="backoffice-bannieres", user="equipe", path="/back-office/bannieres/ajouter/"),
        dict(id="29", name="backoffice-visuels", user="equipe", path="/back-office/visuels-du-site/"),
        dict(id="30", name="backoffice-moderation", user="equipe", path="/back-office/moderation/"),
        dict(id="31", name="backoffice-demandes-pro", user="equipe", path="/back-office/demandes-pro/", action=click_text("a.chip", "Accept"), wait=2.5, after=HIDE_PERSONAL),
        dict(id="32", name="backoffice-parametres", user="equipe", path="/back-office/parametres/"),
        dict(id="33", name="mobile-accueil", user=None, path="/", size=MOBILE),
        dict(id="34", name="mobile-fil", user="awa_ngono", path="/publications/", size=MOBILE, action=HIDE_PERSONAL, wait=0.5),
        dict(id="35", name="verification-recu", user=None, path="/recus/verifier/"),
    ]


# --------------------------------------------------------------------------- Exécution

def main(only: list[str]) -> None:
    OUT.mkdir(exist_ok=True)
    refs = lookup()
    plan = [s for s in shots(refs) if s and (not only or s["id"] in only)]
    hide = hide_private(refs["private"])
    sessions: dict[str, str] = {}
    profile = tempfile.mkdtemp(prefix="mitrun-captures-")
    chrome = subprocess.Popen(
        [BROWSER, "--headless", f"--remote-debugging-port={PORT}", f"--user-data-dir={profile}",
         "--no-first-run", "--no-default-browser-check", "--hide-scrollbars", "--disable-gpu", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(50):
            try:
                targets = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=2))
                page = next(t for t in targets if t["type"] == "page")
                break
            except Exception:
                time.sleep(0.2)
        else:
            raise RuntimeError("Chrome ne répond pas")
        tools = DevTools(page["webSocketDebuggerUrl"])
        tools.call("Page.enable")
        tools.call("Network.enable")
        current_user = "?"
        for shot in plan:
            width, height = shot.get("size", DESKTOP)
            mobile = width < 600
            tools.call("Emulation.setDeviceMetricsOverride", width=width, height=height,
                       deviceScaleFactor=2 if mobile else 1.5, mobile=mobile)
            user = shot["user"]
            if user != current_user:
                tools.call("Network.clearBrowserCookies")
                if user:
                    sessions.setdefault(user, session_for(user))
                    tools.call("Network.setCookie", name="sessionid", value=sessions[user], url=SITE, path="/")
                current_user = user
            tools.call("Page.navigate", url=SITE + shot["path"])
            for _ in range(100):
                if tools.js("document.readyState") == "complete":
                    break
                time.sleep(0.1)
            tools.js("document.fonts.ready.then(() => true)")
            # Les images « lazy » s'affichent toutes, et le haut de page est visible.
            tools.js("document.querySelectorAll('img[loading=lazy]').forEach(i => i.loading = 'eager'); window.scrollTo(0, 0); true")
            time.sleep(shot.get("settle", 1.2))
            if shot.get("action"):
                tools.js(shot["action"])
                time.sleep(shot.get("wait", 1))
            if shot.get("after"):
                tools.js(shot["after"])
            # Toujours : aucun compte réel n'apparaît, seulement les comptes de démonstration.
            tools.js(hide)
            time.sleep(0.3)
            data = tools.call("Page.captureScreenshot", format="jpeg", quality=84)["data"]
            target = OUT / f"{shot['id']}-{shot['name']}.jpg"
            target.write_bytes(base64.b64decode(data))
            print(f"{target.name}  ← {shot['path']} ({user or 'visiteur'})")
    finally:
        chrome.terminate()


if __name__ == "__main__":
    main(sys.argv[1:])
