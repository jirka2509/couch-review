# Couch Review - control Anki reviews from your phone
# Copyright (C) 2026 Couch Review contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Control Anki reviews from a phone on the local network.

Started manually from the Tools menu. The server stops after 30 minutes without
a command, when the profile is closed, or manually from the menu.
"""
import ipaddress
import os
import secrets
import socket
import sys
import threading
import time

from aqt import gui_hooks, mw
from aqt.qt import (QAction, QApplication, QDialog, QLabel, QPixmap, QPushButton,
                    Qt, QTimer, QVBoxLayout)
from aqt.utils import showWarning, tooltip

from .page import PAGE, SCRIPT_HASH
from .server import RemoteServer

sys.path.append(os.path.join(os.path.dirname(__file__), "vendor"))
import segno  # noqa: E402  (bundled QR code library)

PORT = 61440
IDLE_LIMIT = 30 * 60
TITLE = "Couch Review"

_server = None
_dialog = None
_timer = None


def local_ip():
    """Address of this computer in the current network (nothing is sent)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("192.0.2.1", 9))
        ip = s.getsockname()[0]
    address = ipaddress.ip_address(ip)
    if not address.is_private or address.is_loopback:
        raise OSError("address %s is not on a local network" % ip)
    return ip


def do_command(cmd):
    """Runs on Anki's main thread."""
    # after Undo, Anki refreshes the card only when its window is focused; do it
    # here too, otherwise answering fails with "not at top of queue"
    if mw.state == "review" and QApplication.activeModalWidget() is None:
        mw.reviewer.refresh_if_needed()
    reviewing = mw.state == "review" and mw.reviewer.card is not None
    # ignore commands while a dialog (e.g. card editor) is open
    blocked = QApplication.activeModalWidget() is not None
    if reviewing and not blocked:
        state = mw.reviewer.state
        if cmd == "show" and state == "question":
            mw.reviewer._showAnswer()
        elif cmd in ("again", "hard", "good", "easy") and state == "answer":
            mw.reviewer._answerCard(("again", "hard", "good", "easy").index(cmd) + 1)
        elif cmd == "undo":
            mw.undo()
        elif cmd == "replay":
            mw.reviewer.replayAudio()
        elif cmd in ("up", "down"):
            sign = -1 if cmd == "up" else 1
            mw.reviewer.web.eval("window.scrollBy(0, %d * window.innerHeight * 0.6);" % sign)
    if mw.state == "review" and not blocked:
        if mw.reviewer.state in ("question", "answer"):
            return mw.reviewer.state
        if mw.reviewer.state == "transition":
            return "wait"
    return "idle"


def run_command(cmd):
    """Called from a server thread; hand the command to the main thread and wait."""
    done = threading.Event()
    result = {}
    expired = threading.Event()

    def task():
        try:
            if not expired.is_set():  # a command that timed out must not run later
                result["state"] = do_command(cmd)
        finally:
            done.set()

    mw.taskman.run_on_main(task)
    if not done.wait(3):
        expired.set()
        raise TimeoutError
    return result["state"]


def stop(message=None):
    global _server, _dialog, _timer
    if _timer:
        _timer.stop()
        _timer = None
    if _dialog:
        _dialog.close()
        _dialog = None
    if _server:
        _server.stop()
        _server = None
        if message:
            tooltip(message, period=5000)


def tick():
    if not _server:
        return
    if time.monotonic() - _server.last_action > IDLE_LIMIT:
        stop("Couch Review stopped after 30 minutes of inactivity.")
    elif _server.paired and _dialog and _dialog.isVisible():
        _dialog.close()
        tooltip("Phone connected.")


def show_qr():
    global _dialog
    png = _qr_png(_server.url)
    pixmap = QPixmap()
    pixmap.loadFromData(png, "PNG")

    _dialog = QDialog(mw)
    _dialog.setWindowTitle(TITLE)
    layout = QVBoxLayout(_dialog)
    image = QLabel()
    image.setPixmap(pixmap)
    image.setAlignment(Qt.AlignmentFlag.AlignCenter)
    layout.addWidget(image)
    text = QLabel(
        "Scan the code with your phone camera.\n"
        "Computer and phone must be on the same network (%s).\n"
        "Don't show this code to anyone, it works as a password." % _server.host
    )
    text.setAlignment(Qt.AlignmentFlag.AlignCenter)
    layout.addWidget(text)
    button = QPushButton("Stop the remote")
    button.clicked.connect(lambda: stop("Remote stopped."))
    layout.addWidget(button)
    _dialog.show()


def _qr_png(data):
    import io

    buffer = io.BytesIO()
    segno.make(data, error="m").save(buffer, kind="png", scale=7, border=4)
    return buffer.getvalue()


def start():
    global _server, _timer
    try:
        ip = local_ip()
        # after a network change, restart on the new address
        if _server and _server.host != ip:
            stop()
        if not _server:
            key = secrets.token_urlsafe(24)
            try:
                _server = RemoteServer(ip, PORT, key, PAGE, SCRIPT_HASH, run_command)
            except OSError:  # port in use: let the system pick another
                _server = RemoteServer(ip, 0, key, PAGE, SCRIPT_HASH, run_command)
            _server.start()
            _timer = QTimer(mw)
            _timer.timeout.connect(tick)
            _timer.start(1000)
        elif _dialog:
            _dialog.close()
        _server.paired = False
        show_qr()
    except OSError as error:
        showWarning(
            "Could not start the remote. Connect the computer to Wi-Fi or your phone hotspot "
            "and turn off VPN.\n\n(%s)" % error,
            title=TITLE,
        )


def setup_menu():
    on = QAction("Couch Review: start / show QR code", mw)
    on.triggered.connect(lambda: start())
    off = QAction("Couch Review: stop", mw)
    off.triggered.connect(lambda: stop("Remote stopped."))
    mw.form.menuTools.addSeparator()
    mw.form.menuTools.addAction(on)
    mw.form.menuTools.addAction(off)


setup_menu()
gui_hooks.profile_will_close.append(lambda: stop())
