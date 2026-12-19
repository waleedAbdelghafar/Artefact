"""Build the Arabic fixture PDF the proof test edits.

    python arabic_subset_fixture.py <Cairo-Bold.ttf> <out.pdf> [text]
    python arabic_subset_fixture.py <regular.ttf> <bold.ttf> <out.pdf>

The file is shaped like a PowerPoint export: the face is a *subset* holding only the glyphs
the text uses, with its shaping tables (GSUB/GPOS) stripped, the family name anonymised to "10",
an Identity-H CID font with a ToUnicode map. That is exactly the shape the editor refuses to
shape Arabic out of, and the shape the bundled full face has to rescue.

With two faces the page carries two paragraphs, the first regular at 40pt and the second bold at
18pt: the shapes a paragraph's own weight and size have to survive an edit in.
"""
import struct
import sys

from fontTools import subset
from fontTools.ttLib import TTFont

TEXT = "سَلَام عَلَيْكُم"
SIZE = 24.0
PAIR = ((40.0, "Bold", "Regular"), (18.0, "Regular", "Bold"))


def glyphs_for(font_path, text, subset_path, weight):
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
            rec.string = weight
        elif rec.nameID == 4:
            rec.string = "10 " + weight
        elif rec.nameID == 6:
            rec.string = "Cairo-" + weight
    font.save(subset_path)
    return TTFont(subset_path)


def drawn_glyphs(font, text):
    """[(glyph name, advance in font units)] one per character, in logical order.

    The run is written unshaped on purpose: a subset without GSUB cannot join Arabic, and this is
    what such a file draws. The edit replaces it with the full face, which shapes it properly.
    """
    cmap = font.getBestCmap()
    out = []
    for ch in text:
        name = cmap.get(ord(ch))
        if name is None:
            continue
        out.append((name, font["hmtx"][name][0]))
    return out


class Run:
    """One paragraph on the page: its subset face, its size, and the objects that carry it."""

    def __init__(self, face_path, text, size, y, weight, sub_path):
        sub = glyphs_for(face_path, text, sub_path, weight)
        order = sub.getGlyphOrder()
        gid = {name: i for i, name in enumerate(order)}
        hmtx = sub["hmtx"]
        upem = sub["head"].unitsPerEm
        full = TTFont(face_path)
        self.size = size
        self.text = text
        glyph_ids = [(gid[name], adv) for name, adv in drawn_glyphs(full, text)]
        self.widths = [(g, round(hmtx[order[g]][0] * 1000 / upem)) for g, _ in glyph_ids]
        self.font_bytes = open(sub_path, "rb").read()
        rev = {}
        for code, gname in sub.getBestCmap().items():
            rev.setdefault(gid[gname], code)
        self.entries = [(g, rev[g]) for g, _ in glyph_ids if g in rev]
        rtl = any(0x0600 <= ord(c) <= 0x06FF for c in text)
        order_ids = list(reversed(glyph_ids)) if rtl else glyph_ids
        self.shown = b"<" + b"".join(struct.pack(">H", g) for g, _ in order_ids).hex().encode() + b"> Tj"
        self.width = round(sum(a for _, a in glyph_ids) * size / upem, 2)
        self.y = y

    def content(self, name):
        return b"BT /%s %.2f Tf 40 %.2f Td " % (name.encode(), self.size, self.y) + self.shown + b" ET"


def main():
    argv = sys.argv[1:]
    if len(argv) >= 3 and argv[1].endswith('.ttf') and argv[2].endswith('.pdf'):
        regular_path, bold_path, out = argv[0], argv[1], argv[2]
        runs = []
        for i, (size, weight, face) in enumerate(PAIR):
            path = bold_path if face == "Bold" else regular_path
            runs.append(Run(path, TEXT, size, 120.0 - i * 60.0, weight, f"{out}.{weight}.subset.ttf"))
    else:
        font_path, out = argv[0], argv[1]
        text = argv[2] if len(argv) > 2 else TEXT
        runs = [Run(font_path, text, SIZE, 100.0, "Bold", out + ".subset.ttf")]

    objs = []
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    # Object 4 is the content stream, 5.. are the fonts, four objects each, in run order.
    font_refs = b" ".join(b"/F%d %d 0 R" % (i + 1, 5 + 4 * i) for i in range(len(runs)))
    objs.append(
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 400 200] /Resources << /Font << " + font_refs + b" >> >> /Contents 4 0 R >>"
    )
    content = b"\n".join(run.content("F%d" % (i + 1)) for i, run in enumerate(runs))
    objs.append(b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream")

    for i, run in enumerate(runs):
        base = 5 + 4 * i
        descendant, type0, descriptor, fontfile, tounicode = base + 1, base, base + 2, base + 3, base + 4
        objs.append(
            b"<< /Type /Font /Subtype /Type0 /BaseFont /BCDEEE+10 /Encoding /Identity-H /DescendantFonts [%d 0 R] /ToUnicode %d 0 R >>"
            % (descendant, tounicode)
        )
        objs.append(
            b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /BCDEEE+10 /CIDSystemInfo "
            b"<< /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /FontDescriptor %d 0 R "
            b"/CIDToGIDMap /Identity /DW 600 /W [" % descriptor
            + b" ".join(b"%d [%d]" % (g, w) for g, w in run.widths)
            + b"] >>"
        )
        objs.append(
            b"<< /Type /FontDescriptor /FontName /BCDEEE+10 /Flags 4 /FontBBox [0 -400 1200 1000] "
            b"/ItalicAngle 0 /Ascent 900 /Descent -300 /CapHeight 700 /StemV 80 /FontFile2 %d 0 R >>" % fontfile
        )
        objs.append(b"<< /Length %d /Length1 %d >>\nstream\n" % (len(run.font_bytes), len(run.font_bytes)) + run.font_bytes + b"\nendstream")
        lines = [b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap",
                 b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
                 b"/CMapName /Adobe-Identity-UCS def /CMapType 2 def",
                 b"1 begincodespacerange <0000> <FFFF> endcodespacerange"]
        entries = [b"<%04X> <%04X>" % (g, code) for g, code in run.entries]
        lines.append(b"%d beginbfchar" % len(entries))
        lines += entries
        lines.append(b"endbfchar endcmap CMapName currentdict /CMap defineresource pop end end")
        tounicode_bytes = b"\n".join(lines)
        objs.append(b"<< /Length %d >>\nstream\n" % len(tounicode_bytes) + tounicode_bytes + b"\nendstream")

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
    print("wrote", out, len(out_bytes), "bytes;", [(r.size, r.text) for r in runs])


if __name__ == "__main__":
    main()
