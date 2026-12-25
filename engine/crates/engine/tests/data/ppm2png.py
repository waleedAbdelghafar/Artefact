#!/usr/bin/env python3
"""A PPM (P6) to PNG converter for the proof's renders: the runner has no ImageMagick, and the
test binary has no image crate, so the workflow needs this small stdlib encoder to attach a
picture of the page before and after the edit."""
import struct
import sys
import zlib


def read_ppm(path):
    with open(path, 'rb') as f:
        data = f.read()
    fields, at = [], 0
    while len(fields) < 4:
        while data[at:at + 1].isspace():
            at += 1
        if data[at:at + 1] == b'#':
            while data[at:at + 1] not in (b'\n', b''):
                at += 1
            continue
        start = at
        while not data[at:at + 1].isspace():
            at += 1
        fields.append(data[start:at])
    at += 1
    magic, width, height, maxval = fields[0], int(fields[1]), int(fields[2]), int(fields[3])
    assert magic == b'P6' and maxval == 255, 'expected an 8-bit binary PPM'
    return width, height, data[at:at + width * height * 3]


def write_png(path, width, height, rgb):
    raw = b''.join(b'\x00' + rgb[y * width * 3:(y + 1) * width * 3] for y in range(height))

    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body) & 0xFFFFFFFF)

    header = struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def main(argv):
    if len(argv) != 3:
        sys.exit('usage: ppm2png.py in.ppm out.png')
    width, height, rgb = read_ppm(argv[1])
    write_png(argv[2], width, height, rgb)
    print(f'{argv[1]} -> {argv[2]} ({width}x{height})')


if __name__ == '__main__':
    main(sys.argv)
