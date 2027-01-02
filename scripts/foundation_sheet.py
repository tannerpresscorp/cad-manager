# CF Industries Admin Building - FOUNDATION PLAN SHEET  (Dynamo PythonNet3, Revit 2027)
#
# Creates or updates the foundation plan view and its sheet, to the office foundation-plan
# standard (rules/revit-foundation-plans.md):
#   - structural plan on 00 - Finish Floor, 1/8 in = 1 ft, looking down to 2 ft below FF
#   - foundation edges (slab, edge beam, grade beams) as light dashed lines, no colour fill;
#     the slab is a structural floor, so the Floors category gets the same style
#   - grid bubbles at the top and right only
#   - two dimension strings at the left and at the bottom: grid spacing, then overall
#   - sheet S100 FOUNDATION PLAN on the E1 30 x 42 Horizontal title block, view number 1,
#     title at the lower left, north arrow after the title (if a north arrow family exists)
#   - sizes stay TBD in the model until the structural engineer gives them
#
# Needs Foundation_Datums.dyn and Foundation_Build.dyn to have run first.
#
# Stable keys (schema CFAdmin_SourceKey): VIEW-FDN, SHEET-FDN, NA-FDN. Dimensions are
# recreated on every run (they are deleted by key DIM-* first), so a rerun never stacks them.
#
# This file is the source. Scripts/Foundation_Sheet.dyn holds a copy: edit here, then sync.
# No double quotes or backslashes, on purpose.
#
# OUT returns the log; read FAIL and WARN lines. Also written to foundation_sheet_log.txt.
import clr
import os
import traceback

clr.AddReference('System')
from System import Guid, String

clr.AddReference('RevitServices')
from RevitServices.Persistence import DocumentManager
from RevitServices.Transactions import TransactionManager
clr.AddReference('RevitAPI')
from Autodesk.Revit.DB import (FilteredElementCollector, Level, Grid, Line, XYZ, ViewPlan,
                               ViewFamilyType, ViewFamily, ViewSheet, Viewport, FamilySymbol,
                               BuiltInCategory, BuiltInParameter, ElementId, Reference,
                               ReferenceArray, Dimension, DatumEnds, PlanViewPlane,
                               OverrideGraphicSettings, Color, LinePatternElement, ViewDetailLevel,
                               ViewDiscipline, Category, BoundingBoxXYZ, View, TextNote,
                               ElementTypeGroup)
from Autodesk.Revit.DB.ExtensibleStorage import (Schema, SchemaBuilder, Entity,
                                                 AccessLevel)

doc = DocumentManager.Instance.CurrentDBDocument

NL = chr(10)
LOG_DIR = os.path.join(os.environ.get('USERPROFILE', ''), 'Documents', 'Workspace',
                       'CAD_Manager', 'Scripts')

SCHEMA_GUID = Guid('5f0c2e7a-3b1d-4c8e-9a6f-2d4b7e1c9a30')
SCHEMA_NAME = 'CFAdmin_SourceKey'
FIELD = 'SourceKey'

# ---- inputs -------------------------------------------------------------------------------
LEVEL_KEY = 'LVL-FF'
VIEW_NAME = 'FOUNDATION PLAN'
VIEW_SCALE = 96                      # 1/8 in = 1 ft
VIEW_DEPTH = -2.0                    # ft below FF: beams are 1 ft 6 in deep
SHEET_NUMBER = 'S100'
SHEET_NAME = 'FOUNDATION PLAN'
TITLE_BLOCK = 'E1 30 x 42 Horizontal'
DETAIL_NUMBER = '1'
# Viewport centre on the sheet, in feet (30 x 42 sheet, title strip on the right).
VP_CENTRE = XYZ(1.65, 1.30, 0)
LABEL_LINE = 0.35                    # ft on the sheet: length of the view-title line
CROP_MARGIN = 40.0                   # ft around the slab, room for dimensions and bubbles
DIM_GAP_1 = 14.0                     # ft outside the slab: grid-spacing string
DIM_GAP_2 = 20.0                     # ft outside the slab: overall string
EDGE_GREY = Color(128, 128, 128)
DASH_NAMES = ['Dash', 'Hidden', 'Dashed']

# ---- TBD size notes on the sheet ------------------------------------------------------------
IN = chr(34)                         # inch mark; the script holds no double quotes itself
NOTE_ORIGIN = XYZ(0.15, 2.30, 0)     # sheet ft: top-left of the note block, above the plan
NOTE_TITLE = 'FOUNDATION NOTES'
# TODO(human): write the note lines printed under NOTE_TITLE on S100.
NOTE_LINES = []

log = []
counts = {}


def say(m):
    log.append(str(m))


def tally(k):
    counts[k] = counts.get(k, 0) + 1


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


# ---- view ---------------------------------------------------------------------------------
def plan_view(schema, level):
    views = keyed_in(FilteredElementCollector(doc).OfClass(ViewPlan), schema)
    v = views.get('VIEW-FDN')
    if v is None:
        vft = None
        for t in FilteredElementCollector(doc).OfClass(ViewFamilyType):
            if t.ViewFamily == ViewFamily.StructuralPlan:
                vft = t
                break
        if vft is None:
            say('FAIL  no structural plan view type in the project')
            tally('failures')
            return None
        v = ViewPlan.Create(doc, vft.Id, level.Id)
        set_key(v, schema, 'VIEW-FDN')
        say('  create view %s' % VIEW_NAME)
        tally('views created')
    else:
        say('  ok     view %s (id %s)' % (VIEW_NAME, v.Id))
    if v.Name != VIEW_NAME:
        try:
            v.Name = VIEW_NAME
        except Exception:
            say('WARN  view name %s is taken by another view; kept %s' % (VIEW_NAME, v.Name))
    v.ViewTemplateId = ElementId.InvalidElementId
    v.Scale = VIEW_SCALE
    v.DetailLevel = ViewDetailLevel.Medium
    try:
        v.Discipline = ViewDiscipline.Structural
    except Exception:
        pass
    pvr = v.GetViewRange()
    pvr.SetLevelId(PlanViewPlane.BottomClipPlane, level.Id)
    pvr.SetLevelId(PlanViewPlane.ViewDepthPlane, level.Id)
    pvr.SetOffset(PlanViewPlane.BottomClipPlane, VIEW_DEPTH)
    pvr.SetOffset(PlanViewPlane.ViewDepthPlane, VIEW_DEPTH)
    v.SetViewRange(pvr)
    return v


def dash_pattern_id():
    for lp in FilteredElementCollector(doc).OfClass(LinePatternElement):
        for n in DASH_NAMES:
            if lp.Name.lower() == n.lower():
                return lp.Id
    for lp in FilteredElementCollector(doc).OfClass(LinePatternElement):
        if 'dash' in lp.Name.lower() or 'hidden' in lp.Name.lower():
            return lp.Id
    return None


def style_view(v):
    dash = dash_pattern_id()
    if dash is None:
        say('WARN  no dashed line pattern found; foundation edges stay solid')
    ogs = OverrideGraphicSettings()
    ogs.SetProjectionLineColor(EDGE_GREY)
    ogs.SetCutLineColor(EDGE_GREY)
    ogs.SetProjectionLineWeight(1)
    ogs.SetCutLineWeight(1)
    if dash is not None:
        ogs.SetProjectionLinePatternId(dash)
        ogs.SetCutLinePatternId(dash)
    ogs.SetSurfaceTransparency(100)
    ogs.SetSurfaceForegroundPatternVisible(False)
    ogs.SetCutForegroundPatternVisible(False)
    # The slab is a structural floor (Matthew 2027-01-01), so Floors is styled, not hidden.
    for bic in (BuiltInCategory.OST_StructuralFoundation, BuiltInCategory.OST_StructuralFraming,
                BuiltInCategory.OST_Floors):
        v.SetCategoryOverrides(ElementId(bic), ogs)
    say('  style  foundation, framing and slab: light grey dashed, no fill')
    # Nothing but foundations, grids and annotation on this plan.
    hide = (BuiltInCategory.OST_Furniture, BuiltInCategory.OST_Rooms,
            BuiltInCategory.OST_RoomTags, BuiltInCategory.OST_SpecialityEquipment,
            BuiltInCategory.OST_MechanicalEquipment)
    for bic in hide:
        cid = ElementId(bic)
        try:
            if v.CanCategoryBeHidden(cid):
                v.SetCategoryHidden(cid, True)
        except Exception:
            pass


def set_crop(v, box):
    bb = BoundingBoxXYZ()
    bb.Min = XYZ(box[0] - CROP_MARGIN, box[1] - CROP_MARGIN, -10)
    bb.Max = XYZ(box[2] + CROP_MARGIN, box[3] + CROP_MARGIN, 10)
    v.CropBox = bb
    v.CropBoxActive = True
    v.CropBoxVisible = False
    try:
        v.get_Parameter(BuiltInParameter.VIEWER_ANNOTATION_CROP_ACTIVE).Set(0)
    except Exception:
        pass


# ---- grids, bubbles, dimensions -----------------------------------------------------------
def my_grids(schema):
    num, let = [], []
    for g in FilteredElementCollector(doc).OfClass(Grid):
        k = key_of(g, schema)
        if not k or not k.startswith('GRID-'):
            continue
        p0, p1 = g.Curve.GetEndPoint(0), g.Curve.GetEndPoint(1)
        if abs(p0.X - p1.X) < 1e-6:
            num.append((p0.X, g))
        else:
            let.append((p0.Y, g))
    num.sort(key=lambda t: t[0])
    let.sort(key=lambda t: t[0])
    return num, let


def bubbles(v, num, let):
    # Pick the top (numbered) or right (lettered) end from the geometry: grids made before
    # the datums script fixed their direction still run north-to-south / east-to-west.
    flipped = 0
    for vertical, items in ((True, num), (False, let)):
        for _c, g in items:
            p0, p1 = g.Curve.GetEndPoint(0), g.Curve.GetEndPoint(1)
            end1_wins = (p1.Y > p0.Y) if vertical else (p1.X > p0.X)
            show, hide = ((DatumEnds.End1, DatumEnds.End0) if end1_wins
                          else (DatumEnds.End0, DatumEnds.End1))
            if not end1_wins:
                flipped += 1
            try:
                g.ShowBubbleInView(show, v)
                g.HideBubbleInView(hide, v)
            except Exception:
                say('WARN  could not set bubbles on grid %s' % g.Name)
    say('  grids  bubbles top and right on %d grids (%d drawn reversed)'
        % (len(num) + len(let), flipped))


def dims(schema, v, num, let, box):
    for d in FilteredElementCollector(doc, v.Id).OfClass(Dimension):
        k = key_of(d, schema)
        if k and k.startswith('DIM-'):
            doc.Delete(d.Id)
    xmin, ymin, xmax, ymax = box

    def string(key, grids, line):
        ra = ReferenceArray()
        for _c, g in grids:
            ra.Append(Reference(g))
        d = doc.Create.NewDimension(v, line, ra)
        set_key(d, schema, key)
        tally('dimensions created')

    yb1, yb2 = ymin - DIM_GAP_1, ymin - DIM_GAP_2
    xl1, xl2 = xmin - DIM_GAP_1, xmin - DIM_GAP_2
    string('DIM-BOTTOM-GRID', num, Line.CreateBound(XYZ(xmin, yb1, 0), XYZ(xmax, yb1, 0)))
    string('DIM-BOTTOM-OVERALL', [num[0], num[-1]],
           Line.CreateBound(XYZ(xmin, yb2, 0), XYZ(xmax, yb2, 0)))
    string('DIM-LEFT-GRID', let, Line.CreateBound(XYZ(xl1, ymin, 0), XYZ(xl1, ymax, 0)))
    string('DIM-LEFT-OVERALL', [let[0], let[-1]],
           Line.CreateBound(XYZ(xl2, ymin, 0), XYZ(xl2, ymax, 0)))
    say('  dims   grid spacing + overall, left and bottom')


# ---- sheet --------------------------------------------------------------------------------
def title_block_type():
    for s in FilteredElementCollector(doc).OfCategory(
            BuiltInCategory.OST_TitleBlocks).WhereElementIsElementType():
        if s.get_Parameter(BuiltInParameter.SYMBOL_NAME_PARAM).AsString() == TITLE_BLOCK:
            return s
    return None


def sheet(schema):
    sheets = keyed_in(FilteredElementCollector(doc).OfClass(ViewSheet), schema)
    sh = sheets.get('SHEET-FDN')
    if sh is None:
        tb = title_block_type()
        if tb is None:
            say('FAIL  title block %s not found' % TITLE_BLOCK)
            tally('failures')
            return None
        sh = ViewSheet.Create(doc, tb.Id)
        set_key(sh, schema, 'SHEET-FDN')
        try:
            sh.SheetNumber = SHEET_NUMBER
        except Exception:
            say('WARN  sheet number %s is taken; kept %s' % (SHEET_NUMBER, sh.SheetNumber))
        say('  create sheet %s %s' % (sh.SheetNumber, SHEET_NAME))
        tally('sheets created')
    else:
        say('  ok     sheet %s' % sh.SheetNumber)
    sh.Name = SHEET_NAME
    return sh


def place(sh, v):
    vp = None
    for vid in sh.GetAllViewports():
        cand = doc.GetElement(vid)
        if cand.ViewId == v.Id:
            vp = cand
    if vp is None:
        if not Viewport.CanAddViewToSheet(doc, sh.Id, v.Id):
            say('FAIL  %s is already on another sheet; remove it there, then rerun' % VIEW_NAME)
            tally('failures')
            return None
        vp = Viewport.Create(doc, sh.Id, v.Id, VP_CENTRE)
        say('  place  %s on %s' % (VIEW_NAME, sh.SheetNumber))
        tally('viewports created')
    else:
        vp.SetBoxCenter(VP_CENTRE)
    p = vp.get_Parameter(BuiltInParameter.VIEWPORT_DETAIL_NUMBER)
    if p is not None and not p.IsReadOnly and p.AsString() != DETAIL_NUMBER:
        p.Set(DETAIL_NUMBER)
    try:
        vp.LabelLineLength = LABEL_LINE
    except Exception:
        say('WARN  could not shorten the view-title line')
    return vp


def north_arrow(schema, sh, vp):
    sym = None
    for s in FilteredElementCollector(doc).OfCategory(
            BuiltInCategory.OST_GenericAnnotation).WhereElementIsElementType():
        if 'north' in s.FamilyName.lower():
            sym = s
            break
    if sym is None:
        say('WARN  no north arrow annotation family loaded; place one by hand after the title')
        return
    # Just right of the view title, at its mid-height.
    lab = vp.GetLabelOutline()
    pt = XYZ(lab.MaximumPoint.X + 0.12,
             (lab.MinimumPoint.Y + lab.MaximumPoint.Y) / 2.0, 0)
    for fi in FilteredElementCollector(doc, sh.Id).WhereElementIsNotElementType():
        if key_of(fi, schema) == 'NA-FDN':
            fi.Location.Move(pt.Subtract(fi.Location.Point))
            say('  ok     north arrow moved after the title')
            return
    if not sym.IsActive:
        sym.Activate()
    fi = doc.Create.NewFamilyInstance(pt, sym, sh)
    set_key(fi, schema, 'NA-FDN')
    say('  place  north arrow %s' % sym.FamilyName)
    tally('north arrows placed')


def tbd_notes(schema, sh):
    # Recreated every run (key NOTE-TBD), so editing NOTE_LINES and rerunning updates it.
    for tn in FilteredElementCollector(doc, sh.Id).OfClass(TextNote):
        if key_of(tn, schema) == 'NOTE-TBD':
            doc.Delete(tn.Id)
    if not NOTE_LINES:
        say('WARN  NOTE_LINES is empty; no TBD notes placed')
        return
    body = NL.join([NOTE_TITLE] + ['%d. %s' % (i + 1, s) for i, s in enumerate(NOTE_LINES)])
    tid = doc.GetDefaultElementTypeId(ElementTypeGroup.TextNoteType)
    tn = TextNote.Create(doc, sh.Id, NOTE_ORIGIN, body, tid)
    set_key(tn, schema, 'NOTE-TBD')
    say('  note   %s, %d lines' % (NOTE_TITLE, len(NOTE_LINES)))
    tally('notes placed')


# ---- run ----------------------------------------------------------------------------------
def build(schema):
    level = keyed_in(FilteredElementCollector(doc).OfClass(Level), schema).get(LEVEL_KEY)
    if level is None:
        say('FAIL  level %s not found. Run Foundation_Datums.dyn first.' % LEVEL_KEY)
        tally('failures')
        return
    num, let = my_grids(schema)
    if len(num) < 2 or len(let) < 2:
        say('FAIL  grids missing. Run Foundation_Datums.dyn first.')
        tally('failures')
        return
    # Extent of every foundation element in plan, keyed or drawn by hand: the slab may be
    # gone and beams edited by hand (Matthew 2027-01-01), so the model is the source here.
    box = None
    for bic in (BuiltInCategory.OST_StructuralFoundation, BuiltInCategory.OST_StructuralFraming,
                BuiltInCategory.OST_Floors):
        for e in FilteredElementCollector(doc).OfCategory(bic).WhereElementIsNotElementType():
            bb = e.get_BoundingBox(None)
            if bb is None:
                continue
            if box is None:
                box = [bb.Min.X, bb.Min.Y, bb.Max.X, bb.Max.Y]
            else:
                box = [min(box[0], bb.Min.X), min(box[1], bb.Min.Y),
                       max(box[2], bb.Max.X), max(box[3], bb.Max.Y)]
    if box is None:
        say('FAIL  no foundation or beam elements found. Run Foundation_Build.dyn first.')
        tally('failures')
        return
    say('  extent %s x %s (all foundations and beams)' % (round(box[2] - box[0], 2),
                                                           round(box[3] - box[1], 2)))

    say('')
    say('== VIEW')
    v = plan_view(schema, level)
    if v is None:
        return
    style_view(v)
    set_crop(v, box)
    bubbles(v, num, let)
    doc.Regenerate()
    dims(schema, v, num, let, box)

    say('')
    say('== SHEET')
    sh = sheet(schema)
    if sh is None:
        return
    vp = place(sh, v)
    if vp is None:
        return
    doc.Regenerate()
    north_arrow(schema, sh, vp)
    tbd_notes(schema, sh)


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
    with open(os.path.join(LOG_DIR, 'foundation_sheet_log.txt'), 'w') as fh:
        fh.write(NL.join(log))
except Exception as exc:
    say('WARN could not write log file: %s' % exc)

OUT = NL.join(log)
