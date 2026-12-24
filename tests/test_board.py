"""Quadro e sincronizacao com o GitHub (com um gh falso: nada vai para a internet).

    python tests/test_board.py
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from arasaka_gigs import core as C  # noqa: E402

open_issues = [
    {"number": 3, "title": "Crash ao exportar", "repository": {"name": "ArasakaHolo", "nameWithOwner": "Eu/ArasakaHolo"},
     "url": "https://github.com/Eu/ArasakaHolo/issues/3", "labels": [{"name": "bug"}], "body": "passos..."},
    {"number": 7, "title": "Tema claro", "repository": {"name": "ArasakaZorin", "nameWithOwner": "Eu/ArasakaZorin"},
     "url": "https://github.com/Eu/ArasakaZorin/issues/7", "labels": [], "body": ""},
]
calls = []


def fake_gh(args, timeout=60):
    calls.append(args)
    if args[:2] == ["api", "user"]:
        return "Eu\n"
    if args[:2] == ["search", "issues"]:
        return json.dumps(open_issues)
    if args[:2] == ["issue", "create"]:
        return "https://github.com/Eu/ArasakaGigs/issues/12\n"
    return ""


path = Path(tempfile.mkdtemp()) / "quadro.json"
b = C.Board(path, gh=fake_gh)
r = b.sync()
assert r == {"new": 2, "updated": 0, "closed": 0, "total": 2}
holo = next(c for c in b.cards if c.gh.number == 3)
assert holo.column == "todo" and holo.tags == ["bug"] and holo.gh.ref == "ArasakaHolo#3"

b.move(holo, "doing")
assert b.sync()["new"] == 0 and holo.column == "doing", "sincronizar de novo nao duplica nem tira da coluna"

open_issues.pop(0)                                    # fechada no GitHub
r = b.sync()
assert r["closed"] == 1 and holo.column == "done" and holo.issue["state"] == "closed"

limit, C.SYNC_LIMIT = C.SYNC_LIMIT, 1                  # lista cortada no limite: nada e dado como fechado
kept = open_issues.pop(0)
open_issues.append({**kept, "number": 99, "title": "Outra", "url": kept["url"].replace("/7", "/99")})
assert b.sync()["closed"] == 0, "issue fora da lista cortada pode estar aberta"
open_issues[:] = [kept]
C.SYNC_LIMIT = limit
b.cards = [c for c in b.cards if not c.gh or c.gh.number != 99]
bad = path.with_name("outro.json")                    # quadro estragado: fica uma copia
bad.write_text("{quebrado", encoding="utf-8")
assert C.Board(bad, gh=fake_gh).cards == [] and list(path.parent.glob("outro.estragado-*.json"))

b.close_issue(next(c for c in b.cards if c.gh.number == 7))
assert calls[-1][:3] == ["issue", "close", "7"] and "-R" in calls[-1]

local = b.add("Escrever o README", tags=["docs"])
b.create_issue(local, "Eu/ArasakaGigs")
assert local.gh.number == 12 and local.gh.repo == "Eu/ArasakaGigs"

b2 = C.Board(path, gh=fake_gh)                        # salvo em disco
assert len(b2.cards) == 3 and b2.settings["owner"] == "Eu"
assert [c.title for c in b2.column("done")] == ["Crash ao exportar"]
assert b2.column("todo", q="readme")[0].title == "Escrever o README"
assert b2.repos_in_board() == ["Eu/ArasakaGigs", "Eu/ArasakaHolo", "Eu/ArasakaZorin"]

b2.settings["repos"] = ["Eu/ArasakaZorin"]           # filtro por repositorio
open_issues.append({"number": 9, "title": "Outro repo", "repository": {"nameWithOwner": "Eu/Outro"}, "url": "u", "labels": []})
assert b2.sync()["new"] == 0
print("OK: sincronizar, não duplicar, fechadas vão para Feito, fechar e criar issue, salvar, busca e filtro")
