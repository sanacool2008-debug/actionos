import hashlib
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from backend import panel_bridge, respeaker_bridge


class AutoTests(unittest.TestCase):
    @patch.object(panel_bridge, "P4_SERIAL_SHA256", hashlib.sha256(b"AA:BB:CC:DD:EE:FF").hexdigest())
    def test_reconnect_requires_unique_identity(self):
        for bridge, source, serial in [
            (panel_bridge, "serial.tools.list_ports.comports", "aa:bb:cc:dd:ee:ff"),
            (respeaker_bridge, "backend.respeaker_bridge.comports", "28:84:85:3a:3c:a4"),
        ]:
            with self.subTest(serial=serial):
                first, second = [SimpleNamespace(device=path, vid=0x303A, serial_number=serial)
                                 for path in ("/dev/ttyACM0", "/dev/ttyACM1")]
                other = SimpleNamespace(device=first.device, vid=0x2341, serial_number="unrelated-device")
                opened = []

                def serve(*args):
                    opened.append(args[1] if bridge is panel_bridge else args[0].port)
                    if len(opened) == 2:
                        raise KeyboardInterrupt
                    raise OSError

                with patch("sys.argv", ["bridge", "auto"]), patch.object(bridge.time, "sleep"), \
                     patch(source, side_effect=[[other], [first, second], [first], [other, second]]), \
                     patch.object(bridge, "serve", side_effect=serve), self.assertRaises(KeyboardInterrupt):
                    bridge.main()
                self.assertEqual(opened, [first.device, second.device])

    def test_speaker_rejects_wrong_vendor(self):
        device = SimpleNamespace(device="COM8", vid=0x2341, serial_number="28:84:85:3A:3C:A4")
        with patch("sys.argv", ["bridge", "auto"]), \
             patch.object(respeaker_bridge, "comports", return_value=[device]), \
             patch.object(respeaker_bridge, "serve") as serve, self.assertRaises(SystemExit):
            respeaker_bridge.main()
        serve.assert_not_called()
