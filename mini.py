#!/usr/bin/env python3
"""Native, read-only My 42 Mini using the existing localhost WebSocket."""
import argparse
import base64
import hashlib
import json
import os
import socket
import struct
import threading
import time
import webbrowser

from live_updates import GUID, read_exact

def messages(port, stop):
    key = base64.b64encode(os.urandom(16)).decode()
    with socket.create_connection(('127.0.0.1', port), timeout=5) as sock:
        sock.settimeout(25)
        host = f'127.0.0.1:{port}'
        sock.sendall((f'GET /api/live HTTP/1.1\r\nHost: {host}\r\nOrigin: http://{host}\r\n'
                      f'Upgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\n'
                      f'Sec-WebSocket-Key: {key}\r\n\r\n').encode())
        header = bytearray()
        while not header.endswith(b'\r\n\r\n'):
            if len(header) >= 16384:
                raise ValueError('Invalid local WebSocket response.')
            header.extend(read_exact(sock, 1))
        lines = header.decode('ascii').split('\r\n')
        fields = dict(line.split(':', 1) for line in lines[1:] if ':' in line)
        accept = next((v.strip() for k,v in fields.items() if k.lower()=='sec-websocket-accept'), '')
        expected = base64.b64encode(hashlib.sha1((key+GUID).encode()).digest()).decode()
        if len(lines[0].split()) < 2 or lines[0].split()[1] != '101' or accept != expected:
            raise ValueError('Local WebSocket handshake rejected.')
        while not stop.is_set():
            first, second = read_exact(sock, 2)
            if first & 0xf0 != 0x80 or second & 128:
                raise ValueError('Unsupported local frame.')
            opcode, size = first & 15, second & 127
            if size == 126:
                size = struct.unpack('!H', read_exact(sock, 2))[0]
            elif size == 127:
                size = struct.unpack('!Q', read_exact(sock, 8))[0]
            if size > 8*1024*1024:
                raise ValueError('Local message too large.')
            payload = read_exact(sock, size)
            if opcode == 8:
                return
            if opcode == 1:
                yield json.loads(payload)

def valid(n):
    return type(n) in (int,float) and 0 <= n < 10**9

def duration(n):
    if not valid(n):
        return '—'
    n = int(n)
    return f'{n//3600:02d}:{n//60%60:02d}:{n%60:02d}'

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=47831)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('Invalid port.')
    try:
        import gi
        gi.require_version('Gtk', '3.0')
        from gi.repository import Gtk, GLib, Gdk
    except (ImportError, ValueError):
        parser.exit(1, 'My 42 Mini requires existing Python GTK 3 bindings (python3-gi).\n')

    class Mini(Gtk.Application):
        def __init__(self):
            super().__init__(application_id='local.my42.Mini')
            self.stop = threading.Event()
            self.window = None
            self.last = 0
            self.base = None
            self.login = None
            self.day = None
            self.target = None

        def do_activate(self):
            if self.window:
                self.window.present()
                return
            w = self.window = Gtk.ApplicationWindow(application=self, title='My 42 Mini')
            w.set_decorated(False)
            w.set_resizable(False)
            w.set_keep_above(True)
            w.set_skip_taskbar_hint(True)
            w.set_type_hint(Gdk.WindowTypeHint.UTILITY)
            w.set_default_size(270, 100)
            css = Gtk.CssProvider()
            css.load_from_data(b'''
                window {background:#191a20;color:#efedf7;}
                .mini {padding:12px;border:1px solid #454252;border-radius:10px;}
                .clock {font-size:32px;font-weight:700;color:#b2a4ff;}
                .sub {font-size:11px;color:#a0a3af;}
                button {background-image:none;background:#282831;color:#efedf7;border:1px solid #3a3b44;border-radius:6px;padding:4px;}
                progressbar trough {background:#34363d;min-height:5px;border-radius:4px;}
                progressbar progress {background:#a99aff;min-height:5px;border-radius:4px;}
            ''')
            Gtk.StyleContext.add_provider_for_screen(w.get_screen(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            box.get_style_context().add_class('mini')
            w.add(box)
            top = Gtk.Box(spacing=6)
            box.pack_start(top, False, False, 0)
            handle = Gtk.EventBox()
            self.status = Gtk.Label(label='MY 42 · CONNECTING')
            self.status.get_style_context().add_class('sub')
            handle.add(self.status)
            handle.connect('button-press-event', self.move)
            top.pack_start(handle, True, True, 0)
            toggle = Gtk.Button(label='≡')
            top.pack_start(toggle, False, False, 0)
            close = Gtk.Button(label='×')
            close.connect('clicked', lambda *_: w.destroy())
            top.pack_start(close, False, False, 0)
            self.clock = Gtk.Label(label='—')
            self.clock.get_style_context().add_class('clock')
            box.pack_start(self.clock, False, False, 0)
            self.progress = Gtk.ProgressBar()
            box.pack_start(self.progress, False, False, 0)
            self.details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            box.pack_start(self.details, False, False, 0)
            self.remaining = Gtk.Label(label='Waiting for recorded data')
            self.details.pack_start(self.remaining, False, False, 0)
            self.locks = Gtk.Label(label='—')
            self.locks.get_style_context().add_class('sub')
            self.details.pack_start(self.locks, False, False, 0)
            pin = Gtk.CheckButton(label='Always on top')
            pin.set_active(True)
            pin.connect('toggled', lambda b: w.set_keep_above(b.get_active()))
            self.details.pack_start(pin, False, False, 0)
            opacity = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, .6, 1, .05)
            opacity.set_value(1)
            opacity.set_tooltip_text('Window opacity')
            opacity.connect('value-changed', lambda b: w.set_opacity(b.get_value()))
            self.details.pack_start(opacity, False, False, 0)
            open_button = Gtk.Button(label='Open dashboard')
            open_button.connect('clicked', lambda *_: webbrowser.open(f'http://127.0.0.1:{args.port}/'))
            self.details.pack_start(open_button, False, False, 0)
            toggle.connect('clicked', lambda *_: self.details.set_visible(not self.details.get_visible()))
            w.connect('destroy', lambda *_: self.stop.set())
            w.show_all()
            self.details.hide()
            threading.Thread(target=self.listen, daemon=True).start()
            GLib.timeout_add_seconds(5, self.check_age)

        def move(self, _widget, event):
            if event.button == 1:
                self.window.begin_move_drag(1, int(event.x_root), int(event.y_root), event.time)
                return True
            return False

        def disconnected(self, label='RECONNECTING'):
            self.status.set_text('MY 42 · '+label)
            self.clock.set_text('—')
            self.progress.set_fraction(0)
            self.remaining.set_text('Waiting for a fresh snapshot')
            self.locks.set_text('—')
            self.last = 0
            self.base = self.login = self.day = self.target = None
            return False

        def update(self, message):
            if self.stop.is_set():
                return False
            if message.get('type') == 'sample-error':
                return self.disconnected('DATA UNAVAILABLE')
            if message.get('type') == 'timer':
                if not self.base or (message.get('base'), message.get('login'), message.get('date')) != (self.base, self.login, self.day):
                    return False
                state = message.get('state')
                if state not in ('running', 'locked'):
                    self.status.set_text('MY 42 · LAST SNAPSHOT')
                    return False
                self.last = time.monotonic()
                self.status.set_text('MY 42 · LOCKED' if state == 'locked' else 'MY 42 · LIVE ESTIMATE')
                self.paint(message.get('logged_seconds'), self.target, message.get('locked_seconds'))
                return False
            report = (message.get('dashboard') or {}).get('report') or {}
            if message.get('sessions', {}).get('active') is not True or not report:
                return self.disconnected('SIGN IN / WAITING')
            logged = report.get('logged_seconds')
            target = (report.get('attendance_goal') or {}).get('daily_seconds')
            self.base = report.get('accounted_through')
            self.login = report.get('username')
            self.day = report.get('date')
            self.target = target
            self.last = time.monotonic()
            self.status.set_text('MY 42 · SNAPSHOT')
            self.paint(logged, target, report.get('locked_seconds'))
            return False

        def paint(self, logged, target, locked):
            self.clock.set_text(duration(logged))
            self.progress.set_fraction(min(1, logged/target) if valid(logged) and valid(target) and target>0 else 0)
            self.remaining.set_text('Remaining '+duration(max(0,target-logged)) if valid(logged) and valid(target) else 'Daily goal unavailable')
            self.locks.set_text('Observed locks '+duration(locked))
            return False

        def check_age(self):
            if self.stop.is_set():
                return False
            if self.last and time.monotonic()-self.last>80:
                self.disconnected('STALE')
            return True

        def listen(self):
            delay = 1
            while not self.stop.is_set():
                try:
                    for message in messages(args.port, self.stop):
                        if self.stop.is_set():
                            return
                        if message.get('type') in ('snapshot','sample-error','timer'):
                            delay = 1
                            GLib.idle_add(self.update, message)
                except (OSError, EOFError, ValueError):
                    pass
                if not self.stop.is_set():
                    GLib.idle_add(self.disconnected)
                    self.stop.wait(delay)
                    delay = min(30,delay*2)

    return Mini().run([])

if __name__ == '__main__':
    raise SystemExit(main())
