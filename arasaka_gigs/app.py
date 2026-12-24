"""
Afazeres: interface (PySide6 / Qt 6).
"""
from __future__ import annotations

import sys
import threading
import time

from PySide6.QtCore import QObject, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QFormLayout, QFrame,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
                               QPlainTextEdit, QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from . import core, fx
from .core import APP_NAME, COLUMNS, VERSION, Board, Card
from .kit import Header, Page, SidebarBrand, button, label, load_fonts, qss, stylesheet, toast_style

EXTRA_QSS = qss("""
QListWidget#col { background: #0c2630; border: 1px solid #1d4753; }
QListWidget#col::item { background: #163a46; border: 1px solid #295864; margin: 4px 6px; padding: 10px; }
QListWidget#col::item:selected { border: 1px solid @accent; background: @accent-soft; }
""")


class Worker(QObject):
    done = Signal(object)

    def run(self, fn, *args):
        def go():
            try:
                r = fn(*args)
            except Exception as e:  # noqa: BLE001
                r = e
            try:
                self.done.emit(r)
            except RuntimeError:
                pass
        threading.Thread(target=go, daemon=True).start()


class Column(QListWidget):
    """Coluna do quadro: aceita cards arrastados de qualquer coluna."""
    moved = Signal(str, str)         # card id, coluna nova

    def __init__(self, key: str):
        super().__init__()
        self.key = key
        self.setObjectName("col")
        self.setDragDropMode(QAbstractItemView.DragDrop)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setWordWrap(True)
        self.setTextElideMode(Qt.ElideNone)
        self.setSpacing(2)

    def dropEvent(self, e):
        src = e.source()
        if isinstance(src, Column) and src.currentItem():
            cid = src.currentItem().data(Qt.UserRole)
            e.setDropAction(Qt.IgnoreAction)     # o quadro e redesenhado a partir dos dados
            e.accept()
            if src.key != self.key:
                self.moved.emit(cid, self.key)
        else:
            e.ignore()


class CardDialog(QDialog):
    def __init__(self, parent, card: Card | None, repos: list[str]):
        super().__init__(parent)
        self.setWindowTitle("Editar afazer" if card else "Novo afazer")
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 16, 24, 18)
        lay.addWidget(Header("Editar afazer" if card else "Novo afazer", card.gh.ref if card and card.gh else "Tarefa do quadro"))
        f = QFormLayout()
        self.title = QLineEdit(card.title if card else "")
        self.col = QComboBox()
        for k, t in COLUMNS.items():
            self.col.addItem(t, k)
        if card:
            self.col.setCurrentIndex(list(COLUMNS).index(card.column))
        self.tags = QLineEdit(", ".join(card.tags) if card else "")
        self.notes = QPlainTextEdit(card.notes if card else "")
        self.notes.setMinimumHeight(150)
        f.addRow("Título", self.title)
        f.addRow("Coluna", self.col)
        f.addRow("Etiquetas", self.tags)
        f.addRow("Notas", self.notes)
        self.repo = QComboBox()
        if not (card and card.gh):
            self.repo.addItem("(só no quadro, sem issue)", "")
            for r in repos:
                self.repo.addItem(f"criar issue em {r}", r)
            f.addRow("GitHub", self.repo)
        lay.addLayout(f)
        if card and card.gh:
            lay.addWidget(button(f"Abrir {card.gh.ref} no GitHub", None, lambda: QDesktopServices.openUrl(QUrl(card.gh.url))))
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button("Cancelar", None, self.reject))
        row.addWidget(button("Salvar", "primary", lambda: self.title.text().strip() and self.accept()))
        lay.addLayout(row)

    def values(self) -> dict:
        return {"title": self.title.text().strip(), "column": self.col.currentData(),
                "tags": [t.strip() for t in self.tags.text().split(",") if t.strip()], "notes": self.notes.toPlainText()}


class BoardPage(Page):
    def __init__(self, win):
        super().__init__(win, "Quadro", "Os seus afazeres e as issues abertas dos seus repositórios")
        top = QHBoxLayout()
        self.q = QLineEdit()
        self.q.setPlaceholderText("Buscar")
        self.q.textChanged.connect(self.refresh)
        top.addWidget(self.q, 1)
        self.repo = QComboBox()
        self.repo.currentIndexChanged.connect(self.refresh)
        top.addWidget(self.repo)
        top.addWidget(button("Novo afazer", "primary", self.new))
        self.sync_btn = button("Sincronizar", None, self.win.sync)
        top.addWidget(self.sync_btn)
        self.lay.addLayout(top)
        self.status = label("", "dim", 14)
        self.lay.addWidget(self.status)
        cols = QHBoxLayout()
        self.cols: dict[str, Column] = {}
        self.heads: dict[str, QLabel] = {}
        for key, title in COLUMNS.items():
            box = QVBoxLayout()
            h = label(title, bold=True)
            self.heads[key] = h
            box.addWidget(h)
            c = Column(key)
            c.setMinimumHeight(470)
            c.moved.connect(self.win.move)
            c.itemDoubleClicked.connect(lambda it: self.edit(it.data(Qt.UserRole)))
            self.cols[key] = c
            box.addWidget(c, 1)
            cols.addLayout(box, 1)
        self.lay.addLayout(cols, 1)
        self.lay.addWidget(label("Arraste os cards entre as colunas. Duplo clique edita. Mexer no quadro só muda o GitHub se você confirmar.", "dim", wrap=True))

    def refresh(self, *_):
        b = self.win.board
        cur = self.repo.currentData()
        repos = b.repos_in_board()
        if self.repo.count() != len(repos) + 1:
            self.repo.blockSignals(True)
            self.repo.clear()
            self.repo.addItem("Todos os repositórios", "")
            for r in repos:
                self.repo.addItem(r.split("/")[-1], r)
            i = self.repo.findData(cur)
            self.repo.setCurrentIndex(max(0, i))
            self.repo.blockSignals(False)
        for key, col in self.cols.items():
            col.clear()
            cards = b.column(key, self.q.text(), self.repo.currentData() or "")
            self.heads[key].setText(f"{COLUMNS[key]}   {len(cards)}")
            for c in cards:
                extra = []
                if c.gh:
                    extra.append(c.gh.ref + ("" if c.gh.state == "open" else " · fechada"))
                if c.tags:
                    extra.append(" ".join(f"#{t}" for t in c.tags[:4]))
                it = QListWidgetItem(c.title + ("\n" + "   ".join(extra) if extra else ""))
                it.setData(Qt.UserRole, c.id)
                it.setSizeHint(QSize(0, 78 if extra else 54))
                col.addItem(it)
        last = b.settings.get("last_sync")
        self.status.setText(f"Última sincronização: {time.strftime('%d/%m %H:%M', time.localtime(last))}" if last else "Ainda não sincronizado com o GitHub")

    def card(self, cid: str) -> Card | None:
        return next((c for c in self.win.board.cards if c.id == cid), None)

    def new(self):
        repos = self.win.repos_cache or self.win.board.repos_in_board()
        d = CardDialog(self, None, repos)
        if d.exec() != QDialog.Accepted:
            return
        c = self.win.board.add(**d.values())
        repo = d.repo.currentData()
        if repo:
            try:
                self.win.board.create_issue(c, repo)
                self.win.toast(f"Issue {c.gh.ref} criada")
            except Exception as e:  # noqa: BLE001
                self.win.alert("Criar issue", f"O afazer foi salvo, mas a issue não foi criada: {e}")
        self.refresh()

    def edit(self, cid: str):
        c = self.card(cid)
        if not c:
            return
        d = CardDialog(self, c, [])
        d.setResult(0)
        box = d.layout()
        delete = button("Excluir do quadro", "danger", lambda: d.done(2))
        box.insertWidget(box.count() - 1, delete)
        r = d.exec()
        if r == 2:
            if self.win.confirm("Excluir", f"Tirar \"{c.title}\" do quadro?" + (" A issue continua no GitHub." if c.gh else "")):
                self.win.board.delete(c)
        elif r == QDialog.Accepted:
            v = d.values()
            col = v.pop("column")
            self.win.board.edit(c, **v)
            if col != c.column:
                self.win.move(c.id, col)
                return
        self.refresh()


class SettingsPage(Page):
    def __init__(self, win):
        super().__init__(win, "Configurações", "De onde vêm as issues")
        f = QFormLayout()
        self.owner = QLineEdit()
        self.owner.setPlaceholderText("seu usuário do GitHub (automático)")
        self.owner.editingFinished.connect(lambda: self._set("owner", self.owner.text().strip()))
        f.addRow("Dono dos repositórios", self.owner)
        self.auto = QCheckBox("Sincronizar ao abrir")
        self.auto.toggled.connect(lambda v: self._set("sync_on_open", v))
        f.addRow("", self.auto)
        self.lay.addLayout(f)
        self.lay.addWidget(label("REPOSITORIOS (nenhum marcado = todos)", "muted", 14, True))
        self.box = QVBoxLayout()
        self.lay.addLayout(self.box)
        self.lay.addWidget(button("Carregar a lista do GitHub", None, self.load_repos))
        self.lay.addWidget(label("Usa o GitHub CLI (gh) com a sua conta. Para entrar: gh auth login", "dim", wrap=True))
        self.lay.addStretch()
        self.worker = Worker()
        self.worker.done.connect(self._repos)

    def refresh(self):
        s = self.win.board.settings
        self.owner.setText(s.get("owner", ""))
        self.auto.blockSignals(True)
        self.auto.setChecked(bool(s.get("sync_on_open", True)))
        self.auto.blockSignals(False)
        self._fill(self.win.repos_cache or sorted(set(s.get("repos") or [])))

    def _set(self, k, v):
        self.win.board.settings[k] = v
        self.win.board.save()

    def load_repos(self):
        self.worker.run(self.win.board.my_repos)

    def _repos(self, r):
        if isinstance(r, Exception):
            return self.win.alert("GitHub", str(r))
        self.win.repos_cache = r
        self._fill(r)

    def _fill(self, repos):
        while self.box.count():
            w = self.box.takeAt(0).widget()
            if w:
                w.deleteLater()
        sel = set(self.win.board.settings.get("repos") or [])
        for r in repos:
            cb = QCheckBox(r)
            cb.setChecked(r in sel)
            cb.toggled.connect(lambda on, rr=r: self._toggle(rr, on))
            self.box.addWidget(cb)

    def _toggle(self, repo, on):
        sel = [x for x in self.win.board.settings.get("repos") or [] if x != repo] + ([repo] if on else [])
        self._set("repos", sel)


class MainWindow(QMainWindow):
    def __init__(self, board: Board):
        super().__init__()
        self.board = board
        self.repos_cache: list[str] = []
        self.setWindowTitle(APP_NAME)
        self.resize(1240, 800)
        root = QWidget()
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(232)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 14)
        sl.setSpacing(2)
        sl.addWidget(SidebarBrand())
        sl.addSpacing(10)
        self.nav = QButtonGroup(self)
        self.stack = QStackedWidget()
        self.pages = {"board": BoardPage(self), "cfg": SettingsPage(self)}
        for i, (key, text) in enumerate([("board", "Quadro"), ("cfg", "Configurações")]):
            b = QPushButton(text)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            self.nav.addButton(b, i)
            sl.addWidget(b)
            self.stack.addWidget(self.pages[key])
        sl.addStretch()
        self.gh_lbl = label("GitHub" + (" " if core.shutil.which("gh") else " · sem o gh"), "muted" if core.shutil.which("gh") else "error", 14, True)
        self.gh_lbl.setContentsMargins(20, 0, 0, 0)
        sl.addWidget(self.gh_lbl)
        ver = label(f"Versão {VERSION}", "dim", 14)
        ver.setContentsMargins(20, 0, 0, 0)
        sl.addWidget(ver)
        h.addWidget(side)
        h.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self.toast_lbl = QLabel(self)
        self.toast_lbl.setStyleSheet(toast_style())
        self.toast_lbl.hide()
        self.worker = Worker()
        self.worker.done.connect(self._synced)
        self.go("board")

    def go(self, key: str):
        self.nav.button(list(self.pages).index(key)).setChecked(True)
        self.stack.setCurrentWidget(self.pages[key])
        self.pages[key].refresh()

    def sync(self):
        self.pages["board"].sync_btn.setEnabled(False)
        self.pages["board"].status.setText("Sincronizando com o GitHub...")
        self.worker.run(self.board.sync)

    def _synced(self, r):
        self.pages["board"].sync_btn.setEnabled(True)
        if isinstance(r, Exception):
            self.pages["board"].refresh()
            return self.toast(f"GitHub: {r}")
        self.toast(f"{r['total']} issue(s) aberta(s) · {r['new']} nova(s) · {r['closed']} fechada(s) no GitHub")
        self.pages["board"].refresh()

    def move(self, cid: str, col: str):
        c = next((x for x in self.board.cards if x.id == cid), None)
        if not c:
            return
        old = c.column
        self.board.move(c, col)
        if c.gh:
            try:
                if col == "done" and c.gh.state == "open" and self.confirm("Fechar a issue?", f"Fechar {c.gh.ref} no GitHub também?", yes="Fechar no GitHub", no="Só no quadro"):
                    self.board.close_issue(c)
                    self.toast(f"{c.gh.ref} fechada no GitHub")
                elif old == "done" and c.gh.state == "closed" and self.confirm("Reabrir a issue?", f"Reabrir {c.gh.ref} no GitHub?", yes="Reabrir", no="Só no quadro"):
                    self.board.reopen_issue(c)
                    self.toast(f"{c.gh.ref} reaberta")
            except Exception as e:  # noqa: BLE001
                self.alert("GitHub", str(e))
        self.pages["board"].refresh()

    def toast(self, text: str):
        self.toast_lbl.setText(text)
        self.toast_lbl.adjustSize()
        self.toast_lbl.move(self.width() - self.toast_lbl.width() - 24, 20)
        self.toast_lbl.raise_()
        self.toast_lbl.show()
        QTimer.singleShot(4000, self.toast_lbl.hide)

    def confirm(self, title: str, text: str, yes="Confirmar", no="Cancelar") -> bool:
        mb = QMessageBox(self)
        mb.setWindowTitle(title)
        mb.setText(text)
        y = mb.addButton(yes, QMessageBox.AcceptRole)
        y.setProperty("kind", "primary")
        mb.addButton(no, QMessageBox.RejectRole)
        mb.exec()
        return mb.clickedButton() is y

    def alert(self, title: str, text: str):
        mb = QMessageBox(self)
        mb.setWindowTitle(title)
        mb.setText(text)
        mb.addButton("OK", QMessageBox.AcceptRole).setProperty("kind", "primary")
        mb.exec()


def main(argv: list[str] | None = None):
    argv = list(sys.argv if argv is None else argv)
    QApplication.setApplicationName(core.APP_ID)
    QApplication.setApplicationDisplayName(APP_NAME)
    QApplication.setDesktopFileName(core.APP_ID)
    app = QApplication(argv)
    load_fonts()
    app.setStyleSheet(stylesheet() + EXTRA_QSS)
    app.setWindowIcon(QIcon(str(core.ASSETS / "arasaka-gigs.svg")))
    board = Board()
    win = MainWindow(board)
    shot = next((a.split("=", 1)[1] for a in argv if a.startswith("--screenshot=")), None)
    fx.install(win, name=APP_NAME, icon=core.ASSETS / "arasaka-gigs.svg", boot=not shot)
    win.show()
    if shot:
        path, _, page = shot.partition(",")
        if page:
            QTimer.singleShot(200, lambda: win.go(page))
        QTimer.singleShot(2600, lambda: (win.grab().save(path), app.quit()))
    elif board.settings.get("sync_on_open", True) and core.shutil.which("gh"):
        QTimer.singleShot(800, win.sync)
    return app.exec()
