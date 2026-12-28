import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from backend import respeaker_bridge as bridge


class BridgeTests(unittest.TestCase):
    def test_reopens_after_capture_write_timeout(self):
        device = SimpleNamespace(device="COM8", vid=0x303A, serial_number="28:84:85:3A:3C:A4")
        first, second = MagicMock(), MagicMock()
        first.readline.return_value = b"ALEXA 66\n"
        first.write.side_effect = bridge.serial.SerialTimeoutException("Write timeout")
        second.readline.side_effect = KeyboardInterrupt
        with patch("sys.argv", ["bridge", "COM8", "--commands"]), \
             patch.object(bridge, "comports", return_value=[device]) as ports, \
             patch.object(bridge.serial, "Serial", side_effect=[first, second]), \
             patch.object(bridge.time, "sleep"), self.assertRaises(KeyboardInterrupt):
            bridge.main()
        first.write.assert_called_once_with(b"CAPTURE 66\n")
        first.__exit__.assert_called_once()
        self.assertEqual(ports.call_count, 2)
        second.reset_input_buffer.assert_called_once()

    def test_expired_wake_does_not_send_playback(self):
        port = MagicMock()
        port.readline.side_effect = [b"ALEXA 63\n", KeyboardInterrupt]
        port.read.return_value = b"READY wn9_alexa peak=155 wakes=64\n"
        port.in_waiting = 35
        args = SimpleNamespace(port="COM8", commands=True, playback=True, seconds=0)
        with patch.object(bridge.serial, "Serial", return_value=port), \
             self.assertRaises(KeyboardInterrupt):
            bridge.serve(args, 0)
        port.write.assert_called_once_with(b"CAPTURE 63\n")
        self.assertEqual(port.reset_input_buffer.call_count, 2)
