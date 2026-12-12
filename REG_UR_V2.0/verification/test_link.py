"""Проверка адаптеров исключительно на локальных данных."""
import io
import socket
import struct
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import link


DATA = struct.pack(">I5f3H6f", 42, -7, 1, 50, 48, 2, 1, 0, 0x5221, 0, 1, 2, 3, 4, 48)
ANSWER = bytes([1, 3, 54]) + DATA
CSV = "\ufefft;pv;sp;cv;pos;flow;up;down;FeedFlow;kp\n0,1;-5;1;40;39;4;True;False;;0,8\n"


class LinkTest(unittest.TestCase):
    def test_tcp(self):
        client, server = socket.socketpair()
        with server, client, patch.object(socket, "create_connection", return_value=client):
            server.sendall(bytes.fromhex("0001 0000 0039") + ANSWER)
            row = link.read_tcp("localhost", 502, 1, 12)
            self.assertEqual(server.recv(12), bytes.fromhex("0001 0000 0006 01 03 000C 001B"))
            self.assertEqual(row["t"], 4.2)
            self.assertEqual(row["StemPos"], 48)
            self.assertEqual(row["FeedFlow"], 0)
            self.assertNotIn("SteamPress", row)

    def test_rtu(self):
        self.assertEqual(link._crc(b"123456789"), bytes.fromhex("374B"))
        serial = MagicMock()
        conn = serial.Serial.return_value.__enter__.return_value
        with patch.dict(sys.modules, {"serial": serial}):
            conn.read.side_effect = io.BytesIO(ANSWER + link._crc(ANSWER)).read
            self.assertEqual(link.read_rtu("test", 9600, 1, 0)["pv"], -7)
            conn.read.side_effect = io.BytesIO(ANSWER + b"xx").read
            with self.assertRaises(ValueError):
                link.read_rtu("test", 9600, 1, 0)

    def test_invalid_map(self):
        with self.assertRaises(ValueError):
            link._decode(bytes([1, 3, 54]) + bytes(54), 1)

    def test_csv(self):
        row = link.parse_csv(CSV)[0]
        self.assertEqual((row["t"], row["up"], row["kp"]), (0.1, 1, 0.8))
        self.assertNotIn("FeedFlow", row)
        for record in (CSV.replace("-5", "nan"), CSV.replace("False", "True"),
                       CSV + CSV.splitlines()[1]):
            with self.assertRaises(ValueError):
                link.parse_csv(record)


if __name__ == "__main__":
    unittest.main()
