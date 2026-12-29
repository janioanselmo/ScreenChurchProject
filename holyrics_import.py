"""Songs and themes from Holyrics, through its own API Server (GetSongs, GetThemes).

Holyrics keeps its database encrypted; the program itself hands the songs over when
the user turns the API Server on and creates a token. Nothing is written there.
https://github.com/holyrics/API-Server
"""

from __future__ import annotations

import json
import re
import urllib.parse

from PyQt5.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QMessageBox, QVBoxLayout

DEFAULT_ADDRESS = "127.0.0.1:8091"
FIELDS = "title,artist,author,note,copyright,key,bpm,slides,order,archived"


def request_url(address: str, token: str, action: str = "GetSongs") -> str:
    address = re.sub(r"^https?://", "", address.strip()).strip("/") or DEFAULT_ADDRESS
    if ":" not in address:
        address += ":8091"
    return f"http://{address}/api/{action}?" + urllib.parse.urlencode({"token": token.strip()})


def _slide_texts(song: dict) -> list:
    slides = [slide.get("text") if isinstance(slide, dict) else slide for slide in song.get("slides") or []]
    # A blank line would split the slide in two.
    slides = [re.sub(r"\n\s*\n+", "\n", str(text or "").replace("\r\n", "\n")).strip() for text in slides]
    order = [int(number) for number in re.findall(r"\d+", str(song.get("order") or ""))]
    if order and all(1 <= number <= len(slides) for number in order):
        slides = [slides[number - 1] for number in order]
    return [text for text in slides if text]


def answer_data(raw: bytes, action: str = "GetSongs") -> list:
    """List sent by Holyrics. Raises ValueError when it refuses."""
    try:
        answer = json.loads(raw.decode("utf-8"))
    except ValueError as error:
        raise ValueError("A resposta não veio do Holyrics. Confira o endereço.") from error
    if not isinstance(answer, dict) or answer.get("status") != "ok":
        detail = answer.get("error") if isinstance(answer, dict) else ""
        raise ValueError(f"O Holyrics recusou o pedido. Confira o token e a permissão {action}. {detail or ''}".strip())
    return answer.get("data") or []


def songs_from_answer(raw: bytes) -> list:
    return songs_from_items(answer_data(raw))


def songs_from_items(items: list) -> list:
    """Songs in the ScreenChurch format."""
    songs = []
    for item in items:
        title = str(item.get("title") or "").strip()
        texts = _slide_texts(item)
        if not title or not texts or item.get("archived"):
            continue
        bpm = item.get("bpm") or ""
        songs.append({
            "title": title,
            "artist": item.get("artist") or "",
            "author": item.get("author") or "",
            "notes": item.get("note") or "",
            "copyright": item.get("copyright") or "",
            "key": item.get("key") or "",
            "bpm": f"{bpm:g}" if isinstance(bpm, (int, float)) else bpm,
            "lyrics": "\n\n".join(texts),
        })
    return songs


def only_new(songs: list, known_titles) -> tuple:
    """(new songs, how many already existed). Nothing registered is replaced.

    Another song with the same title gets the artist in the title.
    """
    known = {title.strip().lower() for title in known_titles}
    taken, new, existing = set(), [], 0
    for song in songs:
        title = song["title"]
        if title.lower() in taken and song["artist"]:
            title = f"{title} ({song['artist']})"
        number = 2
        base = title
        while title.lower() in taken:
            title = f"{base} ({number})"
            number += 1
        taken.add(title.lower())
        if title.lower() in known:
            existing += 1
        else:
            new.append({**song, "title": title})
    return new, existing


class HolyricsDialog(QDialog):
    def __init__(self, parent=None, action="GetSongs", what="as músicas"):
        super().__init__(parent)
        self.setWindowTitle(f"Importar {what} do Holyrics")
        layout = QVBoxLayout(self)
        help_label = QLabel(
            "1. Abra o Holyrics neste computador.\n"
            "2. No menu Arquivo → Configurações → API Server, ligue o servidor.\n"
            "3. Em \"gerenciar permissões\", crie um token com as permissões GetSongs e GetThemes e cole abaixo.\n\n"
            "O que já está cadastrado aqui não é alterado, e nada muda no Holyrics."
        )
        help_label.setWordWrap(True)
        layout.addWidget(help_label)
        form = QFormLayout()
        self.token_edit = QLineEdit()
        self.address_edit = QLineEdit(DEFAULT_ADDRESS)
        form.addRow("Token:", self.token_edit)
        form.addRow("Endereço:", self.address_edit)
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Importar")
        buttons.button(QDialogButtonBox.Cancel).setText("Cancelar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.token_edit.setFocus()


_last = {"token": "", "address": DEFAULT_ADDRESS}  # until the program closes; never saved


def _fetch(parent, action, body, what):
    from background_tasks import fetch_url_in_background

    raw, _charset = fetch_url_in_background(
        parent,
        request_url(_last["address"], _last["token"], action),
        headers={"Content-Type": "application/json"},
        timeout=60,
        title="Holyrics",
        label=f"Lendo {what} do Holyrics…",
        data=json.dumps(body).encode("utf-8"),
    )
    return raw


def with_the_same_token(parent, action, body, what):
    """The list of ``action`` with the token just used; empty if it does not allow it."""
    try:
        raw = _fetch(parent, action, body, what)
        return answer_data(raw, action) if raw is not None else []
    except ValueError:
        return []


def ask_holyrics(parent, action, body, what):
    """Ask for the token and bring the list of ``action``; None when cancelled."""

    dialog = HolyricsDialog(parent, action, what)
    dialog.token_edit.setText(_last["token"])
    dialog.address_edit.setText(_last["address"])
    while dialog.exec_() == QDialog.Accepted:
        if not dialog.token_edit.text().strip():
            QMessageBox.information(parent, "Holyrics", "Cole o token criado no Holyrics.")
            continue
        _last.update(token=dialog.token_edit.text().strip(), address=dialog.address_edit.text())
        raw = _fetch(parent, action, body, what)
        try:
            if raw is None:
                raise ValueError(
                    f"Não foi possível ler {what}. Confira se o Holyrics está aberto, se o API Server está "
                    "ligado e se o token e o endereço estão certos."
                )
            return answer_data(raw, action)
        except ValueError as error:
            QMessageBox.warning(parent, "Holyrics", str(error))
    return None
