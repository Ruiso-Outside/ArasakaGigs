"""
Tarefas: nucleo: quadro de tarefas (A fazer / Fazendo / Feito) com as issues do GitHub.

As issues abertas de todos os repositorios do dono entram com uma busca so (gh search issues). Mexer no quadro
nao muda nada no GitHub sozinho: fechar, reabrir ou criar uma issue sempre passa por uma pergunta na tela.
Usa o GitHub CLI (gh) com o login de quem usa o PC.
"""
from __future__ import annotations

import json
import os
import sys
import shutil
import subprocess
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

APP_ID = "arasaka-gigs"
APP_NAME = "Tarefas"
VERSION = "1.1.0"

HOME = Path.home()


def _config_home() -> Path:
    """Configuracoes: %APPDATA% no Windows, ~/.config (XDG) no Linux. Com a pasta pessoal trocada (testes), fica nela."""
    if sys.platform == "win32" and HOME == Path.home():
        return Path(os.environ.get("APPDATA") or HOME)
    return Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))


def _data_home() -> Path:
    """Dados: %LOCALAPPDATA% no Windows, ~/.local/share (XDG) no Linux."""
    if sys.platform == "win32" and HOME == Path.home():
        return Path(os.environ.get("LOCALAPPDATA") or HOME)
    return Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share"))


CONFIG_DIR = _config_home() / APP_ID
ASSETS = Path(__file__).resolve().parent / "assets"
SYNC_LIMIT = 1000    # maximo que a busca do GitHub devolve
COLUMNS = {"todo": "A fazer", "doing": "Fazendo", "done": "Feito"}


@dataclass
class Issue:
    repo: str          # dono/nome
    number: int
    url: str
    state: str = "open"

    @property
    def ref(self) -> str:
        return f"{self.repo.split('/')[-1]}#{self.number}"


@dataclass
class Card:
    title: str
    column: str = "todo"
    notes: str = ""
    tags: list[str] = field(default_factory=list)
    issue: dict | None = None            # Issue em dict (para salvar em JSON)
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    created: float = field(default_factory=time.time)
    updated: float = field(default_factory=time.time)

    @property
    def gh(self) -> Issue | None:
        return Issue(**self.issue) if self.issue else None

    def matches(self, q: str) -> bool:
        q = q.lower().strip()
        return not q or any(q in (x or "").lower() for x in (self.title, self.notes, " ".join(self.tags), self.gh.ref if self.gh else ""))


def run_gh(args: list[str], timeout: float = 60) -> str:
    """Roda o gh e devolve a saida; erro vira RuntimeError com a mensagem dele."""
    if not shutil.which("gh"):
        raise RuntimeError("o GitHub CLI (gh) não está instalado: " + ("winget install GitHub.cli" if sys.platform == "win32" else "sudo apt install gh"))
    r = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                       env={**os.environ, "GH_PROMPT_DISABLED": "1", "NO_COLOR": "1"})
    if r.returncode != 0:
        msg = (r.stderr or r.stdout).strip().splitlines()
        raise RuntimeError(msg[-1] if msg else f"gh terminou com código {r.returncode}")
    return r.stdout


class Board:
    def __init__(self, path: Path | None = None, gh=run_gh):
        self.path = path or CONFIG_DIR / "quadro.json"
        self.gh = gh
        self.cards: list[Card] = []
        self.settings = {"owner": "", "repos": [], "sync_on_open": True, "last_sync": 0}
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            self.cards = [Card(**c) for c in d.get("cards", [])]
            self.settings.update(d.get("settings", {}))
        except FileNotFoundError:
            pass
        except Exception:                   # arquivo estragado: guarda uma copia antes de comecar um quadro vazio
            try:
                shutil.copy2(self.path, self.path.with_name(f"{self.path.stem}.estragado-{int(time.time())}.json"))
            except OSError:
                pass

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"cards": [asdict(c) for c in self.cards], "settings": self.settings}, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    # ------------------------------------------------ quadro
    def column(self, col: str, q: str = "", repo: str = "") -> list[Card]:
        out = [c for c in self.cards if c.column == col and c.matches(q) and (not repo or (c.gh and c.gh.repo == repo))]
        return sorted(out, key=lambda c: -c.updated)

    def add(self, title: str, column: str = "todo", notes: str = "", tags=None, issue: Issue | None = None) -> Card:
        c = Card(title=title, column=column, notes=notes, tags=list(tags or []), issue=asdict(issue) if issue else None)
        self.cards.append(c)
        self.save()
        return c

    def move(self, card: Card, column: str):
        card.column, card.updated = column, time.time()
        self.save()

    def edit(self, card: Card, **changes):
        for k, v in changes.items():
            setattr(card, k, v)
        card.updated = time.time()
        self.save()

    def delete(self, card: Card):
        self.cards = [c for c in self.cards if c.id != card.id]
        self.save()

    def repos_in_board(self) -> list[str]:
        return sorted({c.gh.repo for c in self.cards if c.gh})

    # ------------------------------------------------ GitHub
    def owner(self) -> str:
        if not self.settings.get("owner"):
            self.settings["owner"] = self.gh(["api", "user", "--jq", ".login"]).strip()
            self.save()
        return self.settings["owner"]

    def sync(self) -> dict:
        """Puxa as issues abertas. Novas viram cards em A FAZER; as que fecharam no GitHub vao para FEITO."""
        owner = self.owner()
        raw = self.gh(["search", "issues", "--owner", owner, "--state", "open", "--limit", str(SYNC_LIMIT),
                       "--json", "number,title,repository,url,labels,body,updatedAt"])
        issues = json.loads(raw or "[]")
        only = set(self.settings.get("repos") or [])
        by_key = {(c.gh.repo, c.gh.number): c for c in self.cards if c.gh}
        seen, new, updated = set(), 0, 0
        for it in issues:
            repo = it["repository"].get("nameWithOwner") or f"{owner}/{it['repository'].get('name')}"
            if only and repo not in only:
                continue
            key = (repo, int(it["number"]))
            seen.add(key)
            labels = [lb.get("name", "") for lb in it.get("labels", [])]
            c = by_key.get(key)
            if c is None:
                self.cards.append(Card(title=it["title"], notes=(it.get("body") or "")[:4000], tags=labels,
                                       issue=asdict(Issue(repo, key[1], it["url"], "open"))))
                new += 1
            else:
                changed = c.title != it["title"] or c.issue.get("state") != "open"
                c.title, c.tags = it["title"], labels or c.tags
                c.issue["state"] = "open"
                if c.column == "done":          # reaberta no GitHub
                    c.column = "todo"
                    changed = True
                if changed:
                    c.updated = time.time()
                    updated += 1
        closed = 0
        full = len(issues) >= SYNC_LIMIT    # a lista veio cortada: quem nao apareceu pode estar aberta ainda
        for key, c in by_key.items():
            if not full and key not in seen and c.issue.get("state") == "open" and (not only or key[0] in only):
                c.issue["state"] = "closed"
                if c.column != "done":
                    c.column, c.updated = "done", time.time()
                closed += 1
        self.settings["last_sync"] = time.time()
        self.save()
        return {"new": new, "updated": updated, "closed": closed, "total": len(seen)}

    def close_issue(self, card: Card, comment: str = "Concluído (Tarefas)."):
        i = card.gh
        self.gh(["issue", "close", str(i.number), "-R", i.repo, "-c", comment])
        card.issue["state"] = "closed"
        self.save()

    def reopen_issue(self, card: Card):
        i = card.gh
        self.gh(["issue", "reopen", str(i.number), "-R", i.repo])
        card.issue["state"] = "open"
        self.save()

    def create_issue(self, card: Card, repo: str) -> Issue:
        url = self.gh(["issue", "create", "-R", repo, "-t", card.title, "-b", card.notes or "Criada pelo Tarefas."]).strip().splitlines()[-1]
        number = int(url.rstrip("/").split("/")[-1])
        card.issue = asdict(Issue(repo, number, url, "open"))
        card.updated = time.time()
        self.save()
        return card.gh

    def my_repos(self) -> list[str]:
        out = self.gh(["repo", "list", self.owner(), "--limit", "200", "--json", "nameWithOwner", "--jq", ".[].nameWithOwner"])
        return sorted(l.strip() for l in out.splitlines() if l.strip())
