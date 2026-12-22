"""Exercise the transport only with in-memory HTTP responses."""
import json
import logging
from unittest.mock import Mock

import pytest

from centauri_bot import app, backend, telegram_api


class OfflineTransport(telegram_api.TelegramAPI):
    def __init__(self, answers):
        super().__init__("unused")
        self.answers = iter(answers)
        self.requests = []

    def _conn(self, reset=False, timeout=None):
        conn = Mock()

        def request(method, path, body, headers):
            self.requests.append((path.split("/")[-1], body, reset, timeout))
            result = next(self.answers)
            if isinstance(result, Exception):
                raise result
            conn.getresponse.return_value.read.return_value = json.dumps(result).encode()

        conn.request = request
        return conn


OK = {"ok": True, "result": {"message_id": 7}}


def test_upload_retries_and_file_id_reuse(monkeypatch, caplog):
    sleep = Mock()
    monkeypatch.setattr(telegram_api.time, "sleep", sleep)
    caplog.set_level(logging.INFO)
    api = OfflineTransport([TimeoutError(), {"parameters": {"retry_after": 35}}, OK, OK, OK])
    assert api.send_message(1, "map", photo=b"pixels") == OK
    sleep.assert_called_once_with(35)
    assert [r[2:] for r in api.requests] == [(False, 20), (True, 20), (True, 20)]
    assert b'filename=' in api.requests[0][1]
    assert "delivered in" in caplog.text and "retrying" in caplog.text
    api.send_message(1, "map", photo="stored")
    api.edit_message(1, 7, "map", photo="stored")
    assert api.requests[-2][0] == "sendPhoto"
    assert json.loads(api.requests[-2][1])["photo"] == "stored"
    assert api.requests[-1][0] == "editMessageMedia"
    assert json.loads(api.requests[-1][1])["media"]["media"] == "stored"


def test_reopen_idle_connection(monkeypatch):
    api = OfflineTransport([])
    factory = Mock(side_effect=[Mock(), Mock()])
    monkeypatch.setattr(telegram_api.http.client, "HTTPSConnection", factory)
    monkeypatch.setattr(telegram_api.ssl, "create_default_context", Mock())
    monkeypatch.setattr(telegram_api.time, "monotonic", lambda: 20)
    connect = telegram_api.TelegramAPI._conn
    first = connect(api)
    api._tls.last_used = 10
    assert connect(api, timeout=20) is first
    first.sock.settimeout.assert_called_once_with(20)
    api._tls.last_used = 9
    assert connect(api) is not first
    first.close.assert_called_once()


@pytest.mark.parametrize("hint,error,methods", [
    (False, "there is no text in the message to edit", ["editMessageText", "editMessageCaption"]),
    (True, "there is no caption in the message to edit", ["editMessageCaption", "editMessageText"]),
])
def test_edit_learns_message_type_without_warnings(hint, error, methods, caplog):
    api = OfflineTransport([{"ok": False, "description": error}, OK, OK])
    for _ in range(2):
        assert api.edit_message(1, 7, "status", is_photo=hint) == OK
    assert [r[0] for r in api.requests] == methods + methods[-1:]
    assert not caplog.records


def test_mesh_cache_and_largest_photo(bot):
    mesh = {"points": [[0, 1], [2, 3]]}
    png, key = bot.cached_mesh_photo(mesh)
    assert png.startswith(b"\x89PNG")
    assert bot.cached_mesh_photo(mesh)[0] is png
    bot.remember_photo_file_id(key, {"photo": [
        {"file_id": "big", "width": 40, "height": 30},
        {"file_id": "small", "width": 10, "height": 10}]})
    assert bot.cached_mesh_photo(mesh) == ("big", key)
    mesh["points"][0][0] = 1
    assert bot.cached_mesh_photo(mesh)[1] != key
    for invalid in ({}, {"points": None}, {"points": [[1], []]}):
        with pytest.raises((KeyError, TypeError, ValueError)):
            bot.cached_mesh_photo(invalid)


def test_prerender_when_parts_change(bot, monkeypatch):
    bot.backend_name = backend.MOONRAKER
    bot.action_allowed = lambda action: True
    state = {"Filename": "test.gcode", "Objects": ["a", "b"], "PrintState": "printing"}
    status = {"PrintInfo": {"Filename": state["Filename"], "Status": 13}, "ExcludeObject": state}
    bot.exclude_objects = lambda: (True, state)
    draw = Mock(return_value=b"png")
    monkeypatch.setattr(app.objectmap, "render", draw)
    thread = Mock()
    monkeypatch.setattr(app.threading, "Thread", thread)
    bot._maybe_prerender_objects(status)
    bot._maybe_prerender_objects(status)
    thread.return_value.start.assert_called_once()
    draw.assert_not_called()
    thread.call_args.kwargs["target"]()
    png, key = bot.cached_objects_photo(state)
    assert png == b"png"
    bot.remember_photo_file_id(key, {"result": {"photo": [{"file_id": "stored"}]}})
    assert bot.cached_objects_photo(state)[0] == "stored"
    state["CurrentObject"] = "b"
    bot._maybe_prerender_objects(status)
    assert thread.call_count == draw.call_count == 1
    for field, value in [("ExcludedObjects", ["a"]), ("Objects", ["a", "b", "c"])]:
        state[field] = value
        bot._maybe_prerender_objects(status)
        thread.call_args.kwargs["target"]()
        assert bot.cached_objects_photo(state)[0] == b"png"
    assert thread.call_count == draw.call_count == 3
