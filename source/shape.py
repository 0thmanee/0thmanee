"""Minimal text→SVG path shaper with GPOS pair kerning (fontTools only)."""
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.varLib import instancer
import functools

class Face:
    def __init__(self, path, wght=None, opsz=None, **axes_extra):
        f = TTFont(path)
        if "fvar" in f:
            loc = {}
            axes = {a.axisTag for a in f["fvar"].axes}
            if wght and "wght" in axes: loc["wght"] = wght
            if opsz and "opsz" in axes: loc["opsz"] = opsz
            for k, v in axes_extra.items():
                if k in axes: loc[k] = v
            for a in f["fvar"].axes:
                loc.setdefault(a.axisTag, a.defaultValue)
            f = instancer.instantiateVariableFont(f, loc)
        self.f = f
        self.upm = f["head"].unitsPerEm
        self.cmap = f.getBestCmap()
        self.gs = f.getGlyphSet()
        self.hmtx = f["hmtx"]
        self._cls = []
        self.kern = self._load_kern()
        os2 = f["OS/2"]
        self.cap = getattr(os2, "sCapHeight", 0) or self.upm * .7
        self.xh = getattr(os2, "sxHeight", 0) or self.upm * .5

    def _load_kern(self):
        k = {}
        if "GPOS" not in self.f: return k
        gpos = self.f["GPOS"].table
        idx = set()
        for fr in gpos.FeatureList.FeatureRecord:
            if fr.FeatureTag == "kern": idx.update(fr.Feature.LookupListIndex)
        for li in idx:
            lk = gpos.LookupList.Lookup[li]
            subs = lk.SubTable
            for st in subs:
                if lk.LookupType == 9: st = st.ExtSubTable
                if getattr(st, "LookupType", 2) != 2 and lk.LookupType != 9: pass
                if not hasattr(st, "Format"): continue
                if st.Format == 1:
                    cov = st.Coverage.glyphs
                    for i, g1 in enumerate(cov):
                        for pvr in st.PairSet[i].PairValueRecord:
                            v = pvr.Value1.XAdvance if pvr.Value1 and hasattr(pvr.Value1, "XAdvance") else 0
                            if v: k.setdefault((g1, pvr.SecondGlyph), v)
                elif st.Format == 2:
                    cov = st.Coverage.glyphs
                    c1 = st.ClassDef1.classDefs; c2 = st.ClassDef2.classDefs
                    self._cls.append((set(cov), c1, c2, st.Class1Record))
        return k

    def pair(self, a, b):
        if (a, b) in self.kern: return self.kern[(a, b)]
        for cov, c1, c2, recs in self._cls:
            if a in cov:
                r = recs[c1.get(a, 0)].Class2Record[c2.get(b, 0)]
                v = getattr(r.Value1, "XAdvance", 0) if r.Value1 else 0
                if v: return v
                return 0
        return 0

    def gname(self, ch):
        return self.cmap.get(ord(ch)) or self.cmap.get(ord("?"))

    def width(self, text, size, track=0):
        s = size / self.upm; x = 0; prev = None
        for ch in text:
            g = self.gname(ch)
            if prev: x += self.pair(prev, g)
            x += self.hmtx[g][0] + track * self.upm / 1000
            prev = g
        return x * s

    def glyphs(self, text, x, y, size, track=0):
        """yield (char, path_d, x_left, advance_px) per glyph."""
        s = size / self.upm; cx = 0; prev = None
        for ch in text:
            g = self.gname(ch)
            if prev: cx += self.pair(prev, g)
            pen = SVGPathPen(self.gs, ntos=lambda v: ("%.1f" % v).rstrip("0").rstrip("."))
            tp = TransformPen(pen, (s, 0, 0, -s, x + cx * s, y))
            self.gs[g].draw(tp)
            adv = self.hmtx[g][0] + track * self.upm / 1000
            yield ch, pen.getCommands(), x + cx * s, adv * s
            cx += adv
            prev = g

    def path(self, text, x, y, size, track=0, anchor="start"):
        if anchor != "start":
            w = self.width(text, size, track)
            x -= w if anchor == "end" else w / 2
        return " ".join(d for _, d, _, _ in self.glyphs(text, x, y, size, track) if d)

    def wrap(self, text, size, maxw, track=0):
        words = text.split(" "); lines = []; cur = ""
        for wd in words:
            t = (cur + " " + wd).strip()
            if self.width(t, size, track) <= maxw or not cur: cur = t
            else: lines.append(cur); cur = wd
        if cur: lines.append(cur)
        return lines
