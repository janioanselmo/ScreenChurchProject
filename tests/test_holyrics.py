"""Songs from the API Server of Holyrics, answered by a local fake server."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import background_tasks
import holyrics_import


def item(title, *slides, **extra):
    return {"title": title, "slides": [{"text": text} for text in slides], **extra}


@pytest.fixture
def server():
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.server.requests.append((self.path, body))
            good = self.path in ("/api/GetSongs?token=abc", "/api/GetThemes?token=abc")
            data = self.server.themes if "GetThemes" in self.path else self.server.songs
            answer = {"status": "ok", "data": data} if good else {"status": "error", "error": "invalid token"}
            raw = json.dumps(answer).encode("utf-8")
            self.send_response(200)
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *_args):
            pass

    http = HTTPServer(("127.0.0.1", 0), Handler)
    http.songs, http.themes, http.requests = [], [], []
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield http
    http.shutdown()
    http.server_close()


def run(window, monkeypatch, server, tokens):
    """Presses Importar once for each token, then Cancelar."""
    tokens = list(tokens)

    def accept(dialog):
        if not tokens:
            return dialog.Rejected
        dialog.address_edit.setText(f"127.0.0.1:{server.server_port}")
        dialog.token_edit.setText(tokens.pop(0))
        return dialog.Accepted

    monkeypatch.setattr(holyrics_import, "_last", dict(holyrics_import._last))
    monkeypatch.setattr(holyrics_import.HolyricsDialog, "exec_", accept)
    window.import_songs_holyrics()


def test_songs_come_with_order_and_data(window, monkeypatch, server, boxes):
    server.songs = [
        item("Um", "verso", "refrão\n\nfim", order="1,2,1", artist="Ana", author="Beto", key="G", bpm=72.0, note="n"),
        item("Arquivada", "x", archived=True),
        item("Sem letra"),
    ]
    run(window, monkeypatch, server, ["abc"])
    song = next(s for s in window.songs if s["title"] == "Um")
    assert song["lyrics"] == "verso\n\nrefrão\nfim\n\nverso"
    assert (song["artist"], song["author"], song["key"], song["bpm"], song["notes"]) == ("Ana", "Beto", "G", "72", "n")
    assert len(song["sections"]) == 4
    assert {"Arquivada", "Sem letra"}.isdisjoint(s["title"] for s in window.songs)
    assert "importadas: 1" in boxes[-1][1]


def test_registered_song_is_kept_and_second_import_adds_nothing(window, monkeypatch, server, boxes):
    window.upsert_imported_songs([{"title": "Um", "lyrics": "minha versão"}])
    server.songs = [item("Um", "outra"), item("Dois", "a", artist="Ana"), item("Dois", "b", artist="Beto")]
    run(window, monkeypatch, server, ["abc"])
    before = sorted((s["title"], s["lyrics"]) for s in window.songs)
    assert ("Um", "minha versão") in before and ("Dois", "a") in before and ("Dois (Beto)", "b") in before
    run(window, monkeypatch, server, ["abc"])
    assert sorted((s["title"], s["lyrics"]) for s in window.songs) == before
    assert "importadas: 0" in boxes[-1][1] and "alteração: 3" in boxes[-1][1]
    assert not [text for kind, text in boxes if kind == "question"]


def test_wrong_token_warns_and_lets_try_again(window, monkeypatch, server, boxes):
    server.songs = [item("Um", "a")]
    run(window, monkeypatch, server, ["errado", "", "abc"])
    assert [kind for kind, _ in boxes] == ["warning", "information", "information"]
    assert "GetSongs" in boxes[0][1]
    assert any(s["title"] == "Um" for s in window.songs)


def test_token_is_not_written_to_the_log(window, monkeypatch, server, boxes):
    logged = []
    monkeypatch.setattr(background_tasks, "log_warning", logged.append)
    server.shutdown()
    server.server_close()
    run(window, monkeypatch, server, ["segredo"])
    assert boxes[-1][0] == "warning"
    assert logged and "segredo" not in "".join(logged)


@pytest.mark.parametrize("typed", ["127.0.0.1", "http://127.0.0.1:8091/", ""])
def test_address_accepts_what_people_type(typed):
    assert holyrics_import.request_url(typed, " a b ") == "http://127.0.0.1:8091/api/GetSongs?token=a+b"


def test_themes_come_together_and_only_once(window, monkeypatch, server, boxes):
    server.songs = [item("Um", "a")]
    server.themes = [{"name": "Natal", "font": {"color": "FF0000"}}, {"name": "Padrão"}, {"name": ""}, None]
    run(window, monkeypatch, server, ["abc"])
    assert window.themes.theme("Natal")["color"] == "#ff0000" and "Padrão (Holyrics)" in window.themes.names()
    assert "Temas importados: 2" in boxes[-1][1]
    window.themes.own["Natal"]["color"] = "#00ff00"
    run(window, monkeypatch, server, ["abc"])
    assert window.themes.theme("Natal")["color"] == "#00ff00" and "Temas importados: 0" in boxes[-1][1]
