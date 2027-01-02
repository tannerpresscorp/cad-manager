# CF Industries Admin Building - FOUNDATION DATUMS  (Dynamo PythonNet3, Revit 2027)
#
# Source: 2026-12-16_Foundation Design.pdf (35% SD). See source_drawings/drawing_record.md.
#
# Creates or updates, in the open project:
#   LEVELS  from A200 / A300 (finish floor 0 ft = site elevation 14.00 ft).
#   GRIDS   1-21 from the A120 top dimension string (grid = column centreline).
#   GRIDS   A-Q from spacings confirmed by Matthew (A120 + markup 251216-SD-1.0).
#
# Stable keys: every element this script owns carries a source key in extensible storage
# (schema CFAdmin_SourceKey). A rerun finds its own elements by key and moves or renames them
# to match the tables below, so it never duplicates them. Elements without a key are never
# touched, except one template level at 0 ft that is adopted as Finish Floor (see LEVELS).
#
# Units: drawing values are feet-inches, written here as (feet, inches). Revit internal units
# are decimal feet; ft() converts explicitly.
#
# This file is the source. The Python node in Scripts/Foundation_Datums.dyn holds a copy:
# edit here, then sync the .dyn. It contains no double quotes or backslashes on purpose, so
# the .dyn copy is this text with newlines escaped.
#
# OUT returns the log; lines starting FAIL or WARN need reading. The log is also written to
# foundation_datums_log.txt in LOG_DIR.
import clr
import os
import traceback

clr.AddReference('System')
from System import Guid, String

clr.AddReference('RevitServices')
from RevitServices.Persistence import DocumentManager
from RevitServices.Transactions import TransactionManager
clr.AddReference('RevitAPI')
from Autodesk.Revit.DB import (FilteredElementCollector, Level, Grid, Line, XYZ,
                               ElementTransformUtils)
from Autodesk.Revit.DB.ExtensibleStorage import (Schema, SchemaBuilder, Entity,
                                                 AccessLevel)

doc = DocumentManager.Instance.CurrentDBDocument

NL = chr(10)
LOG_DIR = os.path.join(os.environ.get('USERPROFILE', ''), 'Documents', 'Workspace',
                       'CAD_Manager', 'Scripts')

# ---- stable-key schema ------------------------------------------------------------------
SCHEMA_GUID = Guid('5f0c2e7a-3b1d-4c8e-9a6f-2d4b7e1c9a30')
SCHEMA_NAME = 'CFAdmin_SourceKey'
FIELD = 'SourceKey'


def ft(feet, inches=0.0):
    # Feet + inches to Revit internal decimal feet.
    return float(feet) + float(inches) / 12.0


# ---- LEVELS: (key, name, elevation) ------------------------------------------------------
# Sheet refs: A200 exterior elevations, A300 building sections.
# T.O. foundation is deliberately absent: no structural sheet gives it (sizes TBD).
LEVELS = [
    ('LVL-FF',   '00 - Finish Floor',       ft(0)),    # A200, A300; site 14.00 ft (AS100)
    ('LVL-TORD', '01 - T.O. Roof Deck',     ft(15)),   # A200, A300
    ('LVL-TOLP', '02 - T.O. Low Parapet',   ft(17)),   # A200, A300
    ('LVL-TOP',  '03 - T.O. Parapet',       ft(18)),   # A200
    ('LVL-TOHP', '04 - T.O. High Parapet',  ft(25)),   # A200
]
# A template level at this elevation with no key is adopted (renamed + keyed) as Finish
# Floor instead of creating a duplicate level at 0 ft.
ADOPT_TEMPLATE_LEVEL_FOR = 'LVL-FF'

# ---- GRIDS 1-21: bay spacings from A120 (top dimension string), grid 1 at x = 0 ----------
BAYS = [
    (14, 4), (6, 5), (28, 1), (11, 1.5), (14, 10), (6, 0), (1, 1.5), (12, 4), (9, 11),
    (9, 9), (6, 1.25), (2, 1), (11, 8), (13, 9), (2, 1), (11, 8), (5, 11), (10, 10),
    (1, 8), (13, 3.25),
]
# A120: 195 ft 10 in overall, less 1 ft 5.25 in each end = 192 ft 11.5 in grid 1 to 21.
EXPECTED_1_TO_21 = ft(192, 11.5)

# ---- GRIDS A-Q: spacings north to south, as given by Matthew 2027-01-01 from A120 + markup --
# C-D is 5 ft 7 in as given, not the 5 ft 6.5 in in the A120 text, so A to P is 119 ft 0 in,
# 0.5 in longer than A120 implies (121 ft 10 in less 1 ft 5.25 in each end). Kept on purpose.
# Q comes from the markup (251216-SD-1.0) and lies outside the A120 overall depth.
ROWS = [
    ('A', 'B', 8, 0), ('B', 'C', 11, 10), ('C', 'D', 5, 7), ('D', 'E', 4, 2),
    ('E', 'F', 4, 10), ('F', 'G', 0, 7), ('G', 'H', 4, 8), ('H', 'I', 14, 1),
    ('I', 'J', 15, 3), ('J', 'K', 6, 8), ('K', 'L', 3, 1), ('L', 'M', 13, 7),
    ('M', 'N', 3, 7), ('N', 'O', 13, 1), ('O', 'P', 10, 0), ('P', 'Q', 4, 4),
]
EXPECTED_A_TO_P = ft(119, 0)      # as confirmed, 0.5 in over A120
A120_A_TO_P = ft(118, 11.5)       # what A120 overall implies; logged for the record
# Grid Q is at y = 0; grid A is north of it. Numbered grids keep their existing length
# (y -10 ft to 131 ft 10 in), which covers A and Q with overhang.
Y_SOUTH = ft(0)
Y_NORTH = ft(121, 10)
OVERHANG = ft(10)

log = []
counts = {}


def say(m):
    log.append(str(m))


def tally(k):
    counts[k] = counts.get(k, 0) + 1


def fmt(v):
    # Decimal feet to ft-in text for the log.
    sign = '-' if v < 0 else ''
    v = abs(v)
    f = int(v)
    i = round((v - f) * 12.0, 3)
    if i >= 12.0:
        f, i = f + 1, 0.0
    return '%s%d ft %g in' % (sign, f, i)


# ---- stable keys --------------------------------------------------------------------------
def get_schema():
    s = Schema.Lookup(SCHEMA_GUID)
    if s is not None:
        return s
    b = SchemaBuilder(SCHEMA_GUID)
    b.SetSchemaName(SCHEMA_NAME)
    b.SetReadAccessLevel(AccessLevel.Public)
    b.SetWriteAccessLevel(AccessLevel.Public)
    b.AddSimpleField(FIELD, String)
    return b.Finish()


def key_of(elem, schema):
    ent = elem.GetEntity(schema)
    if ent is None or not ent.IsValid():
        return None
    return ent.Get[String](FIELD)


def set_key(elem, schema, key):
    ent = Entity(schema)
    ent.Set[String](FIELD, key)
    elem.SetEntity(ent)


def keyed(cls, schema):
    out = {}
    for e in FilteredElementCollector(doc).OfClass(cls):
        k = key_of(e, schema)
        if k:
            if k in out:
                say('WARN  duplicate key %s on ids %s and %s' % (k, out[k].Id, e.Id))
            out[k] = e
    return out


def set_name(elem, name):
    if elem.Name == name:
        return
    try:
        elem.Name = name
    except Exception:
        say('FAIL  could not name id %s as %s: name probably in use by another element'
            % (elem.Id, name))
        tally('failures')


# ---- levels -------------------------------------------------------------------------------
def step_levels(schema):
    say('')
    say('== LEVELS')
    mine = keyed(Level, schema)
    for key, name, elev in LEVELS:
        lv = mine.get(key)
        if lv is None and key == ADOPT_TEMPLATE_LEVEL_FOR:
            for cand in FilteredElementCollector(doc).OfClass(Level):
                if key_of(cand, schema) is None and abs(cand.Elevation - elev) < 1e-6:
                    lv = cand
                    say('  adopt  template level %s (id %s) as %s' % (cand.Name, cand.Id, name))
                    set_key(lv, schema, key)
                    tally('levels adopted')
                    break
        if lv is None:
            lv = Level.Create(doc, elev)
            set_key(lv, schema, key)
            set_name(lv, name)
            say('  create %-24s %s' % (name, fmt(elev)))
            tally('levels created')
            continue
        changed = []
        if abs(lv.Elevation - elev) > 1e-6:
            lv.Elevation = elev
            changed.append('elevation')
        if lv.Name != name:
            set_name(lv, name)
            changed.append('name')
        note = (' (' + ', '.join(changed) + ')') if changed else ''
        say('  %s %-24s %s%s' % ('update' if changed else 'ok    ', name, fmt(elev), note))
        tally('levels updated' if changed else 'levels unchanged')

    for l in FilteredElementCollector(doc).OfClass(Level):
        if key_of(l, schema) is None:
            say('  NOTE  unkeyed level %s at %s left as is; delete it by hand if unused'
                % (l.Name, fmt(l.Elevation)))


# ---- grids --------------------------------------------------------------------------------
def grid_xs():
    xs = [0.0]
    for f, i in BAYS:
        xs.append(xs[-1] + ft(f, i))
    return xs


def step_grids(schema):
    say('')
    say('== GRIDS 1-21')
    xs = grid_xs()
    total = xs[-1]
    if abs(total - EXPECTED_1_TO_21) > 1.0 / 192.0:   # 1/16 in
        say('FAIL  bays sum to %s, A120 gives %s. Nothing placed.'
            % (fmt(total), fmt(EXPECTED_1_TO_21)))
        tally('failures')
        return
    say('  check  grid 1 to 21 = %s (A120: 192 ft 11.5 in)' % fmt(total))

    mine = keyed(Grid, schema)
    taken = set(g.Name for g in FilteredElementCollector(doc).OfClass(Grid)
                if key_of(g, schema) is None)
    # Lines run south to north so the grid head (end point) sits at the north end, matching
    # the office standard (bubbles at top). Per-view bubble visibility is set on the sheet.
    y0, y1 = Y_SOUTH - OVERHANG, Y_NORTH + OVERHANG
    for n, x in enumerate(xs):
        name = str(n + 1)
        key = 'GRID-%s' % name
        g = mine.get(key)
        if g is None:
            if name in taken:
                say('FAIL  grid %s: an unkeyed grid already uses that name. Rename or delete'
                    ' it, then rerun.' % name)
                tally('failures')
                continue
            g = Grid.Create(doc, Line.CreateBound(XYZ(x, y0, 0), XYZ(x, y1, 0)))
            set_key(g, schema, key)
            set_name(g, name)
            say('  create grid %-3s x = %s' % (name, fmt(x)))
            tally('grids created')
            continue
        cur_x = g.Curve.GetEndPoint(0).X
        changed = []
        if abs(cur_x - x) > 1e-6:
            ElementTransformUtils.MoveElement(doc, g.Id, XYZ(x - cur_x, 0, 0))
            changed.append('moved %s' % fmt(x - cur_x))
        if g.Name != name:
            set_name(g, name)
            changed.append('renamed')
        note = (' (' + ', '.join(changed) + ')') if changed else ''
        say('  %s grid %-3s x = %s%s' % ('update' if changed else 'ok    ', name, fmt(x), note))
        tally('grids updated' if changed else 'grids unchanged')



def row_ys():
    # Returns [(name, y)] from A (north) to Q (y = 0).
    total = sum(ft(f, i) for _a, _b, f, i in ROWS)
    out = [(ROWS[0][0], total)]
    y = total
    for _a, b, f, i in ROWS:
        y -= ft(f, i)
        out.append((b, y))
    return out


def step_rows(schema):
    say('')
    say('== GRIDS A-Q')
    ys = row_ys()
    by = dict(ys)
    a_to_p = by['A'] - by['P']
    if abs(a_to_p - EXPECTED_A_TO_P) > 1.0 / 192.0:
        say('FAIL  A to P sums to %s, confirmed value is %s. Nothing placed.'
            % (fmt(a_to_p), fmt(EXPECTED_A_TO_P)))
        tally('failures')
        return
    say('  check  grid A to P = %s (confirmed; A120 implies %s)'
        % (fmt(a_to_p), fmt(A120_A_TO_P)))
    say('  check  grid P to Q = %s (markup only)' % fmt(by['P'] - by['Q']))

    x_east = grid_xs()[-1]
    mine = keyed(Grid, schema)
    taken = set(g.Name for g in FilteredElementCollector(doc).OfClass(Grid)
                if key_of(g, schema) is None)
    # Lines run west to east so the grid head (end point) sits at the east end, matching
    # the office standard (bubbles at right).
    x0, x1 = -OVERHANG, x_east + OVERHANG
    for name, y in ys:
        key = 'GRID-%s' % name
        g = mine.get(key)
        if g is None:
            if name in taken:
                say('FAIL  grid %s: an unkeyed grid already uses that name. Rename or delete'
                    ' it, then rerun.' % name)
                tally('failures')
                continue
            g = Grid.Create(doc, Line.CreateBound(XYZ(x0, y, 0), XYZ(x1, y, 0)))
            set_key(g, schema, key)
            set_name(g, name)
            say('  create grid %-3s y = %s' % (name, fmt(y)))
            tally('grids created')
            continue
        cur_y = g.Curve.GetEndPoint(0).Y
        changed = []
        if abs(cur_y - y) > 1e-6:
            ElementTransformUtils.MoveElement(doc, g.Id, XYZ(0, y - cur_y, 0))
            changed.append('moved %s' % fmt(y - cur_y))
        if g.Name != name:
            set_name(g, name)
            changed.append('renamed')
        note = (' (' + ', '.join(changed) + ')') if changed else ''
        say('  %s grid %-3s y = %s%s' % ('update' if changed else 'ok    ', name, fmt(y), note))
        tally('grids updated' if changed else 'grids unchanged')


# ---- run ----------------------------------------------------------------------------------
def run():
    if doc.IsFamilyDocument:
        say('ABORT a family document is open. Open the project first.')
        return
    say('PROJECT: %s' % doc.Title)
    schema = get_schema()
    for name, fn in (('levels', step_levels), ('grids', step_grids), ('rows', step_rows)):
        try:
            fn(schema)
        except Exception:
            say('FAIL %s:' % name)
            say(traceback.format_exc())
            tally('failures')
    say('')
    summary = ', '.join('%s %d' % (k, v) for k, v in sorted(counts.items()))
    say('SUMMARY: ' + (summary or 'nothing to do'))


try:
    TransactionManager.Instance.EnsureInTransaction(doc)
    run()
    TransactionManager.Instance.TransactionTaskDone()
except Exception:
    say('FAIL transaction:')
    say(traceback.format_exc())
    try:
        TransactionManager.Instance.ForceCloseTransaction()
    except Exception:
        pass

try:
    with open(os.path.join(LOG_DIR, 'foundation_datums_log.txt'), 'w') as fh:
        fh.write(NL.join(log))
except Exception as exc:
    say('WARN could not write log file: %s' % exc)

OUT = NL.join(log)
