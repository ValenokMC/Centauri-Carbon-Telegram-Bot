# -*- coding: utf-8 -*-
"""Telegram Bot API over a persistent HTTPS connection, standard library only.

The token appears in exactly one place — the request path — and never in a log
line, an exception message, or a printed URL. `TelegramError` carries the API
description, not the request.
"""
import http.client
import json
import logging
import ssl
import threading
import time
import urllib.parse
import uuid


log = logging.getLogger(__name__)

API_HOST = "api.telegram.org"
# The Bot API refuses to hand out anything larger.
MAX_DOWNLOAD_BYTES = 20_000_000


class TelegramError(Exception):
    """Telegram refused a call. Message is the API description, never the URL."""


class TelegramAPI:
    """One instance per bot token.

    A TLS handshake to Telegram costs several seconds; a call on an already
    open connection costs milliseconds. Each thread keeps its own connection,
    because a long-polling getUpdates holds one for tens of seconds at a time.
    """

    def __init__(self, token, timeout=60):
        self._token = token
        self._timeout = timeout
        self._tls = threading.local()
        self._message_types = {}
        self._types_lock = threading.Lock()

    # -- connection ------------------------------------------------------

    IDLE_RECONNECT_SEC = 10
    FILE_TIMEOUT_SEC = 20

    def _conn(self, reset=False, timeout=None):
        timeout = timeout or self._timeout
        if time.monotonic() - getattr(self._tls, "last_used", 0) > self.IDLE_RECONNECT_SEC:
            reset = True
        conn = getattr(self._tls, "conn", None)
        if reset and conn is not None:
            try:
                conn.close()
            except Exception:
                pass
            conn = None
        if conn is None:
            conn = http.client.HTTPSConnection(
                API_HOST, timeout=timeout, context=ssl.create_default_context())
            self._tls.conn = conn
        else:
            conn.timeout = timeout
            if conn.sock is not None:
                conn.sock.settimeout(timeout)
        return conn

    def close(self):
        conn = getattr(self._tls, "conn", None)
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
            self._tls.conn = None

    # -- raw call --------------------------------------------------------

    def call(self, method, params=None, files=None, timeout=30):
        """Invoke a Bot API method. files: {name: (filename, bytes)}.

        Returns the decoded response dict. Never raises for an API-level
        refusal — callers check ``ok`` — but logs the description.
        """
        path = "/bot%s/%s" % (self._token, method)
        params = {k: v for k, v in (params or {}).items() if v is not None}
        body, ctype = self._encode(params, files)
        headers = {"Content-Type": ctype, "Content-Length": str(len(body)),
                   "Connection": "keep-alive"}

        # Three attempts: the connection may have gone stale while the bot was
        # idle. Retry immediately on a fresh connection except for rate limits.
        started = time.monotonic()
        if files:
            timeout = self.FILE_TIMEOUT_SEC
        for attempt in (1, 2, 3):
            attempt_start = time.monotonic()
            try:
                conn = self._conn(reset=attempt > 1, timeout=timeout)
                conn.request("POST", path, body=body, headers=headers)
                raw = conn.getresponse().read()
                self._tls.last_used = time.monotonic()
                answer = json.loads(raw.decode("utf-8"))
                if answer.get("ok"):
                    if method in ("sendPhoto", "editMessageMedia"):
                        log.info("telegram %s delivered in %d ms (%d attempts)", method,
                                 (time.monotonic() - started) * 1000, attempt)
                    return answer
                wait = (answer.get("parameters") or {}).get("retry_after")
                if wait and attempt < 3:
                    delay = min(int(wait), 60)
                    log.info("telegram %s attempt %d rate limited after %d ms, retry in %d s",
                             method, attempt, (time.monotonic() - attempt_start) * 1000, delay)
                    time.sleep(delay)
                    continue
                description = str(answer.get("description"))
                expected = self._wrong_type(method, description) or "not modified" in description
                logger = log.debug if expected else log.warning
                logger("telegram refused %s: %s", method, description)
                return answer
            except Exception as e:
                logger = log.warning if attempt == 3 else log.info
                logger("telegram %s attempt %d failed after %d ms (%s)%s", method,
                       attempt, (time.monotonic() - attempt_start) * 1000,
                       type(e).__name__, ", retrying" if attempt < 3 else "")
                self.close()
        return {"ok": False}

    @staticmethod
    def _encode(params, files):
        if not files:
            return json.dumps(params, ensure_ascii=False).encode("utf-8"), "application/json"
        boundary = "--wb" + uuid.uuid4().hex
        body = b""
        for k, v in params.items():
            if not isinstance(v, str):
                v = json.dumps(v, ensure_ascii=False)
            body += ("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n"
                     % (boundary, k, v)).encode("utf-8")
        for k, attachment in files.items():
            if len(attachment) == 2:
                fname, blob = attachment
                mime = "image/jpeg"
            else:
                fname, blob, mime = attachment
            body += ("--%s\r\nContent-Disposition: form-data; name=\"%s\"; "
                     "filename=\"%s\"\r\nContent-Type: %s\r\n\r\n"
                     % (boundary, k, fname, mime)).encode("utf-8")
            body += blob + b"\r\n"
        body += ("--%s--\r\n" % boundary).encode("utf-8")
        return body, "multipart/form-data; boundary=" + boundary

    # -- convenience -----------------------------------------------------

    def get_me(self):
        """Identity check used by the setup wizard. Raises on refusal."""
        answer = self.call("getMe")
        if not answer.get("ok"):
            raise TelegramError(answer.get("description") or "Telegram did not answer")
        return answer["result"]

    def get_updates(self, offset=None, timeout=25, allowed=None):
        return self.call("getUpdates",
                         {"offset": offset, "timeout": timeout,
                          "allowed_updates": allowed},
                         timeout=timeout + 15)

    @staticmethod
    def _wrong_type(method, description):
        return ((method == "editMessageText" and "no text in the message" in description)
                or (method == "editMessageCaption" and "no caption" in description))

    def _remember_type(self, chat, mid, photo):
        if mid is not None:
            with self._types_lock:
                self._message_types[chat, mid] = bool(photo)
                if len(self._message_types) > 32:
                    del self._message_types[next(iter(self._message_types))]

    def send_message(self, chat, text, keyboard=None, photo=None):
        p = {"chat_id": chat, "parse_mode": "HTML"}
        if keyboard:
            p["reply_markup"] = {"inline_keyboard": keyboard}
        if photo:
            p["caption"] = text
            if isinstance(photo, str):
                p["photo"] = photo
                answer = self.call("sendPhoto", p)
            else:
                answer = self.call("sendPhoto", p, files={"photo": self._attachment(photo)})
        else:
            p["text"] = text
            p["disable_web_page_preview"] = True
            answer = self.call("sendMessage", p)
        if answer.get("ok"):
            self._remember_type(chat, answer["result"]["message_id"], photo)
        return answer

    @staticmethod
    def _attachment(photo):
        if bytes(photo).startswith(b"\x89PNG\r\n\x1a\n"):
            return ("map.png", photo, "image/png")
        return ("snap.jpg", photo)

    def edit_message(self, chat, message_id, text, keyboard=None,
                     photo=None, is_photo=False):
        """Edit in place. ``is_photo`` — the original carries a picture, so the
        text lives in its caption and editMessageText does not apply."""
        p = {"chat_id": chat, "message_id": message_id, "parse_mode": "HTML"}
        if keyboard:
            p["reply_markup"] = {"inline_keyboard": keyboard}
        if photo:
            reuse = isinstance(photo, str)
            p["media"] = {"type": "photo", "media": photo if reuse else "attach://photo",
                          "caption": text, "parse_mode": "HTML"}
            files = None if reuse else {"photo": self._attachment(photo)}
            answer = self.call("editMessageMedia", p, files=files)
            is_photo = True
        else:
            # A callback can belong to an older panel of a different type.
            with self._types_lock:
                is_photo = self._message_types.get((chat, message_id), is_photo)
            for attempt in range(2):
                method = "editMessageCaption" if is_photo else "editMessageText"
                field = "caption" if is_photo else "text"
                answer = self.call(method, dict(p, **{field: text}))
                if attempt or not self._wrong_type(method, str(answer.get("description"))):
                    break
                is_photo = not is_photo
        if answer.get("ok") or "not modified" in str(answer.get("description")):
            self._remember_type(chat, message_id, is_photo)
        return answer

    def delete_message(self, chat, message_id):
        return self.call("deleteMessage", {"chat_id": chat, "message_id": message_id})

    def answer_callback(self, callback_id, text=None):
        return self.call("answerCallbackQuery",
                         {"callback_query_id": callback_id,
                          "text": text[:190] if text else None})

    def set_my_commands(self, commands):
        return self.call("setMyCommands", {"commands": commands})

    # -- files -----------------------------------------------------------

    def get_file(self, file_id):
        """Where Telegram keeps a document the owner sent. Raises TelegramError."""
        answer = self.call("getFile", {"file_id": file_id})
        if not answer.get("ok"):
            raise TelegramError(answer.get("description") or "Telegram не отдал файл")
        return answer.get("result") or {}

    def download_file(self, file_path, max_bytes=MAX_DOWNLOAD_BYTES):
        """Fetch a file by the path getFile returned.

        Uses a connection of its own: the thread-local one may be in the middle
        of a long poll. The token is in the request path only, and a failure
        says what went wrong, never where.
        """
        file_path = str(file_path or "")
        if not file_path or ".." in file_path.split("/"):
            raise TelegramError("некорректный путь файла")
        path = "/file/bot%s/%s" % (self._token,
                                   urllib.parse.quote(file_path, safe="/"))
        conn = http.client.HTTPSConnection(
            API_HOST, timeout=self._timeout, context=ssl.create_default_context())
        try:
            conn.request("GET", path)
            response = conn.getresponse()
            if response.status != 200:
                raise TelegramError("файл не скачался: HTTP %d" % response.status)
            blob = response.read(max_bytes + 1)
        except TelegramError:
            raise
        except Exception as e:
            raise TelegramError("файл не скачался: %s" % type(e).__name__)
        finally:
            conn.close()
        if len(blob) > max_bytes:
            raise TelegramError("файл больше %d МБ" % (max_bytes // 1_000_000))
        return blob

    def download_document(self, file_id, max_bytes=MAX_DOWNLOAD_BYTES):
        info = self.get_file(file_id)
        if int(info.get("file_size") or 0) > max_bytes:
            raise TelegramError("файл больше %d МБ" % (max_bytes // 1_000_000))
        return self.download_file(info.get("file_path"), max_bytes)
