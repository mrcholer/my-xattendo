"""Bounded, read-only WebSocket stream for the loopback dashboard."""
import base64
import binascii
import hashlib
import json
import select
import struct
import threading
import time

GUID = '258EAFA5-E914-47DA-95CA-C5AB0DC85B11'
INTERVAL = 30
MAX_CLIENTS = 8


def accept_key(key):
    try:
        if not isinstance(key, str) or len(base64.b64decode(key, validate=True)) != 16:
            return None
    except (ValueError, binascii.Error):
        return None
    return base64.b64encode(hashlib.sha1((key + GUID).encode('ascii')).digest()).decode('ascii')


def frame(payload, opcode=1):
    length = len(payload)
    if length < 126:
        header = bytes((0x80 | opcode, length))
    elif length <= 65535:
        header = bytes((0x80 | opcode, 126)) + struct.pack('!H', length)
    else:
        header = bytes((0x80 | opcode, 127)) + struct.pack('!Q', length)
    return header + payload


def read_exact(sock, length):
    data = bytearray()
    while len(data) < length:
        part = sock.recv(length - len(data))
        if not part:
            raise EOFError()
        data.extend(part)
    return bytes(data)


def read_control(sock):
    first, second = read_exact(sock, 2)
    opcode = first & 15
    size = second & 127
    if first & 0xf0 != 0x80 or not second & 128 or opcode not in (8, 9, 10) or size > 125:
        raise ValueError('Read-only websocket accepts control frames only.')
    mask = read_exact(sock, 4)
    body = read_exact(sock, size)
    return opcode, bytes(value ^ mask[i % 4] for i, value in enumerate(body))


class LiveHub:
    def __init__(self, sample, interval=INTERVAL):
        self.sample = sample
        self.interval = interval
        self.lock = threading.Lock()
        self.clients = 0
        self.sequence = 0
        self.latest = None
        self.worker = None
        self.wake = threading.Event()

    def subscribe(self):
        with self.lock:
            if self.clients >= MAX_CLIENTS:
                return False
            self.clients += 1
            if self.worker is None:
                self.latest = None
                self.worker = threading.Thread(target=self.run, daemon=True)
                self.worker.start()
            return True

    def unsubscribe(self):
        with self.lock:
            self.clients -= 1
            if not self.clients:
                self.latest = None
                self.wake.set()

    def run(self):
        while True:
            with self.lock:
                if not self.clients:
                    self.worker = None
                    return
            try:
                message = self.sample()
                encoded = json.dumps(message, allow_nan=False, separators=(',', ':')).encode()
            except Exception:
                encoded = b'{"type":"sample-error","message":"Live data temporarily unavailable."}'
            with self.lock:
                if self.clients:
                    self.sequence += 1
                    self.latest = encoded
            self.wake.wait(self.interval)
            self.wake.clear()

    def serve(self, sock):
        sequence = -1
        heartbeat = 0
        sock.settimeout(3)
        try:
            while True:
                with self.lock:
                    latest = self.latest if self.sequence != sequence else None
                    if latest is not None:
                        sequence = self.sequence
                if latest is not None:
                    sock.sendall(frame(latest))
                now = time.monotonic()
                if now >= heartbeat:
                    sock.sendall(frame(b'{"type":"heartbeat"}'))
                    heartbeat = now + 10
                readable, _, _ = select.select([sock], [], [], 1)
                if readable:
                    opcode, body = read_control(sock)
                    if opcode == 8:
                        sock.sendall(frame(body, 8))
                        return
                    if opcode == 9:
                        sock.sendall(frame(body, 10))
        except ValueError:
            try:
                sock.sendall(frame(struct.pack('!H', 1002), 8))
            except OSError:
                pass
        except (OSError, EOFError):
            pass
        finally:
            self.unsubscribe()
