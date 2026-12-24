"""A small reader for parquet, a compressed table format used for data files.

The usual library, pyarrow, is blocked by this computer's Windows security settings, so
this reads the format in plain Python. It only supports simple tables without nesting.
The format is described at https://parquet.apache.org/docs/file-format/
"""

import struct
import zlib
from compression import zstd
from typing import Any

MAGIC = b"PAR1"

# Codes from the format's documentation.
UNCOMPRESSED, SNAPPY, GZIP, ZSTD = 0, 1, 2, 6
BOOLEAN, TEXT = 0, 6
NUMBER_FORMATS = {1: "i", 2: "q", 4: "f", 5: "d"}
DATA_PAGE, DICTIONARY_PAGE, DATA_PAGE_V2 = 0, 2, 3
PLAIN, PLAIN_DICTIONARY, RUNS, DICTIONARY = 0, 2, 3, 8


class ParquetError(Exception):
    """The file is damaged or uses something this reader doesn't support."""


def read_parquet(data: bytes, columns: list[str]) -> dict[str, list[Any]]:
    """Return the chosen columns as lists. Missing values are None."""
    try:
        return _read(data, columns)
    except ParquetError:
        raise
    except (IndexError, KeyError, ValueError, TypeError, struct.error, zlib.error,
            zstd.ZstdError, MemoryError) as error:
        raise ParquetError(f"the file can't be read ({type(error).__name__})") from error


def _read(data: bytes, columns: list[str]) -> dict[str, list[Any]]:
    if len(data) < 12 or data[:4] != MAGIC or data[-4:] != MAGIC:
        raise ParquetError("this isn't a complete parquet file")
    footer_size = int.from_bytes(data[-8:-4], "little")
    footer, _ = _read_record(data, len(data) - 8 - footer_size)
    schema, row_count, row_groups = footer[2][1:], footer[3], footer[4]
    if any(item.get(5) for item in schema):
        raise ParquetError("nested tables aren't supported")
    optional = {item[4].decode(): item.get(3, 0) == 1 for item in schema}
    missing = set(columns) - set(optional)
    if missing:
        raise ParquetError(f"missing columns: {', '.join(sorted(missing))}")

    result: dict[str, list[Any]] = {name: [] for name in columns}
    for group in row_groups:
        for chunk in group[1]:
            info = chunk[3]
            name = info[3][0].decode()
            if name in result:
                result[name] += _read_column(data, info, optional[name])
    if any(len(values) != row_count for values in result.values()):
        raise ParquetError("a column has the wrong number of rows")
    return result


def _read_column(data: bytes, info: dict[int, Any], optional: bool) -> list[Any]:
    kind, codec, value_count = info[1], info[4], info[5]
    position = min(start for start in (info.get(11), info[9]) if start)
    dictionary: list[Any] = []
    values: list[Any] = []
    while len(values) < value_count:
        header, position = _read_record(data, position)
        page = data[position : position + header[3]]
        position += header[3]
        if header[1] == DICTIONARY_PAGE:
            dictionary = _plain_values(_decompress(page, codec), kind, header[7][1])
            continue
        if header[1] == DATA_PAGE:
            count, encoding = header[5][1], header[5][2]
            body = _decompress(page, codec)
            present = [1] * count
            if optional:
                size = int.from_bytes(body[:4], "little")
                present = decode_runs(body[4 : 4 + size], 1, count)
                body = body[4 + size :]
        elif header[1] == DATA_PAGE_V2:
            details = header[8]
            count, encoding = details[1], details[4]
            levels, repeats = details[5], details[6]
            present = decode_runs(page, 1, count) if levels else [1] * count
            body = page[levels + repeats :]
            if details.get(7, True):
                body = _decompress(body, codec)
        else:
            raise ParquetError(f"unknown page type {header[1]}")
        found = iter(_page_values(body, kind, encoding, sum(present), dictionary))
        values += [next(found) if is_present else None for is_present in present]
    return values


def _page_values(
    body: bytes, kind: int, encoding: int, count: int, dictionary: list[Any]
) -> list[Any]:
    if count == 0:
        return []
    if encoding == PLAIN:
        return _plain_values(body, kind, count)
    if encoding in (PLAIN_DICTIONARY, DICTIONARY):
        return [dictionary[index] for index in decode_runs(body[1:], body[0], count)]
    if encoding == RUNS and kind == BOOLEAN:
        return [bool(value) for value in decode_runs(body[4:], 1, count)]
    raise ParquetError(f"unsupported encoding {encoding}")


def _plain_values(body: bytes, kind: int, count: int) -> list[Any]:
    if kind == BOOLEAN:
        return [bool(body[index // 8] >> index % 8 & 1) for index in range(count)]
    if kind == TEXT:
        values, position = [], 0
        for _ in range(count):
            size = int.from_bytes(body[position : position + 4], "little")
            values.append(body[position + 4 : position + 4 + size].decode())
            position += 4 + size
        return values
    return list(struct.unpack_from(f"<{count}{NUMBER_FORMATS[kind]}", body))


def decode_runs(data: bytes, width: int, count: int) -> list[int]:
    """Read numbers stored as repeats ("7, five times") or packed tightly in bits."""
    if width == 0:
        return [0] * count
    values: list[int] = []
    position = 0
    while len(values) < count:
        header, position = _read_number(data, position)
        if header & 1:
            size = (header >> 1) * width
            bits = int.from_bytes(data[position : position + size], "little")
            position += size
            mask = (1 << width) - 1
            values += [bits >> index * width & mask for index in range((header >> 1) * 8)]
        else:
            size = (width + 7) // 8
            value = int.from_bytes(data[position : position + size], "little")
            position += size
            values += [value] * min(header >> 1, count)
    return values[:count]


def _decompress(data: bytes, codec: int) -> bytes:
    if codec == UNCOMPRESSED:
        return data
    if codec == SNAPPY:
        return unsnap(data)
    if codec == GZIP:
        return zlib.decompress(data, 47)
    if codec == ZSTD:
        return zstd.decompress(data)
    raise ParquetError(f"unsupported compression {codec}")


def unsnap(data: bytes) -> bytes:
    """Undo Snappy compression: a mix of new text and copies of earlier text."""
    expected, position = _read_number(data, 0)
    out = bytearray()
    while position < len(data):
        tag = data[position]
        position += 1
        if tag & 3 == 0:
            size = tag >> 2
            if size >= 60:
                extra = size - 59
                size = int.from_bytes(data[position : position + extra], "little")
                position += extra
            out += data[position : position + size + 1]
            position += size + 1
            continue
        if tag & 3 == 1:
            size = (tag >> 2 & 7) + 4
            distance = tag >> 5 << 8 | data[position]
            position += 1
        else:
            extra = 2 if tag & 3 == 2 else 4
            size = (tag >> 2) + 1
            distance = int.from_bytes(data[position : position + extra], "little")
            position += extra
        if not 0 < distance <= len(out):
            raise ParquetError("damaged compressed data")
        start = len(out) - distance
        # A copy may overlap its own output, which repeats the pattern.
        pattern = bytes(out[start : start + size])
        out += (pattern * (size // len(pattern) + 1))[:size]
    if len(out) != expected:
        raise ParquetError("damaged compressed data")
    return bytes(out)


# The file's own notes are stored in Thrift's compact form: numbered fields, each with a type.
def _read_record(data: bytes, position: int) -> tuple[dict[int, Any], int]:
    if position < 0:
        raise ParquetError("the file is cut short")
    fields: dict[int, Any] = {}
    field_id = 0
    while True:
        header = data[position]
        position += 1
        if header == 0:
            return fields, position
        if header >> 4:
            field_id += header >> 4
        else:
            raw, position = _read_number(data, position)
            field_id = _signed(raw)
        fields[field_id], position = _read_value(data, position, header & 15)


def _read_value(data: bytes, position: int, kind: int) -> tuple[Any, int]:
    if kind in (1, 2):
        return kind == 1, position
    if kind == 3:
        return data[position], position + 1
    if kind in (4, 5, 6):
        raw, position = _read_number(data, position)
        return _signed(raw), position
    if kind == 7:
        return struct.unpack_from("<d", data, position)[0], position + 8
    if kind == 8:
        size, position = _read_number(data, position)
        return data[position : position + size], position + size
    if kind in (9, 10):
        header = data[position]
        position += 1
        size = header >> 4
        if size == 15:
            size, position = _read_number(data, position)
        items = []
        for _ in range(size):
            if header & 15 in (1, 2):
                item, position = data[position] == 1, position + 1
            else:
                item, position = _read_value(data, position, header & 15)
            items.append(item)
        return items, position
    if kind == 12:
        return _read_record(data, position)
    raise ParquetError(f"unknown field type {kind}")


def _read_number(data: bytes, position: int) -> tuple[int, int]:
    result = shift = 0
    while True:
        byte = data[position]
        position += 1
        result |= (byte & 127) << shift
        if byte < 128:
            return result, position
        shift += 7


def _signed(raw: int) -> int:
    return raw >> 1 ^ -(raw & 1)
