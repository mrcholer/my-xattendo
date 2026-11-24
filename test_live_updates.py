import socket
import struct
import unittest
from live_updates import accept_key, frame, read_control, read_message, rpc_result, LiveHub
import json

class LiveTests(unittest.TestCase):
    def test_handshake(self):
        self.assertEqual(accept_key('dGhlIHNhbXBsZSBub25jZQ=='), 's3pPLMBiTxaQ9kYGzzhZRbK+xOo=')
        self.assertIsNone(accept_key('bad'))
        self.assertIsNone(accept_key(None))

    def test_frame_lengths(self):
        self.assertEqual(frame(b'hi'), b'\x81\x02hi')
        self.assertEqual(frame(b'x'*126)[:4], b'\x81\x7e\x00\x7e')
        self.assertEqual(frame(b'x'*65536)[:10], b'\x81\x7f'+struct.pack('!Q',65536))

    def test_masked_ping(self):
        a,b = socket.socketpair()
        try:
            a.sendall(b'\x89\x82abcd'+bytes((ord('h')^97,ord('i')^98)))
            self.assertEqual(read_control(b),(9,b'hi'))
        finally:
            a.close()
            b.close()

    def test_reject_unmasked_data(self):
        a,b = socket.socketpair()
        try:
            a.sendall(b'\x81\x00')
            with self.assertRaises(ValueError):
                read_control(b)
        finally:
            a.close()
            b.close()

    def test_masked_text_request(self):
        a,b = socket.socketpair()
        try:
            payload = b'{"id":1,"method":"profile"}'
            mask = b'abcd'
            a.sendall(bytes((0x81,0x80|len(payload)))+mask+bytes(v^mask[i%4] for i,v in enumerate(payload)))
            opcode, body = read_message(b, allow_text=True)
            self.assertEqual(opcode,1)
            self.assertEqual(body,payload)
        finally:
            a.close()
            b.close()

    def test_rpc_reply(self):
        result = rpc_result(lambda method, params: {'method':method}, {'id':2,'method':'profile'})
        self.assertEqual(json.loads(result), {'type':'reply','id':2,'data':{'method':'profile'}})
