"""Build the Arabic fixture PDF the proof test edits.

    python arabic_subset_fixture.py <Cairo-Bold.ttf> <out.pdf> [text]

The file is shaped like a PowerPoint export: the face is a *subset* holding only the glyphs
the text uses, with its shaping tables (GSUB/GPOS) stripped, the family name anonymised to "10",
an Identity-H CID font with a ToUnicode map. That is exactly the shape the editor refuses to
shape Arabic out of, and the shape the bundled full face has to rescue.
"""
import struct
import sys

from fontTools import subset
from fontTools.ttLib import TTFont

TEXT = "سَلَام عَلَيْكُم"
SIZE = 24.0


def glyphs_for(font_path, text, subset_path):
    """A subset of the face holding only [text]'s glyphs, shaping tables stripped."""
    opts = subset.Options()
    opts.layout_features = []
    opts.drop_tables += ["GSUB", "GPOS", "GDEF"]
    opts.name_IDs = ["*"]
    opts.name_legacy = True
    opts.notdef_outline = True
    opts.recalc_bounds = True
    opts.glyph_names = False
    font = TTFont(font_path)
    subsetter = subset.Subsetter(options=opts)
    subsetter.populate(text=text)
    subsetter.subset(font)
    # PowerPoint's anonymised family: the name that survives nowhere
    name = font["name"]
    for rec in list(name.names):
        if rec.nameID == 1:
            rec.string = "10"
        elif rec.nameID == 2:
            rec.string = "Bold"
        elif rec.nameID == 4:
            rec.string = "10 Bold"
        elif rec.nameID == 6:
            rec.string = "Cairo-Bold"
    font.save(subset_path)
    return TTFont(subset_path)


def drawn_glyphs(font, text):
    """[(glyph name, advance in font units)] one per character, in logical order.

    The run is written unshaped on purpose: a subset without GSUB cannot join Arabic, and this is
    what such a file draws. The edit replaces it with the full face, which shapes it properly.
    """
    cmap = font.getBestCmap()
    order = font.getGlyphOrder()
    out = []
    for ch in text:
        name = cmap.get(ord(ch))
        if name is None:
            continue
        out.append((name, font["hmtx"][name][0]))
    return out


def main():
    font_path, out = sys.argv[1], sys.argv[2]
    text = sys.argv[3] if len(sys.argv) > 3 else TEXT
    sub_path = out + ".subset.ttf"
    sub = glyphs_for(font_path, text, sub_path)
    order = sub.getGlyphOrder()
    gid = {name: i for i, name in enumerate(order)}
    hmtx = sub["hmtx"]
    upem = sub["head"].unitsPerEm

    full = TTFont(font_path)
    glyph_ids = [(gid[name], adv) for name, adv in drawn_glyphs(full, text)]
    # widths, by CID
    widths = []
    for g, _ in glyph_ids:
        widths.append((g, round(hmtx[order[g]][0] * 1000 / upem)))

    font_bytes = open(sub_path, "rb").read()
    # ToUnicode: one entry per glyph used
    cmap = sub.getBestCmap()
    rev = {}
    for code, gname in cmap.items():
        rev.setdefault(gid[gname], code)

    def hexstr(b):
        return b"<" + b.hex().encode() + b">"

    # The run is written the way a PowerPoint export writes it: one string of glyph ids in visual
    # order (right to left for Arabic), so the page reads correctly, and nothing joins the letters
    # because the subset has no GSUB. That is the shape the editor refuses to shape.
    rtl = any(0x0600 <= ord(c) <= 0x06FF for c in text)
    order = list(reversed(glyph_ids)) if rtl else glyph_ids
    shown = b"<" + b"".join(struct.pack(">H", g) for g, _ in order).hex().encode() + b"> Tj"
    tw = round(sum(a for _, a in glyph_ids) * SIZE / upem, 2)

    objs = []
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    objs.append(
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 400 200] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>"
    )
    content = b"BT /F1 %.2f Tf 40 100 Td " % SIZE + shown + b" ET"
    objs.append(b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream")

    descendants = (
        b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /BCDEEE+10 /CIDSystemInfo "
        b"<< /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /FontDescriptor 7 0 R "
        b"/CIDToGIDMap /Identity /DW 600 /W ["
        + b" ".join(b"%d [%d]" % (g, w) for g, w in widths)
        + b"] >>"
    )
    objs.append(
        b"<< /Type /Font /Subtype /Type0 /BaseFont /BCDEEE+10 /Encoding /Identity-H /DescendantFonts [6 0 R] /ToUnicode 9 0 R >>"
    )
    objs.append(descendants)
    objs.append(
        b"<< /Type /FontDescriptor /FontName /BCDEEE+10 /Flags 4 /FontBBox [0 -400 1200 1000] "
        b"/ItalicAngle 0 /Ascent 900 /Descent -300 /CapHeight 700 /StemV 80 /FontFile2 8 0 R >>"
    )
    objs.append(b"<< /Length %d /Length1 %d >>\nstream\n" % (len(font_bytes), len(font_bytes)) + font_bytes + b"\nendstream")

    tounicode = [b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap",
                 b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
                 b"/CMapName /Adobe-Identity-UCS def /CMapType 2 def",
                 b"1 begincodespacerange <0000> <FFFF> endcodespacerange"]
    entries = [b"<%04X> <%04X>" % (g, rev[g]) for g, _ in glyph_ids if g in rev]
    tounicode.append(b"%d beginbfchar" % len(entries))
    tounicode += entries
    tounicode.append(b"endbfchar endcmap CMapName currentdict /CMap defineresource pop end end")
    tounicode = b"\n".join(tounicode)
    objs.append(b"<< /Length %d >>\nstream\n" % len(tounicode) + tounicode + b"\nendstream")

    out_bytes = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out_bytes))
        out_bytes += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(out_bytes)
    out_bytes += b"xref\n0 %d\n" % (len(objs) + 1)
    out_bytes += b"0000000000 65535 f \n"
    for off in offsets:
        out_bytes += b"%010d 00000 n \n" % off
    out_bytes += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    open(out, "wb").write(bytes(out_bytes))
    print("wrote", out, len(out_bytes), "bytes; text width", tw)


def cmap_gid(font, ch):
    gname = font.getBestCmap().get(ord(ch))
    return font.getGlyphOrder().index(gname) if gname else 0


if __name__ == "__main__":
    main()
