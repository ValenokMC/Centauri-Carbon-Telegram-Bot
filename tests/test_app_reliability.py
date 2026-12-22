import json
import logging
from unittest.mock import Mock

from centauri_bot import app, moonraker


def test_night_uses_schedule_offset(bot):
    bot.clock_control.now = 20 * 3600
    bot.cfg.update(night_from=22, night_to=8, schedule_utc_offset="+03:00")
    assert bot.is_night()
    bot.cfg["schedule_utc_offset"] = "+00:00"
    assert not bot.is_night()


def test_offline_logging_backoff_and_processing_failure(bot, caplog):
    caplog.set_level(logging.INFO)
    bot.cfg["moonraker_poll_sec"] = 2
    bot.moonraker = Mock()
    bot.moonraker.status.side_effect = [
        moonraker.MoonrakerOffline("no route"), moonraker.MoonrakerError("no route"),
        moonraker.MoonrakerOffline("no route"), moonraker.MoonrakerOffline("no route"),
        {"PrintInfo": {"Status": 9}}, {"PrintInfo": {"Status": 9}}]
    bot._handle_status = Mock(side_effect=moonraker.MoonrakerError("render"))
    bot.show_connection_lost = Mock(side_effect=ValueError("notice"))
    bot.show_connection_restored = Mock(side_effect=ValueError("notice"))
    bot._watch_macro = Mock()
    bot._watch_prompt = Mock()
    waits = []
    jumps = iter([2, 30, 870, 10, 2, 2])

    def advance(delay):
        waits.append(delay)
        bot.clock_control.now += next(jumps)
        if len(waits) == 6:
            bot.stopping.set()

    bot.stopping.wait = advance
    bot._moonraker_printer_loop()
    assert waits == [2, 2, 10, 10, 2, 2]
    assert caplog.text.count("no route") == 1
    assert caplog.text.count("3 failed attempts") == 1
    assert bot.online and bot.offline_since is None
    assert bot._watch_prompt.call_count == 2
    bot.show_connection_lost.assert_called_once()
    bot.show_connection_restored.assert_called_once()


def test_camera_runs_in_background_without_overlap_and_backs_off(bot, monkeypatch):
    bot.cfg["send_photo"] = True
    bot.grab = Mock(side_effect=[None, RuntimeError(), b"late"])
    thread = Mock()
    monkeypatch.setattr(app.threading, "Thread", thread)

    def finish():
        kwargs = thread.call_args.kwargs
        kwargs["target"](*kwargs["args"])

    for attempt in range(1, 3):
        bot.capture_print_frame(99)
        bot.capture_print_frame(99)
        assert thread.return_value.start.call_count == attempt
        assert bot.grab.call_count == attempt - 1
        finish()
        bot.clock_control.now += 59
        bot.capture_print_frame(99)
        assert thread.call_count == attempt
        bot.clock_control.now += 1
    bot.capture_print_frame(99)
    bot._take_print_frame()
    finish()
    assert bot.grab.call_count == 3
    assert bot.print_frame is None


def test_sdcp_pending_age_and_size_limit(bot):
    def receive(rid):
        bot._handle_printer_message(json.dumps({
            "Topic": "/response/test", "Data": {"RequestID": rid, "Data": {"Ack": 0}}}), None)

    for number in range(150):
        receive(str(number))
    assert len(bot.pending) == 128 and "0" not in bot.pending
    bot.clock_control.now += 31
    receive("latest")
    assert list(bot.pending) == ["latest"]
