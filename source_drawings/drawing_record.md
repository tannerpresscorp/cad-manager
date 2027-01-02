# Drawing record — 2026-12-16_Foundation Design.pdf

Source: CF Industries East Point, Administration Building, Waggaman LA.
Ballard CLC / T. Baker Smith, job 2025.1216, issue 35% SD, NOT FOR CONSTRUCTION.
27 sheets, architectural only. Units: imperial (ft-in). Drawing scale 1/8" = 1'-0" for plans.

## Datum and levels

| Item | Value | Source |
|---|---|---|
| Finish floor | 0'-0" (project) = 14.00' (site / civil) | A200 elevations ("14.0' RE: CIVIL"); AS100, LS100 "FFE = 14.00'" |
| T.O. roof deck | 15'-0" | A200, A300 |
| T.O. low parapet | 17'-0" | A200, A300 |
| T.O. parapet | 18'-0" | A200 |
| T.O. high parapet | 25'-0" | A200 |
| Stories | 1 | G100 |

Precedence: written dimensions govern (A200 note C, A150 note 1, G001 general notes).

## Grids (A120 Dimension Plan, 1/A120; also A100)

Dimensions are to grid = column centreline (A120 Dimension Plan Notes 1).

Numbered grids 1–21, west to east. 20 spacings from the A120 top dimension string:

| Bay | Spacing |
|---|---|
| 1–2 | 14'-4" |
| 2–3 | 6'-5" |
| 3–4 | 28'-1" |
| 4–5 | 11'-1 1/2" |
| 5–6 | 14'-10" |
| 6–7 | 6'-0" |
| 7–8 | 1'-1 1/2" |
| 8–9 | 12'-4" |
| 9–10 | 9'-11" |
| 10–11 | 9'-9" |
| 11–12 | 6'-1 1/4" |
| 12–13 | 2'-1" |
| 13–14 | 11'-8" |
| 14–15 | 13'-9" |
| 15–16 | 2'-1" |
| 16–17 | 11'-8" |
| 17–18 | 5'-11" |
| 18–19 | 10'-10" |
| 19–20 | 1'-8" |
| 20–21 | 13'-3 1/4" |

Grid 1 to grid 21 = 192'-11 1/2". Plus 1'-5 1/4" each end = 195'-10" overall (A120).
Cross-check: 62'-4" + 58'-2" + 75'-4" = 195'-10" (A120 middle string). Consistent.

Lettered grids A–P (no Q), north to south. Overall 121'-10" (A120).
**Individual A–P spacings are not readable from the text layer**: the left-hand
dimension strings on A120 overlap and the extracted text does not pair values with bays.

## Foundation information

| Item | What the set says | Source |
|---|---|---|
| Foundation type | "TURN DOWN SLAB FOUNDATION. RE: STRUCTURAL DRAWINGS." | A300 keynote 14 |
| Slab | "CONCRETE SLAB. RE: STRUCTURAL DRAWINGS." | A300 keynote 17 |
| Structural sheets | S100 Column & Interm. Framing Plan, S200 Roof Framing Plan listed | G001 drawing list |
| Foundation plan sheet | **None in this PDF, and none listed** | G001 |
| Footing / turndown / slab sizes | **Not given anywhere** | — |
| Columns | HSS columns at cart canopy only (A500 keynote 4); building columns implied by grid note but not sized | A500, A120 |
| Structural engineer | Bluedot Engineering | G001 |

## Other geometry available (not foundation)

- Building footprint and exterior wall line: A100 / A120.
- Cart parking canopy: 40'-6" x 18'-7 29/32" roof, 4 bays at 13'-4" / 6'-8" (A500).
- Gross area 18,502 SF (A100, G100).

## Decisions made

- 2027-01-01, Matthew: **grade beams govern** over A300 keynote 14. Continuous grade
  beams on grid lines, continuous perimeter footing, all sizes TBD until Bluedot issues
  structural sheets. Not separate pads, not a turned-down slab edge.

- 2027-01-01, Matthew: **markup governs** (`Pages from 2026-12-16_Foundation Design Mark Ups.pdf`,
  stamps 251216-SD-1.0 / SD-2.0). Supersedes the grade-beam decision above:
  - Perimeter edge beam only; "REMOVE ALL INTERIOR GRADE BEAMS".
  - 8" dia piles, max 10'-0" apart, 12" in from edge of slab.
  - Pile caps 2'-0" x 2'-0", adjusted to tie into the edge beam (detail D, "at pile cap").
  - Edge of slab section A: 1'-6" deep x 1'-6" wide; (4) #5 cont, #4 stirrups @ 12".
  - Slab: #4 @ 8" EW on 6" compacted fill with vapor barrier. Slab thickness to be read
    off detail A at legible scale before modelling.
  - Green 2'-0" x 1'-0" edge section is deleted; do not use.
  - Lettered grids run A-Q (Q added below P). Spacings not yet legible.
  - Caution: C-7.0 / C-7.2 title blocks are Covington Barn #2 (job 2025.1516); details are
    being adapted, not issued for this job.

- 2027-01-01, Matthew: "perimeter but leave existing". Element kept: the **existing perimeter
  edge-of-slab beam, detail A (1'-6" deep x 1'-6" wide)**, as drawn. It stays in and is not
  swapped for the green (deleted) 2'-0" x 1'-0" edge section. Only the interior grade beams
  are removed, per the markup.

- 2027-01-01, Matthew: **lettered grid spacings A-Q** (north to south), as given:
  A-B 8'-0", B-C 11'-10", C-D 5'-7", D-E 4'-2", E-F 4'-10", F-G 7", G-H 4'-8",
  H-I 14'-1", I-J 15'-3", J-K 6'-8", K-L 3'-1", L-M 13'-7", M-N 3'-7", N-O 13'-1",
  O-P 10'-0", P-Q 4'-4". A-P = 119'-0", A-Q = 123'-4".
  C-D kept at 5'-7" by decision, although the A120 text reads 5'-6 1/2"; A-P is therefore
  1/2" longer than A120's 121'-10" overall implies (118'-11 1/2"). Q is from the markup only
  and lies outside A120's overall depth. Placed and verified in Project1.rvt.

- 2027-01-01, Matthew: **override the markup on interior beams**. Model the slab, the
  perimeter edge beam (detail A) and grade beams on every grid line (detail B), plus piles
  and 2'-0" x 2'-0" caps. "REMOVE ALL INTERIOR GRADE BEAMS" on 251216-SD-1.0 is not followed.

- 2027-01-01, Matthew: **piles and pile caps are not drawn.** Supersedes "plus piles and
  2'-0" x 2'-0" caps" above.

- 2027-01-01, Matthew: **the foundation as drawn is approved; hand edits stay.** After
  Foundation_Build.dyn ran (Project1(Recovery).rvt now: 39 beams):
  - The slab is a **structural floor** (Concrete 6", Structural = Yes, top 0'-0"), not the
    script's foundation slab, so it is seamless in details and sections.
  - Fewer keyed beams: removed on the **structural engineer's instruction**.
  - Unkeyed (hand-drawn) beams are acceptable. Duplicate stable keys are reported, not fixed.
  The model, not the OUTLINE table in foundation_build.py, is now the source.
  Foundation_Build.dyn reports duplicate keys and stops without changing anything unless
  REBUILD = True. Foundation_Sheet.dyn frames the plan on the extent of all foundations,
  beams and floors, and styles Floors dashed (it used to hide them).

## Decisions needed before foundation modelling (original list)

1. **Foundation type conflict.** A300 keynote 14 calls for a turned-down slab edge.
   The office standard (Foundation Plan Reference) calls for continuous grade beams
   on grid lines and under interior walls plus a perimeter footing. Which governs?
2. **Lettered grid spacings A–P.** Needed to place anything on the lettered grids.
   Source: A120 left dimension string (give the values), or a CAD/Revit export of A120.
3. **All foundation sizes.** Not in the set. Per standard, model as TBD placeholders
   until the structural engineer (Bluedot) issues S-sheets.
