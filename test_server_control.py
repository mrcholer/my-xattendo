import signal
import unittest
from unittest.mock import patch
import server_control

class ServerRecoveryTests(unittest.TestCase):
    def test_corrupt_record(self):
        self.assertFalse(server_control.running(None))
        self.assertFalse(server_control.running([]))
    @patch('server_control.identity', return_value=None)
    def test_stale_pid(self, identity):
        self.assertFalse(server_control.running({'pid':123,'start':'10'}))
    @patch('server_control.identity', return_value='20')
    def test_reused_pid(self, identity):
        self.assertFalse(server_control.running({'pid':123,'start':'10'}))
    @patch('server_control.discover', return_value={123:'10'})
    @patch('server_control.identity', side_effect=['10','10',None])
    @patch('server_control.os.kill')
    def test_suspended_server(self, kill, identity, discover):
        server_control.stop_servers()
        self.assertEqual([c.args for c in kill.call_args_list],[(123,signal.SIGCONT),(123,signal.SIGTERM)])
    @patch('server_control.discover', return_value={123:'10'})
    @patch('server_control.identity', return_value='20')
    @patch('server_control.os.kill')
    def test_reused_pid_not_signalled(self, kill, identity, discover):
        server_control.stop_servers()
        kill.assert_not_called()
