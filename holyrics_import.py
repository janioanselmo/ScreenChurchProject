"""Songs from Holyrics, through its own API Server (GetSongs).

Holyrics keeps its database encrypted; the program itself hands the songs over when
the user turns the API Server on and creates a token. Nothing is written there.
https://github.com/holyrics/API-Server
"""

from __future__ import annotations

import json
import re
import urllib.parse

from PyQt5.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QVBoxLayout

DEFAULT_ADDRESS = "127.0.0.1:8091"
FIELDS = "title,artist,author,note,copyright,key,bpm,slides,order,archived"


def request_url(address: str, token: str) -> str:
    address = re.sub(r"^https?://", "", address.strip()).strip("/") or DEFAULT_ADDRESS
    if ":" not in address:
        address += ":8091"
    return f"http://{address}/api/GetSongs?" + urllib.parse.urlencode({"token": token.strip()})


def request_body() -> bytes:
    return json.dumps({"fields": FIELDS}).encode("utf-8")


def _slide_texts(song: dict) -> list:
    slides = [slide.get("text") if isinstance(slide, dict) else slide for slide in song.get("slides") or []]
    # A blank line would split the slide in two.
    slides = [re.sub(r"\n\s*\n+", "\n", str(text or "").replace("\r\n", "\n")).strip() for text in slides]
    order = [int(number) for number in re.findall(r"\d+", str(song.get("order") or ""))]
    if order and all(1 <= number <= len(slides) for number in order):
        slides = [slides[number - 1] for number in order]
    return [text for text in slides if text]


def songs_from_answer(raw: bytes) -> list:
    """Songs in the ScreenChurch format. Raises ValueError when Holyrics refuses."""
    try:
        answer = json.loads(raw.decode("utf-8"))
    except ValueError as error:
        raise ValueError("A resposta não veio do Holyrics. Confira o endereço.") from error
    if not isinstance(answer, dict) or answer.get("status") != "ok":
        detail = answer.get("error") if isinstance(answer, dict) else ""
        raise ValueError(f"O Holyrics recusou o pedido. Confira o token e a permissão GetSongs. {detail or ''}".strip())
    songs = []
    for item in answer.get("data") or []:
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
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Importar músicas do Holyrics")
        layout = QVBoxLayout(self)
        help_label = QLabel(
            "1. Abra o Holyrics neste computador.\n"
            "2. No menu Arquivo → Configurações → API Server, ligue o servidor.\n"
            "3. Em \"gerenciar permissões\", crie um token com a permissão GetSongs e cole abaixo.\n\n"
            "As músicas já cadastradas aqui não são alteradas, e nada muda no Holyrics."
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
