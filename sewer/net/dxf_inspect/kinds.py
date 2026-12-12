"""dxf_inspect: what a text of the drawing is - a label, a level, an invert, a diameter - and its patterns."""
import os
import re
from sewer import HOME, PKG  # noqa: F401


BASE = os.path.dirname(PKG)                                             # the repository folder


OUT_DIR = os.path.join(HOME, "output", "dxf_inspect")      # the command line's files


PIPE_NAME = re.compile(r"pipe|sewer|\bsw\b|^sw|main|line|nala|drain", re.I)


# 16-Nov-2026 (water, then sewer 27-Nov-2026 - a survey drawing): its power line "Ex-Utility-HT Line" and the road
# "CENTER LINE" were taken for pipes
NOT_PIPE_NAME = re.compile(r"rail|road|boundary|electric|canal|pond|text|contour|building|plot|wall|"
                           r"tree|school|temple|well|site|hatch|grid|frame|title|dim|utility|\bht\b|\blt\b|power|"
                           r"telephone|cable|\bofc\b|cent(er|re)\s*line", re.I)


OUTFALL_WORD = re.compile(r"\bSTP\b|OUT\s*FALL|\bSPS\b|\bIPS\b|\bMPS\b|\bPS\b|DISPOSAL|PUMPING|TREATMENT|"
                          r"EXIST(ING)?\s*(SEWER|MH|MANHOLE)|TRUNK", re.I)


# SEWER: an invert level (IL) is always below the GL at its manhole (user remark 22-Oct-2026: '0.05 m केवल 5 cm?
# न्यूनतम पाइप व्यास ही 15 cm है') -
IL_MIN_DEPTH_M = 0.15    # at least the smallest sewer (150 mm internal, CPHEEO; design_criteria min_diameter_mm) - less:


                         # its crown would be above the ground, so no IL (not taken);
IL_SHALLOW_M = 1.05      # less than the cover 0.9 m (CPHEEO p3-124, mandatory) + that pipe: taken, but a CHECK;


IL_MAX_DEPTH_M = 15.0    # at most this (deeper: not this manhole's IL, or a wrong text)


Z_TEXT_AGREE_M = 1.0     # Z of the lines is the ground only if within this of the GL texts (median)


LEVEL_TAG = re.compile(r"^(GL|G\.L|RL|R\.L|GROUND|ELEV|ELEVATION|LEVEL|NGL|EGL|LVL|Z)\b", re.I)


INVERT_TAG = re.compile(r"^(IL|I\.L|INV|INVERT)\b", re.I)


NUM = re.compile(r"[-+]?\d+(?:\.\d+)?")


# a label: letters, then one number or several (MH-12, MH-3-441: zone 3, manhole 441 - user report 27-Nov-2026)
ID_RE = re.compile(r"^\s*([A-Za-z]{1,8})\s*[-_ /]\s*(\d+(?:\s*[-_/]\s*\d+)*[A-Za-z]?)\s*$")


# a pipe's size or material written as a name (RCC-600, SW-250, HD-110): never a manhole's name, nor a manhole to
# cut a line at (12-Dec-2026, the water module's twin: a drawing made from a PDF writes them beside every pipe)
SIZE_PREFIX = {"DI", "HD", "HDPE", "CI", "PVC", "UPVC", "MS", "GI", "AC", "RCC", "PSC", "SW", "MDPE", "DIA", "DWC", "NP",
               "NP2", "NP3", "NP4"}


def is_size_id(v):
    """An id text ("RCC-600") that is a pipe's size or material, not a name."""
    return str(v).split("-")[0].upper() in SIZE_PREFIX


# a level, bare or with its tag - E-77.31 m and EL-77.87 m too (16-Nov-2026 in water, sewer 27-Nov-2026: two index plans
# and a key plan write the ground level so; it was not read at all)
DEC_RE = re.compile(r"^\s*(?:(GL|G\.L\.?|RL|R\.L\.?|NGL|EGL|EL|ELEV|LEVEL|TBM|E)\s*[:=.\-]?\s*)?(\d{1,4}\.\d{1,4})\s*(m|M)?\s*$")


LEVEL_SPREAD_M = 50.0    # the ground levels of one drawing lie within this (5 % to 95 %): pipe lengths do not


LEVEL_FAR_M = 25.0       # a level this far from the drawing's middle level is a typing error (777.08 for 77.708)


IL_RE = re.compile(r"^\s*(IL|I\.L\.?|INV|INVERT)\s*[:=.\-]?\s*(\d{1,4}(?:\.\d{1,3})?)\s*(m|M)?\s*$", re.I)


DIA_RE = re.compile(r"^\s*(?:dia\.?\s*|%%c\s*|\u00d8\s*)?([\d,]+(?:\.\d+)?)\s*mm\s*(?:dia\.?)?\s*$", re.I)


SLOPE_RE = re.compile(r"^\s*([\d,]+(?:\.\d+)?)\s*1\s*/\s*S\s*$|^\s*1\s*(?:in|:)\s*([\d,]+(?:\.\d+)?)\s*$", re.I)


def classify(text):
    """Kinds found in a (multi-line) text: list of (kind, value) with kind in
    id / level / invert / dia / slope_1in. 'level' = a decimal number (1-3 decimals, optional m)."""
    out = []
    for ln in re.split(r"[\r\n]+|\\P", text or ""):
        ln = ln.strip()
        if not ln:
            continue
        m = ID_RE.match(ln)
        if m:
            num = re.sub(r"\s*[-_/]\s*", "-", m.group(2))          # MH-3-441, MH 3/441: MH-3-441
            out.append(("id", f"{m.group(1).upper()}-{num}"))
            continue
        m = IL_RE.match(ln)
        if m:
            out.append(("invert", float(m.group(2))))
            continue
        m = DEC_RE.match(ln)
        if m:
            out.append(("level", float(m.group(2))))
            continue
        m = DIA_RE.match(ln)
        if m:
            out.append(("dia", float(m.group(1).replace(",", ""))))
            continue
        m = SLOPE_RE.match(ln)
        if m:
            out.append(("slope_1in", float((m.group(1) or m.group(2)).replace(",", ""))))
    return out


UNITS = {0: "unitless", 1: "inches", 2: "feet", 4: "mm", 5: "cm", 6: "m", 7: "km"}


def level_tagged(text):
    """True if a level line of the text carries its tag (EL-77.87 m, GL 82.35), False if its levels are bare numbers
    (1.20 m - on some drawings the manhole's depth), None if the text has no level (the same lines as classify)."""
    seen = None
    for ln in re.split(r"[\r\n]+|\\P", text or ""):
        ln = ln.strip()
        if not ln or ID_RE.match(ln) or IL_RE.match(ln):
            continue
        m = DEC_RE.match(ln)
        if m:
            if m.group(1):
                return True
            seen = False
    return seen
