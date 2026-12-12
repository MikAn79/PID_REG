"""Чтение одного снимка REG_UR по Modbus и загрузка записи. Карта в verification/LINK.md."""
import csv
import io
import math
import socket
import struct
import time


BASE = ("t", "pv", "sp", "cv", "pos", "flow", "up", "down")
OPTIONAL = ("FeedFlow", "FeedPressIn", "FeedPressOut", "SteamFlow", "SteamPress", "StemPos")
FRAME = struct.Struct(">I5f3H6f")
COUNT = FRAME.size // 2
TIMEOUT = 2.0


def _check(row):
    if not all(math.isfinite(v) for v in row.values()) or row["t"] < 0:
        raise ValueError("Ошибка времени или недопустимое число")
    for key in ("pos", "cv", "StemPos"):
        if key in row and not 0 <= row[key] <= 100:
            raise ValueError(f"{key} вне диапазона 0–100 %")
    if row["up"] not in (0, 1) or row["down"] not in (0, 1):
        raise ValueError("Ожидаются команды 0 или 1")
    if row["up"] and row["down"]:
        raise ValueError("Конфликт UP и Down")
    row["up"], row["down"] = int(row["up"]), int(row["down"])
    return row


def parse_csv(text):
    """Загрузить один непрерывный сеанс CSV, время в секундах."""
    stream = io.StringIO(text.lstrip("\ufeff"), newline="")
    header = stream.readline()
    stream.seek(0)
    delimiter = max((";", ",", "\t"), key=header.count)
    reader = csv.DictReader(stream, delimiter=delimiter, skipinitialspace=True)
    names = reader.fieldnames or []
    if not set(BASE).issubset(names) or len(set(names)) != len(names):
        raise ValueError("Нужны уникальные столбцы " + delimiter.join(BASE))
    result = []
    for record in reader:
        try:
            row = {}
            for key in BASE + OPTIONAL + ("kp", "ti"):
                value = (record.get(key) or "").strip()
                if not value and key not in BASE:
                    continue
                if key in ("up", "down") and value.lower() in ("true", "false"):
                    row[key] = int(value.lower() == "true")
                else:
                    row[key] = float(value.replace(",", "."))
            if None in record or (result and row["t"] <= result[-1]["t"]):
                raise ValueError("Лишние поля или нарушение хронологии")
            result.append(_check(row))
        except ValueError as exc:
            raise ValueError(f"CSV, строка {reader.line_num} — {exc}") from exc
    if not result:
        raise ValueError("В записи нет данных")
    return result


def _request(unit, address):
    if not 1 <= unit <= 247 or not 0 <= address <= 65536 - COUNT:
        raise ValueError("Проверьте номер устройства и начальный адрес")
    return struct.pack(">BBHH", unit, 3, address, COUNT)


def _decode(reply, unit):
    if len(reply) < 3 or reply[0] != unit:
        raise ValueError("Неверный номер устройства или неполный ответ")
    if reply[1] == 0x83:
        raise ValueError(f"Исключение Modbus {reply[2]}")
    if reply[1:3] != bytes([3, FRAME.size]) or len(reply) != FRAME.size + 3:
        raise ValueError("Не совпадает функция или длина ответа")
    fields = FRAME.unpack_from(reply, 3)
    mask = fields[8]
    if mask & 0xFFC0 != 0x5200:
        raise ValueError("Карта REG_UR не опознана")
    row = dict(zip(BASE, fields))
    row["t"] /= 10
    for bit, key in enumerate(OPTIONAL):
        if mask & (1 << bit):
            row[key] = fields[9 + bit]
    return _check(row)


def read_tcp(host, port, unit, address):
    payload = _request(unit, address)
    if not 1 <= port <= 65535:
        raise ValueError("Недопустимый порт TCP")
    with socket.create_connection((host, port), timeout=TIMEOUT) as conn:
        deadline = time.monotonic() + TIMEOUT

        def receive(size):
            data = bytearray()
            while len(data) < size:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("Истекло время чтения Modbus TCP")
                conn.settimeout(remaining)
                chunk = conn.recv(size - len(data))
                if not chunk:
                    raise OSError("Прерван ответ Modbus TCP")
                data.extend(chunk)
            return data

        conn.sendall(struct.pack(">HHH", 1, 0, len(payload)) + payload)
        transaction, protocol, size = struct.unpack(">HHH", receive(6))
        if transaction != 1 or protocol != 0 or size not in (3, FRAME.size + 3):
            raise ValueError("Не совпадает заголовок Modbus TCP")
        return _decode(receive(size), unit)


def _crc(data):
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xA001 if crc & 1 else 0)
    return struct.pack("<H", crc)


def read_rtu(port, baud, unit, address):
    payload = _request(unit, address)
    try:
        import serial
    except ImportError as exc:
        raise ValueError("Для Modbus RTU требуется pyserial") from exc
    with serial.Serial(port, baud, timeout=TIMEOUT, write_timeout=TIMEOUT) as conn:
        conn.write(payload + _crc(payload))
        prefix = conn.read(3)
        if len(prefix) != 3:
            raise TimeoutError("Нет полного ответа Modbus RTU")
        size = 2 if prefix[1] == 0x83 else FRAME.size + 2
        reply = prefix + conn.read(size)
    if len(reply) != size + 3 or reply[-2:] != _crc(reply[:-2]):
        raise ValueError("Неполный ответ или неверная CRC Modbus RTU")
    return _decode(reply[:-2], unit)
