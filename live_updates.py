"""Bounded WebSocket snapshots and read-only RPCs for the loopback dashboard."""
import base64
from concurrent.futures import ThreadPoolExecutor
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
MAX_REQUEST = 4096
MAX_PENDING = 4
POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix='my42-rpc')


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


def read_message(sock, allow_text=False):
    first, second = read_exact(sock, 2)
    opcode = first & 15
    size = second & 127
    if first & 0xf0 != 0x80 or not second & 128 or opcode not in ((1, 8, 9, 10) if allow_text else (8, 9, 10)):
        raise ValueError('Unsupported websocket frame.')
    if size > 125:
        if opcode != 1 or size != 126:
            raise ValueError('Unsupported websocket frame size.')
        size = struct.unpack('!H', read_exact(sock, 2))[0]
        if size < 126 or size > MAX_REQUEST:
            raise ValueError('Invalid websocket request size.')
    mask = read_exact(sock, 4)
    body = read_exact(sock, size)
    return opcode, bytes(value ^ mask[i % 4] for i, value in enumerate(body))


def read_control(sock):
    return read_message(sock)


def rpc_result(dispatch, request):
    ident = request['id']
    try:
        result = dispatch(request['method'], request.get('params', {}))
        return json.dumps({'type': 'reply', 'id': ident, 'data': result}, allow_nan=False, separators=(',', ':')).encode()
    except ValueError as error:
        return json.dumps({'type': 'reply', 'id': ident, 'error': str(error)}).encode()
    except Exception:
        return json.dumps({'type': 'reply', 'id': ident, 'error': 'Local request failed.'}).encode()


class LiveHub:
    def __init__(self, sample, interval=INTERVAL, tick=None):
        self.sample = sample
        self.interval = interval
        self.lock = threading.Lock()
        self.clients = 0
        self.sequence = 0
        self.latest = None
        self.worker = None
        self.wake = threading.Event()
        self.tick = tick
        self.ticker = None
        self.sample_data = None
        self.timer_latest = None
        self.timer_sequence = 0

    def subscribe(self):
        with self.lock:
            if self.clients >= MAX_CLIENTS:
                return False
            self.clients += 1
            if self.worker is None:
                self.latest = None
                self.worker = threading.Thread(target=self.run, daemon=True)
                self.worker.start()
            if self.tick and self.ticker is None:
                self.ticker = threading.Thread(target=self.run_timer, daemon=True)
                self.ticker.start()
            return True

    def unsubscribe(self):
        with self.lock:
            self.clients -= 1
            if not self.clients:
                self.latest = None
                self.sample_data = None
                self.timer_latest = None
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
                message = None
                encoded = b'{"type":"sample-error","message":"Live data temporarily unavailable."}'
            with self.lock:
                if self.clients:
                    self.sample_data = message
                    self.timer_latest = None
                    if encoded != self.latest:
                        self.sequence += 1
                        self.latest = encoded
            self.wake.wait(self.interval)
            self.wake.clear()

    def run_timer(self):
        while True:
            started = time.monotonic()
            with self.lock:
                if not self.clients:
                    self.ticker = None
                    return
                sample = self.sample_data
            try:
                value = self.tick(sample)
                encoded = json.dumps(value, allow_nan=False, separators=(',', ':')).encode()
            except Exception:
                encoded = b'{"type":"timer","state":"waiting"}'
            with self.lock:
                if self.clients and sample is self.sample_data:
                    self.timer_latest = encoded
                    self.timer_sequence += 1
            time.sleep(max(0.01, 1-(time.monotonic()-started)))

    def serve(self, sock, dispatch=None):
        pending = {}
        sequence = -1
        timer_sequence = -1
        heartbeat = 0
        sock.settimeout(3)
        try:
            while True:
                with self.lock:
                    latest = self.latest if self.sequence != sequence else None
                    if latest is not None:
                        sequence = self.sequence
                    timer = self.timer_latest if self.timer_sequence != timer_sequence else None
                    if timer is not None:
                        timer_sequence = self.timer_sequence
                if latest is not None:
                    sock.sendall(frame(latest))
                if timer is not None:
                    sock.sendall(frame(timer))
                for ident, future in list(pending.items()):
                    if future.done():
                        sock.sendall(frame(future.result()))
                        del pending[ident]
                now = time.monotonic()
                if now >= heartbeat:
                    sock.sendall(frame(b'{"type":"heartbeat"}'))
                    heartbeat = now + 10
                readable, _, _ = select.select([sock], [], [], 0.2 if self.tick else 1)
                if readable:
                    opcode, body = read_message(sock, allow_text=dispatch is not None)
                    if opcode == 8:
                        sock.sendall(frame(body, 8))
                        return
                    if opcode == 9:
                        sock.sendall(frame(body, 10))
                    if opcode == 1:
                        request = json.loads(body)
                        if (not isinstance(request, dict) or type(request.get('id')) is not int
                                or not 0 <= request['id'] < 2**53
                                or not isinstance(request.get('method'), str)
                                or not isinstance(request.get('params', {}), dict)):
                            raise ValueError('Invalid request.')
                        ident = request['id']
                        if ident in pending or len(pending) >= MAX_PENDING:
                            raise ValueError('Too many outstanding requests.')
                        pending[ident] = POOL.submit(rpc_result, dispatch, request)
        except ValueError:
            try:
                sock.sendall(frame(struct.pack('!H', 1002), 8))
            except OSError:
                pass
        except (OSError, EOFError):
            pass
        finally:
            for future in pending.values():
                future.cancel()
            self.unsubscribe()
