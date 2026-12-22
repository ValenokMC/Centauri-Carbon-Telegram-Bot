# -*- coding: utf-8 -*-
"""Phone-sized keyboards, safe status HTML, and picture-cache integration."""
import pytest

from centauri_bot import backend, handlers, moonraker, storage, ui
from centauri_bot.telegram_api import TelegramAPI

from conftest import status


OWNER = "555000111"


def labels(rows):
    return [[button["text"] for button in row] for row in rows]


def callbacks(rows):
    return [button["callback_data"] for row in rows for button in row]


def cosmos_status(code=0, filename="", **kwargs):
    payload = status(code, filename, **kwargs)
    payload["Moonraker"] = {"PrintState": "printing" if filename else "standby"}
    return payload


def test_status_escapes_dynamic_html_and_shows_progress_once():
    payload = status(13, "A <b>&B.gcode", progress=42)
    text = ui.render(payload, True, "Printer <One> & Co")

    assert "Printer &lt;One&gt; &amp; Co" in text
    assert "A &lt;b&gt;&amp;B.gcode" in text
    assert "A <b>&B.gcode" not in text
    assert text.count("42%") == 1

    finished = ui.done_text({"Filename": "A <b>&B.gcode", "CurrentTicks": 60})
    assert "A &lt;b&gt;&amp;B.gcode" in finished
    stopped = ui.cancelled_text({"Filename": "A <b>&B.gcode"}, 42)
    assert "A &lt;b&gt;&amp;B.gcode" in stopped


@pytest.mark.parametrize("code", [13, 5, 6])
def test_unknown_time_left_is_not_reported_as_one_minute(code):
    payload = status(code, "demo.gcode", progress=0, ticks=0, total_ticks=0)
    text = ui.render(payload, True, "Demo")

    assert "ещё уточняется" in text
    assert "ещё 1 мин" not in text


def test_preparing_flag_names_heating_and_marks_time_left():
    payload = status(13, "demo.gcode", progress=0, ticks=0, total_ticks=3600)
    payload["PrintInfo"]["Preparing"] = True
    text = ui.render(payload, True, "Demo")

    assert "Прогрев" in text
    assert "печатает" not in text
    assert "ещё 1 ч (+прогрев)" in text


def test_layer_zero_with_rising_targets_is_heating():
    payload = status(13, "demo.gcode", progress=0, layer=0, ticks=0, total_ticks=0,
                     TempOfNozzle=28, TempTargetNozzle=140,
                     TempOfHotbed=27, TempTargetHotbed=80)
    text = ui.render(payload, True, "Demo")

    assert "Прогрев" in text
    assert "сопло 28→140°" in text
    assert "стол 27→80°" in text
    assert "уточняется (+прогрев)" in text


@pytest.mark.parametrize("code,raw,russian", [
    (13, "printing", "Печатает"),
    (6, "paused", "Пауза"),
    (0, "idle", "Ожидание"),
])
def test_english_state_names_are_localized(code, raw, russian):
    payload = status(code, "demo.gcode" if code else "")
    payload["PrintInfo"]["status_name"] = raw
    text = ui.render(payload, True, "Demo")

    icon = {13: "🖨", 6: "⏸", 0: "💤"}[code]
    assert text.splitlines()[0] == f"{icon} <b>Demo</b> · {russian}"


def test_printing_keyboard_has_four_compact_rows():
    rows = ui.kb_main(status(13, "demo.gcode", progress=50))

    assert labels(rows) == [
        ["🔄 Обновить", "ℹ️ Подробнее"],
        ["⏸ Пауза", "⏹ Стоп"],
        ["💡 Свет выкл", "⚡ Скорость"],
        ["🔥 Нагрев", "🧰 Ещё ▸"],
    ]
    assert all(len(row) <= 2 for row in rows)
    assert all(len(button["text"]) <= 16 for row in rows for button in row)


def test_idle_keyboard_keeps_files_heat_and_tools_close():
    rows = ui.kb_main(status(0))

    assert labels(rows) == [
        ["🔄 Обновить", "📂 Файлы"],
        ["💡 Свет выкл", "🔥 Нагрев"],
        ["🧰 Ещё ▸"],
    ]


def test_delayed_start_is_offered_only_when_available():
    moonraker = ui.kb_main(cosmos_status(), allowed={backend.FILES, backend.START})
    stock = ui.kb_main(status(0), allowed={backend.FILES, backend.START})

    assert "plan" in callbacks(moonraker)
    assert "plan" not in callbacks(stock)


def test_tools_menu_groups_full_width_buttons_in_pairs():
    allowed = backend.READ_ACTIONS | backend.SDCP_CONTROL_ACTIONS
    rows = ui.kb_tools(cosmos_status(), allowed=allowed,
                       maintenance=(True, True))

    assert labels(rows) == [
        ["🩺 Диагностика", "🌀 Вентиляторы"],
        ["🗺 Карта стола", "🧾 История"],
        ["🧩 Макросы", "📂 Файлы"],
        ["ℹ️ Подробнее"],
        ["🧰 Уже смазал"],
        ["ℹ️ О проекте", "⬅️ Назад"],
    ]
    assert all(len(row) <= 2 for row in rows)
    assert all(len(button["text"]) <= 16 for row in rows for button in row)


def test_stock_tools_hide_moonraker_only_actions():
    rows = ui.kb_tools(status(0))
    shown = callbacks(rows)

    for unavailable in ("diag", "mesh", "history", "macros"):
        assert unavailable not in shown
    assert "menu:fans" in shown
    assert "files" in shown


def test_tools_callback_uses_live_backend_permissions(bot):
    bot.cfg["backend"] = "moonraker"
    bot.backend_name = backend.MOONRAKER
    bot.status = cosmos_status()
    query = {"id": "cb-tools", "data": "menu:tools",
             "message": {"message_id": 42, "chat": {"id": OWNER}},
             "from": {"id": OWNER}}

    handlers.handle_callback(bot, query)

    keyboard = bot.api.edited[-1][3]
    assert "diag" in callbacks(keyboard)
    assert "mesh" in callbacks(keyboard)
    assert all(len(row) <= 2 for row in keyboard)


def test_backend_error_is_escaped_in_telegram_html(bot):
    bot.bed_mesh = lambda: (False, "bad <b>&error")

    handlers.show_mesh(bot, OWNER, mid=42)

    text = bot.api.edited[-1][2]
    assert "bad &lt;b&gt;&amp;error" in text
    assert "bad <b>&error" not in text


def test_mesh_uses_cached_picture_and_remembers_telegram_file_id(bot, monkeypatch):
    mesh = {"profile": "default", "points": [[0.0, 0.1], [0.2, 0.3]]}
    bot.bed_mesh = lambda: (True, mesh)
    bot.cached_mesh_photo = lambda result: (b"cached-png", "mesh-key")
    remembered = []
    bot.remember_photo_file_id = lambda key, resp: remembered.append((key, resp))
    monkeypatch.setattr(handlers.heightmap, "render",
                        lambda points: pytest.fail("uncached renderer was used"))
    storage.set_message_id(42)

    handlers.show_mesh(bot, OWNER, mid=42)

    assert bot.api.edited[-1][1] == 42
    assert len(remembered) == 1
    assert remembered[0][0] == "mesh-key"
    assert remembered[0][1]["ok"] is True


def test_mesh_new_photo_message_populates_cache(bot):
    mesh = {"profile": "default", "points": [[0.0, 0.1], [0.2, 0.3]]}
    bot.bed_mesh = lambda: (True, mesh)
    bot.cached_mesh_photo = lambda result: (b"cached-png", "mesh-key")
    remembered = []
    bot.remember_photo_file_id = lambda key, resp: remembered.append((key, resp))

    handlers.show_mesh(bot, OWNER, force_new=True)

    assert len(bot.api.sent) == 1
    assert bot.api.sent[0][3] is True
    assert remembered[0][0] == "mesh-key"
    assert remembered[0][1]["result"]["message_id"] == 1001


def test_objects_use_cached_picture_without_redrawing(bot, monkeypatch):
    names = ["ONE", "TWO"]
    state = {"Objects": names, "ExcludedObjects": [], "CurrentObject": "ONE",
             "PrintState": "printing", "Filename": "demo.gcode"}
    bot.exclude_objects = lambda: (True, state)
    bot.cached_objects_photo = lambda value: ("stored-photo", "objects-key")
    remembered = []
    bot.remember_photo_file_id = lambda key, resp: remembered.append((key, resp))
    monkeypatch.setattr(handlers.objectmap, "render",
                        lambda *args: pytest.fail("uncached renderer was used"))

    handlers.show_objects(bot, OWNER, mid=42)

    assert "Объекты текущей печати" in bot.api.edited[-1][2]
    assert remembered[0][0] == "objects-key"
    assert remembered[0][1]["ok"] is True


def test_shutdown_overrides_heating_and_stale_preparing_flag():
    payload = moonraker.normalize_status({
        "webhooks": {"state": "shutdown"},
        "print_stats": {"state": "printing", "filename": "demo.gcode",
                        "info": {"current_layer": 0}},
        "heater_bed": {"temperature": 20, "target": 60},
    })
    info = payload["PrintInfo"]
    assert info["Status"] == 77
    assert info["Preparing"] is False
    for flag in (False, True):
        info["Preparing"] = flag
        text = ui.render(payload, True, "Demo")
        assert "Аварийная остановка" in text.splitlines()[0]
        assert "прогрев" not in text.lower()


def test_object_map_marks_current_part_only_in_list():
    text = ui.objects_text({"Objects": ["A", "B"], "CurrentObject": "B",
                            "Shapes": {"B": []}})
    assert "▶️" in text and "рамк" not in text.lower()


@pytest.mark.parametrize("code,action", [(13, "ask:pause"), (6, "ask:resume")])
def test_controls_without_filename_and_schedule_in_tools(code, action):
    payload = cosmos_status(code)
    assert action in callbacks(ui.kb_main(payload))
    assert "plan" in callbacks(ui.kb_tools(payload))
    assert "plan" not in callbacks(ui.kb_tools(payload, can_schedule=False))
    assert "plan" not in callbacks(ui.kb_tools(status(code)))
    assert "details" in callbacks(ui.kb_tools(status(0)))


def test_help_filters_commands_and_buttons():
    stock, _ = ui.help_screen()
    full, _ = ui.help_screen(backend_name=backend.MOONRAKER, can_schedule=True)
    limited, _ = ui.help_screen(allowed={backend.HISTORY}, backend_name=backend.MOONRAKER)
    for token in ("/diag", "/mesh", "/history", "/macros", "/plan", "диагностика",
                  "карта стола", "история", "макросы", "вентиляторы"):
        assert token not in stock
        assert token in full
        assert (token in limited) == (token in ("/history", "история"))


@pytest.mark.parametrize("method", ["send_message", "edit_message"])
@pytest.mark.parametrize("outcome", ["success", "failure", "not modified"])
def test_rejected_photo_id_retries_once(bot, monkeypatch, method, outcome):
    mesh = {"profile": "default", "points": [[0.0, 0.1], [0.2, 0.3]]}
    bot.bed_mesh = lambda: (True, mesh)
    monkeypatch.setattr(handlers.heightmap, "render", lambda points: b"png")
    png, key = bot.cached_mesh_photo(mesh)
    bot.remember_photo_file_id(key, {"photo": [{"file_id": "old"}]})
    attempts = []

    def deliver(*args, photo, **kwargs):
        attempts.append(photo)
        if isinstance(photo, str) or outcome != "success":
            return {"ok": False, "description": outcome}
        return {"ok": True, "result": {"message_id": 42, "photo": [{"file_id": "new"}]}}

    monkeypatch.setattr(bot.api, method, deliver)
    handlers.show_mesh(bot, OWNER, mid=42, force_new=method == "send_message")
    assert attempts == (["old"] if outcome == "not modified" else ["old", png])
    assert not bot.api.sent and not bot.api.edited
    assert bot.cached_mesh_photo(mesh)[0] == {
        "success": "new", "failure": png, "not modified": "old"}[outcome]


@pytest.mark.parametrize("wrap", [bytearray, memoryview])
def test_png_attachment_accepts_bytes_like_objects(wrap):
    photo = wrap(b"\x89PNG\r\n\x1a\n")
    assert TelegramAPI._attachment(photo) == ("map.png", photo, "image/png")
