"""Een nieuwe versie start ook als er nog een oude openstaat (app/start.py). Geen internet nodig, en Windows wordt nagedaan.
Draaien: python -m tests.test_start"""

import json, os, socket, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import config

config.LOCAL_FILE = Path(tempfile.mkdtemp()) / "local.json"
from app import start, system

# ---- netstat, ook in het Duits; andere poorten en verbindingen tellen niet
NET = """
Actieve verbindingen

  Proto  Lokaal adres           Extern adres           Status           PID
  TCP    0.0.0.0:135            0.0.0.0:0              LISTENING        1200
  TCP    127.0.0.1:18001        0.0.0.0:0              LISTENING        77
  TCP    127.0.0.1:8001         127.0.0.1:51234        ESTABLISHED      4242
  TCP    127.0.0.1:8001         0.0.0.0:0              ABH\u00d6REN         4242
"""
assert start.luisteraar(NET) == 4242 and start.luisteraar("") is None

# ---- welke processen zijn oude Garagefietsen?
P = lambda nr, ouder, naam, regel: dict(ProcessId=str(nr), ParentProcessId=str(ouder), Name=naam, CommandLine=regel)
DL = "C:\\Users\\J\\Downloads\\"
py = '"C:\\Users\\J\\AppData\\Local\\Garagefiets\\venv\\Scripts\\python.exe" -m '
processen = [
    P(1, 0, "explorer.exe", "explorer.exe"),
    P(10, 1, "cmd.exe", f'cmd /c ""{DL}Garagefiets-15.10\\garagefiets\\start.bat" "'),
    P(11, 10, "python.exe", py + "uvicorn app3d.server:app --host 127.0.0.1 --port 8001"),
    P(20, 1, "cmd.exe", f'cmd /c ""{DL}Garagefiets-15.11\\garagefiets\\start.bat" "'),
    P(30, 1, "cmd.exe", f'cmd /c ""{DL}Garagefiets-15.12.1\\garagefiets\\start.bat" "'),
    P(31, 30, "python.exe", py + "app.start"),
    P(32, 1, "cmd.exe", f'cmd /c ""{DL}Garagefiets-15.12.1\\garagefiets\\start.bat" "'),
    P(40, 1, "python.exe", "python -m uvicorn iets.anders:app --port 9000"),
    P(41, 1, "cmd.exe", 'cmd /c "D:\\werk\\start.bat"'),
    P(42, 1, "System", None),
]
assert start.oude_vensters(processen, 31, DL + "Garagefiets-15.12.1\\garagefiets") == [10, 11, 20]


# ---- de keuze: starten, alleen openen of de oude sluiten
class Nep(BaseHTTPRequestHandler):
    antwoord, stuk = {}, False

    def do_GET(self):
        oud = self.path == "/gf/api/system"
        ok = oud and not self.stuk or self.path == "/"
        self.send_response(200 if ok else 503)
        self.end_headers()
        self.wfile.write(b"<title>Garagefiets</title>" if self.path == "/" else json.dumps(self.antwoord).encode())

    def log_message(self, *a):
        pass


def server(**antwoord):
    s = HTTPServer(("127.0.0.1", start.POORT), Nep)
    Nep.antwoord = antwoord
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def sluit(s):
    s.shutdown()
    s.server_close()


vrij = socket.socket()
vrij.bind(("127.0.0.1", 0))
start.POORT = vrij.getsockname()[1]
vrij.close()
start.ADRES = f"http://127.0.0.1:{start.POORT}"
eigen, gestopt = system.version(), []
assert start.draait() is None
s, uitleg = start.maak_plek(stop=lambda: gestopt.append(1), wacht=0)
assert s and uitleg is None
s.close()
gestopt.clear()
for v, verwacht in ((eigen, ""), ("99.0", "")):  # al open: alleen het scherm
    n = server(version=v)
    assert start.maak_plek(stop=lambda: gestopt.append(1), wacht=0) == (None, verwacht)
    sluit(n)
assert not gestopt
n = server(version="15.12", rit=True)
assert "rit" in start.maak_plek(stop=lambda: gestopt.append(1), wacht=0)[1] and not gestopt
sluit(n)
for stuk in (False, True):  # een oude, ook als die zijn bibliotheek kwijt is
    Nep.stuk = stuk
    n = server(version="15.10")
    s, uitleg = start.maak_plek(stop=lambda n=n: (gestopt.append(1), sluit(n)), wacht=0)
    assert s and uitleg is None
    s.close()
Nep.stuk = False
assert len(gestopt) == 2
n = server(version="15.10")
assert "opnieuw" in start.maak_plek(stop=lambda: None, wacht=0)[1], (
    "blijft hangen: uitleg in plaats van eeuwig proberen"
)
sluit(n)
n = socket.create_server(("127.0.0.1", start.POORT))  # iets dat geen antwoord geeft op onze vraag
threading.Thread(target=lambda: [n.accept()[0].close() for _ in range(9)], daemon=True).start()
assert "ander programma" in start.maak_plek(stop=lambda: gestopt.append(1), wacht=0)[1]
n.close()

# ---- start.bat: de regel na het starten staat (in bytes) waar hij tot en met 15.12 stond, voor het bijwerken
bat = (config.ROOT / "start.bat").read_bytes()
assert b"\n" not in bat.replace(b"\r\n", b"") and bat.index(b"rem exitcode 3") == 792, bat.index(b"rem exitcode 3")
assert b"app.start %1" in bat and b"goto loop" in bat and os.path.exists(config.ROOT / "app" / "start.py")
print("ALLES OK")
