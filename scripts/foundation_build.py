# CF Industries Admin Building - FOUNDATION BUILD  (Dynamo PythonNet3, Revit 2027)
#
# Creates or updates, in the open project, on level 00 - Finish Floor (top of slab 0 ft):
#   SLAB         structural foundation slab, 6 in thick (Matthew 2027-01-01), top at 0 ft.
#   EDGE BEAM    detail A, 1 ft 6 in x 1 ft 6 in, outer face flush with the slab edge.
#   GRADE BEAMS  detail B, 1 ft 6 in x 1 ft 6 in, on every grid line inside the outline
#                (Matthew 2027-01-01, overriding the markup note to remove interior beams).
# Piles and pile caps are not drawn (Matthew 2027-01-01).
# The model has since been edited by hand; see REBUILD and model_is_hand_edited below.
#
# Needs Foundation_Datums.dyn to have run first: grid positions are read from the model grids
# by name, so this script never holds a second copy of the grid spacings.
#
# OUTLINE below is traced by Claude from the markup plan (251216-SD-1.0) at low resolution and
# is NOT confirmed. Each slab edge sits EDGE_OFFSET outside its grid line (A120 end dimension).
# Correct the OUTLINE table and rerun: keyed elements update in place, stale ones are deleted.
#
# Stable keys: same extensible-storage schema as foundation_datums.py (CFAdmin_SourceKey).
#   SLAB           the slab
#   EB-n           edge beam along outline edge n
#   GB-g-n         grade beam segment n on grid g
# Keyed elements whose key is no longer produced are deleted. Unkeyed elements are never touched.
#
# This file is the source. The Python node in Scripts/Foundation_Build.dyn holds a copy:
# edit here, then sync the .dyn. No double quotes or backslashes, on purpose.
#
# OUT returns the log; read FAIL and WARN lines. Also written to foundation_build_log.txt.
import clr
import os
import traceback

clr.AddReference('System')
from System import Guid, String
from System.Collections.Generic import List

clr.AddReference('RevitServices')
from RevitServices.Persistence import DocumentManager
from RevitServices.Transactions import TransactionManager
clr.AddReference('RevitAPI')
from Autodesk.Revit.DB import (FilteredElementCollector, Level, Grid, Line, XYZ, CurveLoop,
                               Floor, FloorType, FamilySymbol, Family, BuiltInCategory,
                               BuiltInParameter, ElementId)
from Autodesk.Revit.DB.Structure import StructuralType
from Autodesk.Revit.DB.ExtensibleStorage import (Schema, SchemaBuilder, Entity,
                                                 AccessLevel)

doc = DocumentManager.Instance.CurrentDBDocument

NL = chr(10)
LOG_DIR = os.path.join(os.environ.get('USERPROFILE', ''), 'Documents', 'Workspace',
                       'CAD_Manager', 'Scripts')

SCHEMA_GUID = Guid('5f0c2e7a-3b1d-4c8e-9a6f-2d4b7e1c9a30')
SCHEMA_NAME = 'CFAdmin_SourceKey'
FIELD = 'SourceKey'


def ft(feet, inches=0.0):
    # Feet + inches to Revit internal decimal feet.
    return float(feet) + float(inches) / 12.0


# ---- inputs -------------------------------------------------------------------------------
LEVEL_KEY = 'LVL-FF'
SLAB_THICKNESS = ft(0, 6)
SLAB_TYPE_NAME = 'CF Foundation Slab 6in'
EDGE_W, EDGE_H = ft(1, 6), ft(1, 6)          # detail A
GRADE_W, GRADE_H = ft(1, 6), ft(1, 6)        # detail B
EDGE_TYPE_NAME = 'CF Edge Beam 18x18'
GRADE_TYPE_NAME = 'CF Grade Beam 18x18'
BEAM_FAMILY_FILE = 'Concrete-Rectangular Beam.rfa'
BEAM_FAMILY_NAME = 'Concrete-Rectangular Beam'
EDGE_OFFSET = ft(1, 5.25)                    # slab edge outside its grid line (A120)
# Since the first run: the slab is redrawn as a structural floor, beams removed on the
# structural engineer's instruction, others redrawn by hand (Matthew 2027-01-01).
# False: report duplicate keys and stop if already built. True: rebuild from OUTLINE.
REBUILD = False

# Slab outline as grid intersections (numbered grid, lettered grid), traced, UNCONFIRMED.
OUTLINE = [
    ('1', 'A'), ('5', 'A'), ('5', 'G'), ('12', 'G'), ('12', 'C'), ('21', 'C'),
    ('21', 'N'), ('20', 'N'), ('20', 'O'), ('10', 'O'), ('10', 'Q'), ('7', 'Q'),
    ('7', 'P'), ('1', 'P'),
]

log = []
counts = {}


def say(m):
    log.append(str(m))


def tally(k):
    counts[k] = counts.get(k, 0) + 1


def fmt(v):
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


def keyed_in(collector, schema):
    out = {}
    for e in collector:
        k = key_of(e, schema)
        if k:
            out[k] = e
    return out


# ---- geometry helpers ---------------------------------------------------------------------
def grid_positions(schema):
    # {name: coordinate}: x for numbered grids, y for lettered grids, read from the model.
    pos = {}
    for g in FilteredElementCollector(doc).OfClass(Grid):
        k = key_of(g, schema)
        if not k or not k.startswith('GRID-'):
            continue
        p0 = g.Curve.GetEndPoint(0)
        p1 = g.Curve.GetEndPoint(1)
        if abs(p0.X - p1.X) < 1e-6:
            pos[g.Name] = p0.X
        else:
            pos[g.Name] = p0.Y
    return pos


def area(pts):
    a = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        a += x0 * y1 - x1 * y0
    return a / 2.0


def offset_polygon(pts, d):
    # Offsets a counter-clockwise polygon outward by d (inward if d < 0).
    n = len(pts)
    lines = []
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        ln = (dx * dx + dy * dy) ** 0.5
        nx, ny = dy / ln, -dx / ln
        lines.append(((x0 + nx * d, y0 + ny * d), (dx, dy)))
    out = []
    for i in range(n):
        (px, py), (ax, ay) = lines[i - 1]
        (qx, qy), (bx, by) = lines[i]
        den = ax * by - ay * bx
        if abs(den) < 1e-9:
            out.append((qx, qy))
            continue
        t = ((qx - px) * by - (qy - py) * bx) / den
        out.append((px + ax * t, py + ay * t))
    return out


def clip_axis_line(pts, vertical, c):
    # Segments of the line x = c (vertical) or y = c inside polygon pts, as (start, end).
    hits = []
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        if vertical:
            lo, hi = min(x0, x1), max(x0, x1)
            if abs(y1 - y0) < 1e-9 and lo <= c < hi:
                hits.append(y0)
        else:
            lo, hi = min(y0, y1), max(y0, y1)
            if abs(x1 - x0) < 1e-9 and lo <= c < hi:
                hits.append(x0)
    hits.sort()
    return [(hits[k], hits[k + 1]) for k in range(0, len(hits) - 1, 2)]


# ---- types --------------------------------------------------------------------------------
def find_family_file():
    roots = []
    try:
        for kv in doc.Application.GetLibraryPaths():
            roots.append(kv.Value)
    except Exception:
        pass
    roots.append(os.path.join('C:' + os.sep, 'ProgramData', 'Autodesk', 'RVT 2027', 'Libraries'))
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        for dirpath, _dirs, files in os.walk(root):
            if BEAM_FAMILY_FILE in files:
                return os.path.join(dirpath, BEAM_FAMILY_FILE)
    return None


def beam_family():
    for f in FilteredElementCollector(doc).OfClass(Family):
        if f.Name == BEAM_FAMILY_NAME:
            return f
    path = find_family_file()
    if path is None:
        say('FAIL  %s not found in the Revit library paths. Load it by hand (Insert > Load'
            ' Family), then rerun.' % BEAM_FAMILY_FILE)
        tally('failures')
        return None
    doc.LoadFamily(path)
    say('  load   %s' % path)
    tally('families loaded')
    for f in FilteredElementCollector(doc).OfClass(Family):
        if f.Name == BEAM_FAMILY_NAME:
            return f
    say('FAIL  loaded %s but found no family named %s' % (path, BEAM_FAMILY_NAME))
    tally('failures')
    return None


def set_len_param(elem, names, value):
    for n in names:
        p = elem.LookupParameter(n)
        if p is not None and not p.IsReadOnly:
            p.Set(value)
            return True
    return False


def beam_type(fam, name, w, h):
    syms = [doc.GetElement(i) for i in fam.GetFamilySymbolIds()]
    for s in syms:
        if s.Name == name:
            t = s
            break
    else:
        t = syms[0].Duplicate(name)
        say('  type   %s created' % name)
        tally('types created')
    ok_w = set_len_param(t, ['b', 'Width'], w)
    ok_h = set_len_param(t, ['h', 'Height', 'Depth'], h)
    if not (ok_w and ok_h):
        say('WARN  %s: could not set width/depth parameters (b/h not found)' % name)
    if not t.IsActive:
        t.Activate()
    return t


def slab_type():
    for ft_ in FilteredElementCollector(doc).OfClass(FloorType):
        if ft_.Name == SLAB_TYPE_NAME:
            return ft_
    base = None
    for ft_ in FilteredElementCollector(doc).OfClass(FloorType):
        if ft_.IsFoundationSlab:
            base = ft_
            break
    if base is None:
        say('FAIL  no foundation slab type in the project to copy from')
        tally('failures')
        return None
    t = base.Duplicate(SLAB_TYPE_NAME)
    cs = t.GetCompoundStructure()
    if cs is not None and cs.LayerCount == 1:
        cs.SetLayerWidth(0, SLAB_THICKNESS)
        t.SetCompoundStructure(cs)
    else:
        say('WARN  %s copied from %s; layer count is not 1, thickness not set'
            % (SLAB_TYPE_NAME, base.Name))
    say('  type   %s created from %s' % (SLAB_TYPE_NAME, base.Name))
    tally('types created')
    return t


# ---- hand-edit guard ----------------------------------------------------------------------
def model_is_hand_edited(built, schema):
    # built: {key: element} for every keyed beam and floor already in the model.
    # Rules (Matthew 2027-01-01): the model as it stands is the approved design.
    #   - the slab is a structural floor drawn by hand, not the keyed SLAB: not an edit to undo
    #   - fewer keyed beams than OUTLINE makes: structural engineer's instruction, keep
    #   - unkeyed beams: acceptable, never touched
    #   - duplicate keys (a copy of a keyed beam carries its key): reported, not fixed
    # So any earlier build means stop: a rerun would restore what was removed on purpose.
    seen = {}
    for bic in (BuiltInCategory.OST_StructuralFraming, BuiltInCategory.OST_Floors):
        for e in FilteredElementCollector(doc).OfCategory(bic).WhereElementIsNotElementType():
            k = key_of(e, schema)
            if k:
                seen.setdefault(k, []).append(e.Id)
    dups = sorted(k for k, ids in seen.items() if len(ids) > 1)
    for k in dups:
        say('WARN  duplicate key %s on elements %s' % (k, ', '.join(str(i) for i in seen[k])))
        tally('duplicate keys')
    say('  found  %d keyed elements, %d duplicate keys' % (len(seen), len(dups)))
    return len(built) > 0


# ---- build --------------------------------------------------------------------------------
def build(schema):
    levels = keyed_in(FilteredElementCollector(doc).OfClass(Level), schema)
    level = levels.get(LEVEL_KEY)
    if level is None:
        say('FAIL  level %s not found. Run Foundation_Datums.dyn first.' % LEVEL_KEY)
        tally('failures')
        return
    pos = grid_positions(schema)
    missing = sorted(set(a for a, _b in OUTLINE) | set(b for _a, b in OUTLINE))
    missing = [m for m in missing if m not in pos]
    if missing:
        say('FAIL  grids missing from the model: %s. Run Foundation_Datums.dyn first.'
            % ', '.join(missing))
        tally('failures')
        return

    built = keyed_in(FilteredElementCollector(doc).OfCategory(
        BuiltInCategory.OST_StructuralFraming).WhereElementIsNotElementType(), schema)
    built.update(keyed_in(FilteredElementCollector(doc).OfClass(Floor), schema))
    if built and not REBUILD and model_is_hand_edited(built, schema):
        say('STOP  foundation already built and approved as drawn; nothing changed. Set'
            ' REBUILD = True to rebuild from OUTLINE (removed beams come back, edits are lost).')
        tally('stopped')
        return

    grid_pts = [(pos[a], pos[b]) for a, b in OUTLINE]
    if area(grid_pts) < 0:
        grid_pts.reverse()
    slab_pts = offset_polygon(grid_pts, EDGE_OFFSET)
    eb_pts = offset_polygon(slab_pts, -EDGE_W / 2.0)
    say('  outline  %d corners, slab area %.1f sf (traced, unconfirmed)'
        % (len(slab_pts), area(slab_pts)))

    produced = set()

    # -- slab
    say('')
    say('== SLAB')
    stype = slab_type()
    floors = keyed_in(FilteredElementCollector(doc).OfClass(Floor), schema)
    if stype is not None:
        slab = floors.get('SLAB')
        want = area(slab_pts)
        if slab is not None:
            p = slab.get_Parameter(BuiltInParameter.HOST_AREA_COMPUTED)
            have = p.AsDouble() if p else -1
            if abs(have - want) > 0.01 or slab.GetTypeId() != stype.Id:
                doc.Delete(slab.Id)
                slab = None
                say('  replace slab (outline or type changed)')
        if slab is None:
            loop = CurveLoop()
            for i in range(len(slab_pts)):
                x0, y0 = slab_pts[i]
                x1, y1 = slab_pts[(i + 1) % len(slab_pts)]
                loop.Append(Line.CreateBound(XYZ(x0, y0, 0), XYZ(x1, y1, 0)))
            loops = List[CurveLoop]()
            loops.Add(loop)
            slab = Floor.Create(doc, loops, stype.Id, level.Id)
            set_key(slab, schema, 'SLAB')
            say('  create slab %s, %.1f sf, top at 0 ft' % (SLAB_TYPE_NAME, want))
            tally('slabs created')
        else:
            say('  ok     slab %.1f sf' % want)
            tally('slabs unchanged')
        produced.add('SLAB')

    # -- beams
    fam = beam_family()
    if fam is None:
        return
    etype = beam_type(fam, EDGE_TYPE_NAME, EDGE_W, EDGE_H)
    gtype = beam_type(fam, GRADE_TYPE_NAME, GRADE_W, GRADE_H)
    beams = keyed_in(FilteredElementCollector(doc).OfCategory(
        BuiltInCategory.OST_StructuralFraming).WhereElementIsNotElementType(), schema)

    jobs = []
    for i in range(len(eb_pts)):
        jobs.append(('EB-%d' % (i + 1), etype, eb_pts[i], eb_pts[(i + 1) % len(eb_pts)]))
    for name, c in sorted(pos.items(), key=lambda kv: kv[0]):
        vertical = name.isdigit()
        for n, (s, e) in enumerate(clip_axis_line(eb_pts, vertical, c)):
            a, b = ((c, s), (c, e)) if vertical else ((s, c), (e, c))
            jobs.append(('GB-%s-%d' % (name, n + 1), gtype, a, b))

    say('')
    say('== BEAMS')
    for key, sym, (ax, ay), (bx, by) in jobs:
        line = Line.CreateBound(XYZ(ax, ay, 0), XYZ(bx, by, 0))
        inst = beams.get(key)
        if inst is None:
            inst = doc.Create.NewFamilyInstance(line, sym, level, StructuralType.Beam)
            set_key(inst, schema, key)
            tally('beams created')
        else:
            changed = False
            cur = inst.Location.Curve
            if (cur.GetEndPoint(0).DistanceTo(line.GetEndPoint(0)) > 1e-6 or
                    cur.GetEndPoint(1).DistanceTo(line.GetEndPoint(1)) > 1e-6):
                inst.Location.Curve = line
                changed = True
            if inst.GetTypeId() != sym.Id:
                inst.ChangeTypeId(sym.Id)
                changed = True
            tally('beams updated' if changed else 'beams unchanged')
        produced.add(key)
    say('  %d edge beam segments, %d grade beam segments'
        % (len([j for j in jobs if j[0].startswith('EB-')]),
           len([j for j in jobs if j[0].startswith('GB-')])))

    # Grid lines closer to each other, or to the edge beam, than one beam width overlap.
    xs = sorted(v for k, v in pos.items() if k.isdigit())
    ys = sorted(v for k, v in pos.items() if not k.isdigit())
    for axis, vals in (('numbered', xs), ('lettered', ys)):
        for i in range(len(vals) - 1):
            if vals[i + 1] - vals[i] < GRADE_W:
                say('WARN  %s grids %s apart: their grade beams overlap'
                    % (axis, fmt(vals[i + 1] - vals[i])))

    # -- stale keyed elements
    for coll in (beams, floors):
        for k, e in coll.items():
            if (k == 'SLAB' or k.startswith('EB-') or k.startswith('GB-')) and k not in produced:
                doc.Delete(e.Id)
                say('  delete stale %s' % k)
                tally('stale deleted')


def run():
    if doc.IsFamilyDocument:
        say('ABORT a family document is open. Open the project first.')
        return
    say('PROJECT: %s' % doc.Title)
    try:
        build(get_schema())
    except Exception:
        say('FAIL build:')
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
    with open(os.path.join(LOG_DIR, 'foundation_build_log.txt'), 'w') as fh:
        fh.write(NL.join(log))
except Exception as exc:
    say('WARN could not write log file: %s' % exc)

OUT = NL.join(log)
