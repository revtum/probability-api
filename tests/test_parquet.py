"""Tests for the parquet reader, using examples from the format's documentation and a tiny
file built here."""

import struct
import zlib

import pytest

from app.providers.parquet import ParquetError, decode_runs, read_parquet, unsnap


def test_bit_packed_numbers_from_the_format_documentation():
    # The numbers 0 to 7, three bits each. 3 means one packed group of eight.
    assert decode_runs(bytes([3, 0b10001000, 0b11000110, 0b11111010]), 3, 8) == list(range(8))


def test_repeated_numbers():
    assert decode_runs(bytes([5 << 1, 7]), 3, 5) == [7] * 5


def test_snappy_text_and_copies():
    # 10 characters: the text "ab", then a copy of 8 from 2 back.
    assert unsnap(bytes([10, 0b100, *b"ab", (8 - 1) << 2 | 2, 2, 0])) == b"ababababab"


def number(value):
    out = bytearray()
    while value > 127:
        out.append(value & 127 | 128)
        value >>= 7
    return bytes([*out, value])


def record(*fields):
    """Thrift's compact form: each field is (id, type, bytes)."""
    out, last = b"", 0
    for field_id, kind, data in fields:
        out += bytes([(field_id - last) << 4 | kind]) + data
        last = field_id
    return out + b"\0"


def integer(value):
    return number(value << 1 if value >= 0 else (-value << 1) - 1)


def text(value):
    return number(len(value)) + value.encode()


def small_file(codec=0, pack=lambda data: data):
    """One optional whole-number column called "n" with the values 7, null, 9."""
    levels = bytes([1 << 1 | 1, 0b101])
    body = struct.pack("<i", len(levels)) + levels + struct.pack("<qq", 7, 9)
    packed = pack(body)
    page_info = record((1, 5, integer(3)), (2, 5, integer(0)), (3, 5, integer(3)), (4, 5, integer(3)))
    header = record(
        (1, 5, integer(0)), (2, 5, integer(len(body))), (3, 5, integer(len(packed))), (5, 12, page_info)
    )
    page = header + packed
    column = record(
        (1, 5, integer(2)), (2, 9, bytes([1 << 4 | 5]) + integer(0)),
        (3, 9, bytes([1 << 4 | 8]) + text("n")), (4, 5, integer(codec)), (5, 6, integer(3)),
        (6, 6, integer(len(page))), (7, 6, integer(len(page))), (9, 6, integer(4)),
    )
    group = record(
        (1, 9, bytes([1 << 4 | 12]) + record((2, 6, integer(4)), (3, 12, column))),
        (2, 6, integer(len(page))), (3, 6, integer(3)),
    )
    root = record((4, 8, text("schema")), (5, 5, integer(1)))
    leaf = record((1, 5, integer(2)), (3, 5, integer(1)), (4, 8, text("n")))
    footer = record(
        (1, 5, integer(1)), (2, 9, bytes([2 << 4 | 12]) + root + leaf), (3, 6, integer(3)),
        (4, 9, bytes([1 << 4 | 12]) + group),
    )
    return b"PAR1" + page + footer + struct.pack("<i", len(footer)) + b"PAR1"


def test_reads_a_file_with_missing_values():
    assert read_parquet(small_file(), ["n"]) == {"n": [7, None, 9]}


def test_reads_a_compressed_file():
    def gzip(data):
        packer = zlib.compressobj(wbits=31)
        return packer.compress(data) + packer.flush()

    assert read_parquet(small_file(2, gzip), ["n"]) == {"n": [7, None, 9]}


@pytest.mark.parametrize("data", [b"", b"<html>not found</html>", small_file()[:-20], b"PAR1PAR1PAR1"])
def test_damaged_files_are_reported(data):
    with pytest.raises(ParquetError):
        read_parquet(data, ["n"])


def test_a_missing_column_is_reported():
    with pytest.raises(ParquetError, match="points"):
        read_parquet(small_file(), ["n", "points"])
