---
name: blender-modeling
description: Build, edit or audit 3D models in Blender and verify .blend files and exports. Includes four anime and two realistic character bases. Use for reference matching, topology, anatomy and expression, anime styling, clothing, accessories, mesh repair, materials, UVs, baking, rigging, deformation and character animation. Read the full guide in order. If any part leaves context, including after compaction, reload the entire guide before resuming Blender work.
---

# Blender modeling

**Read this entire guide before planning or doing any Blender task, including a focused edit or review.** Read every section, table and example in order. Apply only what the brief needs.

1. From this skill's directory run `python -B scripts/read_guide.py` with regular Python. Read **one page per separate tool response**. Never batch or parallelize pages, loop through them in a tool, or substitute a summary, search or whole-file dump.
2. Read the body before using the footer's `NEXT` command in a new call. Check that the revision stays the same, page numbers and line ranges are consecutive, the header and footer agree, and no text was clipped in between. The last line has a unique closing code. It confirms the end arrived. Check every intervening page too.
3. If a page is incomplete, repeat that page with more output space or restart with `python -B scripts/read_guide.py --small`. Resume from the last complete page’s `NEXT` only while every previous page remains in context. If the guide changes, text drops out of context or progress is uncertain, restart at page 1. A handoff or summary cannot replace the guide. Keep the closing code out of handoffs. If the reader is unavailable, read small consecutive numbered line ranges in separate responses and verify every line through the final marker.
4. Start work only after reading through the closing code with no gaps. Keep the revision and the checks that could invalidate this build in the working notes. Revisit the relevant passages at each milestone.

## Decide what must work

Judge images and playback as a critical artist and animator. **Before scores or revision history, decide what you would send back if someone else made it.** An improvement can still fail.

Honor requested finish, use, camera range, motion, time and cost. Otherwise prioritize likeness, detail and editability even beneath layers. Identify protected features and Blender version. Keep the reviewed baseline. Diagnose on copies in background Blender unless live access matters.

**Before committing to a construction method, identify which downstream operations depend on it and which could force reconstruction. Prototype the most demanding dependency before repeating the construction.** For a lid, try closure with lash, UVs and cheek motion before copying its topology.

- **Review or edit.** Reproduce the issue. Edit the smallest coherent region, accounting for shared data, neighbors and dependents.
- **New work.** Establish scale, likely edits and budgets. Test the riskiest join, repeat, pose or export. Verify known dimensions after transforms and modifiers. State units and assumptions.
- **Design.** [Register supplied art](#registration). Separate pose, camera and occlusion from geometry. Use feedback to locate a mismatch and measurements to size it. For original designs compare broad planes, proportions and gaps at viewing size, including reverse and grazing views.
- **Character.** [Choose a base](#character-build-order) before blocking the figure. Pass the [rough portrait](#head-structure-and-expression) against the chosen original before detailed hair or costume. Keep continuous editable anatomy. Prove the [bind](#neutral-character-and-rig-review) and combined controls early for animation.

For substantial work log goals, revision, deliverables, risks and limits beside the project. Timestamp decisions and rejected attempts. Link usable scenes or generators, matched views, uncertainty and ranked fixes. After interruption verify guide context, check feedback and reopen the weakest view with protected landmarks, rejected hypothesis and next test. Share brief and baseline with collaborators. Recheck contacts after integration.

### Learn from each failed attempt

Predict a visible effect, a test that could disprove it and a neighbor to protect. Fix other variables.

**No retry without new evidence.** Record what the failed prediction revealed and what justifies the next change. A measured response may suffice. Try sections, a withheld view, pose test or modifier bypass. A guess or identical render adds nothing. If a jaw edit shifts a bulge, section cheek and jaw separately before reshaping.

For recurring, shifting or competing defects, stop tuning. Trace the earliest failure and [reconsider construction](#repair-or-rebuild). If tests cannot distinguish causes or the technique is unfamiliar, consult a primary source or working asset **before another fix**. Start with the [topic index](references/sources.md). Distinguish findings, adaptation and result. Reuse valid evidence. If unresolved, keep the best version and flag uncertainty.

## Verify the result

Reuse evidence for unchanged results. Include regional checks within these passes.

| Stage | Evidence to inspect yourself |
|---|---|
| Iterating | Recheck failing angle, changed patch and a protected view in the mode that separates causes. Expand to affected dependencies. |
| Approving a region | [Matched shaded, clay and real edges](#review-at-two-scales) at both scales, a withheld angle, bare support and restored layers. **Organic milestones require [both principal curvature maps and fit error](#curvature-heat-maps)** before dependent detail and after substantial shape, subdivision or deformation changes. Check the form under load where relevant. |
| Delivering | Reopen in a clean process. Judge the complete saved assembly afresh at both scales, weakest view first. Then verify organic maps, protected and withheld views, [crossings and gaps](#check-for-crossings-and-gaps), controls and [delivery checks](#delivery-checks). |

Reject gains that cost identity, weight, expression, gesture or contact. Fix defects and repeat affected checks until the brief holds and further edits offer no meaningful gain. Report the largest visual compromise separately from technical limits, omissions and skipped checks.

### Geometry and shader corrections

**Compute lighting and shading at render time in the destination**, including stills and toon work. Drive bands, shadows, occlusion, rim, gloss and glints from current light, view and pose. Keep pigment, markings, IDs, normals, roughness, strand flow and response editable. Model folds and gathers. Anchor marks to surfaces. Bake lighting only on explicit request. Keep the relightable source.

Directional feature redraws require explicit request even for anime or one camera. View changes may move reflections and contours. Preserve smile, iris placement and size, folds and anatomy. Avoid painted contact shadows. Give requested effects a labeled bypass and inspect both states through intermediate angles.

**Relight an early sample and saved result**, including inherited graphs. Compare clay, pigment and lit views for painted lighting beneath reflections. Freeze pose and exposure. [Sweep the key](#render-matched-views-and-poses) and move the camera separately. After casting changes check receiving surfaces through reverse turns, e.g. face shadows on neck, shoulders and clothing. Change lamp color, add an opaque blocker and switch off. Isolate other lamps, emitters, environment and active World Background. Non-emitters should go dark without incident light. For moving features vary one directional input to distinguish redraw from response.

## Chapters

[Diagnostics](#production-and-verification) · [References](#matching-a-drawing-in-3d) · [Figure](#character-build-order) · [Clothing](#fitted-clothing) · [Portrait](#head-structure-and-expression) · [Anime](#anime-specific-face-construction) · [Hair](#anime-hair-and-highlights) · [Bust](#bust-modeling-and-garment-support) · [Arms](#arm-modeling) · [Hands](#hand-modeling) · [Feet](#legs-feet-and-footwear) · [Motion](#build-character-motion) · [Skinning](#skinning-and-corrective-deformation) · [Hips](#pelvis-hip-sockets-and-upper-thighs) · [Parts](#fitting-and-finishing-parts) · [Scripts](#blender-python-helpers)

## Production and verification

[Sources](references/sources.md#production-and-verification)

### Shape, topology and surface

Separate moving or independently editable parts. Group by function, pivot at attachments or rotation centers. Exclude studio objects. Distinguish shared skin from deliberate gaps or overlaps. Joining capped lofts can leave internal walls.

Use [profiles, sections or sweeps](#build-a-small-editable-part). Section tight bevels and cuts after clamping. Test ends and middle of repeats. Choose mask, projection or geometry by relief, silhouette and motion. Share guides across [details](#fit-a-detail-to-a-curved-surface) and [hardware](#fit-a-rigid-accessory). Sample across tight bends and between anchors. Reject misses, backfaces and depth jumps.

#### Plan and audit topology

Route for the next edit or bend. Spend rows on openings, turns, contacts, compression and independent features.

- **Editable characters, even stills.** Build a sparse, mostly quad cage directly or retopologize approved volumes from sculpt, fields, Booleans, voxels or marching cubes. Preserve asymmetry. Use live subdivision where helpful. Route automatic quads deliberately around lids, lips, joints and webs before final fit, UVs, keys or binding. Smoothing cannot supply missing control.
- **Delivery.** Respect explicit blockout, modular, sculpt, print or target-mesh briefs. Allow purposeful triangles and terminations. Optimize, triangulate or strip hidden faces on a separate copy. Verify actual output.

##### Build connected patches

1. Lay out openings, jaw turns, sockets, limb sections and rows on both sides of a joint. Shape front and back arcs independently. Replace a shared grid wherever unrelated features move together.
2. Match edge counts on opposite grid boundaries. For rings match winding, starting landmark and order. Leave an opening for a branch and extend its existing rim indices through the join.
3. Turn surplus rows with three- or five-edge vertices on quieter surfaces. Trace them to their endpoints. Keep disruptive poles off tight highlights and moving folds. Avoid carrying finger rows up the arm or refining an entire torso ring for one feature.
4. Fit regionally. Check which surface received each projection around lips, fingers and underarms. Match **subdivided** sections and silhouette to the guide. Adjust broad rows before adding local control.

For a 4 × 2 opening omit those faces and unused inner vertices. Walk its twelve rim indices once in the omitted faces’ winding. Match corners. `row = helper("geometry")["extend_ring"](vertices, faces, rim, points)` appends one row and quads. Reuse `row` for a return or branch. See [helper setup](#blender-python-helpers).

Build with [surface](#build-a-small-editable-part). Expect two faces traversing each joined edge oppositely. Check twist and pinching. For a closed end fit a shaped grid to the rim.

##### Test the editable source

Trace saved and evaluated edges separately. Optimal Display can hide subdivisions. Record source, modifiers and both counts. Count valence on intact cage to avoid false boundary poles. Check spacing along and across bends.

On a copy test a meaningful local edit, **face and body** for a full character. Lower a lid with corners and brow held. Verify aperture and iris coverage with lash seated. Reshape a knuckle relative to its web. Check adjacent digit and palm. Compare clay and edges through a turn. Record selection, effect, worst stretch and compression with locations on cage and evaluation, protected landmarks and attachments. Restore baseline.

**Repeat an ordinary edit with only delivered selections and tools.** Inspect members *and what stays behind*. Check islands, missing tips, attachment boundaries, separate shells and overlaps. Shared web controls may be deliberate. A knuckle test can miss an excluded nail bed. Adding the nail alone can still strand its rim. Verify the whole tip moves.

~~~sh
blender -b --disable-autoexec model.blend --python-exit-code 1 -P scripts/edit_checks.py -- --object Body --group Middle.L --probe Index.L --delta 0 0 .001 --out edit.json
~~~

Repeat `--group` for peers. Test nested groups separately to avoid expected overlaps. Weights ≥.5 define membership. Smaller unselected islands on touched shells suggest omissions. The probe uses actual Edit Mode selection on a copy. For length replace `--delta` with e.g. `--scale 1 1 1.03 --pivot X Y Z` on global axes about a measured root in world BU. Check active key, unexpected vertices and edge ratios.

Translation or key toggles alone cannot prove local control or full range. Reroute if edits demand global smoothing or unrelated selections. For joint bumps reduce relief around fixed centers, axes and pads. Sweep a light. Check segment direction and spacing.

#### Protect neighboring forms

Distance falloff can cross gaps. Grow along connected edges inside explicit boundaries. Preview weights from both sides. Verify the mask by maximum displacement on and outside the border at matched space, pose, key mix and modifier state. Check subdivision spread. After topology changes match sections or landmarks. Nearest points across gaps may belong to different anatomy.

##### Compare paired forms

Compare roots, sections, reach and low points in corresponding local frames. Before changing a small far-side overlap check opposite profile, camera, pose and occlusion. For uncertain mass compare areas and volumes closed at equivalent loops. Vary closure to gauge uncertainty. Preserve intentional asymmetry.

#### Repair or rebuild

Isolate faults on verified support. For migrating defects, multiplying loops or broken views trace shared guides, attachments, masks and modifiers. Rebuild from the nearest sound boundary with broad controls. Reshape existing cage to preserve bindings where possible. For conflicting nail, fold and pad axes rebuild tip around one axis, holding joint. A pinched edge may need only local rerouting.

#### Verify procedural changes

Trace actual builder calls, inputs, caches, masks and render settings. Toggle the operation on a copy before fitting dependents. Check direction and extent in silhouette and section before and after smoothing. Verify a neighbor stayed fixed. For a cheek field hide the eye artwork and check brow and socket too.

After cuts or joins, rebuild selections or carry stable attributes. Old face indices can silently change meaning. Verify materials, weights, keys, UVs and masks on each repeat. Preserve topology after binding unless transferring and retesting. Keep essential generators, inputs and rebuild instructions. Test or document what regeneration overwrites.

Scope settings to the intended part. After assembly and reopening, read back shared inputs such as a [single outline mask](#protect-a-shared-outline). Vary each control and verify the affected boundary and every region sharing it.

#### Review at two scales

**Lock pose, camera, scale, lighting and color management across revisions.** Taller hair can shrink an unchanged face onscreen. Use [`--match baseline/framing.json`](#render-matched-views-and-poses). Orbit the subject. Camera roll adds no coverage.

| View | What to judge |
|---|---|
| Shaded | Under readable and intended lights compare identity, proportion, expression, surface detail and layer boundaries. Use opaque views alongside overlays. Measure the largest credible gap against nearby landmarks and check depth elsewhere. |
| Neutral clay | Hide ink and gloss. Follow planes, joins, shelves, dents and missing definition under directional light. Move it or cut a section to resolve ambiguity. |
| Actual edges | Label control cage, evaluated surface or imported mesh. Inspect procedural inputs and output. Magnify until rows are traceable. Distinguish polygon edges from preview tessellation. |

At [approval](#verify-the-result) compare whole front, profile, back and oblique for balance, silhouette, gaps and collateral changes on both sides. Check failing angle, across and along join to next attachment. Expose hidden surfaces from above, below or behind. Open unresolved contact-sheet details. Judge at delivery size.

#### Judge a region before moving on

Judge the candidate alone beside the reference. Name the strongest visible mismatch and where to see it before opening scores or revision history. Compare gains and losses. [Resolve conflicts by feature](#resolve-conflicting-views). For a set align stable landmarks under identical lights, compare a feature across figures, then recheck each original. Preserve distinct proportions, age and expression.

##### Compare versions without revealing their order

Align art, baseline and candidate on stable landmarks. For faces show front, revealing turn and profile. In authorized independent review randomize A/B once across views. Give goal, priorities, art and neutral renders only. Before revealing order and history record cues, ranked faults, preference and whether either passes. Allow ties, neither or insufficient evidence. Judge alone by the same criteria. Label informed reviews unblinded.

#### Compare clay and wireframe

Pair reported and part-aligned orthographic views. Trace contour both ways to joint or contact. Check pose and camera before resizing. Toggle cage over evaluated clay from several elevations. Follow crowding, abrupt turns, stretch and terminations. Confirm pinches by section or grazing light. If spacing holds adjust positions first. At pinched borders carry rows through turn, easing spacing while preserving fold density.

##### Curvature heat maps

**Required at major organic milestones.** Inspect evaluated signed maximum and minimum principal bends separately with fit error and clay. [Render maps](#render-curvature-heat-maps) or measure geometric normal changes over connected neighborhoods. Match world units, orientation, sampling, pose, camera and signed range. Exclude unrelated layers, seams and contact gaps.

1. Read fit first. Masked means unknown. Widen a saturated range for both versions. At poor fits check sections and moving light. If testing denser evaluation, repeat both and recheck production settings.
2. Follow narrow bands, isolated peaks, sign flips and repeated rings, including quiet areas and patch edges. A deliberate fold may be sharp. A smooth profile can hide an abrupt transverse bend.
3. Confirm suspects on the surface. Record range, view, fit limits, weakest patch and what cleared or confirmed it. Resolve accidental defects before building on them. These maps cannot establish weight, pressure or likeness.

##### Trace a subtle surface irregularity

Sweep grazing light and reflection stripes across the **entire row** of roots or joints. Follow shared ridges through reliable and masked areas. Where stripes kink or change speed compare adjacent sections along, across and diagonally, especially at radial-to-grid transitions. [Variation](#render-curvature-heat-maps) can expose bands between moderate curvatures.

For migrating ridges check spacing before smoothing. In [edit checks](scripts/edit_checks.py), `response(obj, controls, delta, samples=ids)` moves one cage point at a time across all keys on a copy. Read evaluated IDs and world motion by control and sample. Protect contacts **and contributing controls**. `spacing_trial(obj, controls, protected=locks)` proposes tangent offsets in world BU capped at .15 of shortest incident edge, skipping open, nonmanifold, sharp and seam edges. Apply selectively on a copy. Slides can alter shape. Check reversed corners, skew, UVs, contact, edge strain and normal motion. Compare matching `state(obj)` samples with `change(before, after, protected)` at each stage.

#### Diagnose a visible break

Freeze camera, pose, subdivision, lighting and exposure. Toggle obscuring layers. Confirm each switch on a known mark. Try a matte non-emitter on a copy. If shape and finish both changed, cross both meshes with both finishes. For softness compare both shapes under hard and soft keys at fixed direction. Verify the break in section before reshaping.

| Observation | Isolate next |
|---|---|
| Mark disappears | Restore tint, emission, normal maps and pigment separately. Look for painted shadows or abrupt boundaries. Check custom normals too if the clay pass removed them. |
| Mark persists | Vary smooth normals and light direction separately. Inspect overlapping shells, slope and edge spacing. A normal blend can conceal an internal wall or broken join. Retest moving layers. |
| Form holds, shadow fails | Test direction for placement and source size for softness. Isolate direct light, bounce and emission before increasing contrast. Check nearby highlights. |

#### Soften a local transition

For an intended bend that reads too crisp, hold its defining curve and ease support loops apart along adjoining planes. A weld alone cannot guarantee continuous slope. On splines adjust neighboring controls. Recheck evaluated edges.

For accidental pinches protect contacts, silhouette, low points, paired volume and designed folds. Spread the turn locally by surface distance where spacing varies. Fair existing creases on the surface itself. Smoothing displacement alone can preserve them. For inward fades use `6t⁵ − 15t⁴ + 10t³`, `t` clamped from 0 at border to 1 inside. First and second derivatives vanish at both ends. Check perimeter stripes and opposite-view volume. Refit affected layers.

#### Interactive inspection

When requested or stills leave doubt, use Blender or the [offline inspector](scripts/inspect_surface.py). **Save failing view with revision and replay after edits.** Keep frame, target, turn, tilt, pan, zoom, light, layers and display settings. Test navigation, clay, real edges, maps, return to full model and moving light at fixed view.

~~~sh
blender -b --factory-startup --disable-autoexec current.blend --python-exit-code 1 -P scripts/inspect_surface.py -- --collection Asset --support Body --before old.blend --compare-seams --out inspect.html
~~~

Open locally in WebGL2. Try `--angles 24 -32 --light 67 32` (turn, tilt, camera-relative azimuth and elevation in degrees). Repeat `--object` for individual meshes or use a collection. Repeat `--support` for layers to keep. Optional `--before` needs aligned names, pose and units. With verified matching evaluated indices add `--corresponding` for signed travel along earlier normals and tangent distance.

Save view JSON. Reload in viewer or via `--view saved.json` at matching frame, units and options. Confirm simplified normals and edges in Blender. Judge materials, ink and cast shadows in target renderer.

### Mesh review

Activate the intended scene and layer on a copy. [Report options](#blender-python-helpers) apply across review scripts.

```sh
blender -b --disable-autoexec model.blend --python-exit-code 1 -P scripts/mesh_review.py -- --collection "Asset" --self-crossings --out cage.json
blender -b --disable-autoexec model.blend --python-exit-code 1 -P scripts/mesh_review.py -- --collection "Asset" --evaluated --self-crossings --out view.json
```

`--collection` includes children. `--prefix` narrows scope. Unfiltered covers active-layer meshes, even hidden. Check instances separately. Count per object, deduplicate shared data for storage. Inspect winding, boundaries, short edges, tiny faces and loose pieces. Lengths use world Blender units (BU), tolerance scales with size. [Weights](#interpret-binding-weights) use cage in both reports. Test thickness, UVs, shading, constraints and performance separately.

`--quad-turns` checks reversed corners, folds under either diagonal and convex warp between splits. Compare warp to local wall thickness with e.g. `--thickness .001` in BU. An alternate split tests sensitivity. Use Blender loop triangles for Blender contact and verify export splits separately. Use the helper's checked keyless snapshot for keyed subdivision. Mismatched key lengths can crash direct BMesh loading.

#### Check for crossings and gaps

- **Within.** Check cage and evaluation, including inner shells, at rest, partials, extremes and relevant mixes. Match render settings, set pose, update view layer and call `review(obj, deps, self_crossings=True)`. Use `deps=bpy.context.evaluated_depsgraph_get()` for evaluation, omit for cage. Omit `--self-crossings` for counts alone.
- **Between.** Test [paired collections](#check-a-moving-assembly) including lining against skin. At both stages check intersections before nearest samples. Positive gaps can coexist with crossings or floating. Check containment and section both surfaces along contact direction. Nearest points may hit sidewalls.
- **Locate.** In `self_crossings` read `pair_count` and `pairs` with stage-specific triangle and polygon indices and `world_point`. Cluster hits. Slice host and attachment nearby. Disable modifiers backwards. Fix first failing stage, retest stack and refresh indices. Document intentional embedding or [buried compression](#shape-the-joint-before-checking-for-clipping) and limits.

The BVH scan tests finite segments against triangles both ways for strict interior crossings without shared vertices. Inspect `unresolved_candidates` and `unresolved_triangles`. Zero hits can miss boundary, shared-vertex, coplanar, degenerate, tiny and near-parallel cases.

### Delivery checks

- **Saved scene.** Check dependencies, controls, camera, materials and actions. Disabled auto-execution can block working drivers. Distinguish static poses, controls, rigs, animation and simulation.
- **Render or clip.** Inspect delivered frames at size. Watch for popping, drift, flicker, brief clipping and [acting cues](#check-character-identity-in-motion). Step through faults.
- **Export.** Sample early. In destination compare final scale, axes, geometry, shading and timed motion. Check a [textured bend](#check-textures-through-a-bend) and mixed expression through weakest dressed turn. For lost blink or speech inspect bindings and overrides. Disclose untested targets. Blender round trips cover Blender only.
- **Real time.** Count split vertices, triangles, slots, texture cost and joint influences. Judge at gameplay distance. Profile expected instance counts in a representative scene before claiming performance.
- **Print or physical fit.** Verify units and dimensions per solid. Check watertightness, orientation, internals, crossings, walls, gaps and pivots against process tolerances. Inspect exported sections or slicer preview.

#### Animated GLB in Three.js

Compare source, full and optimized exports in target loader and renderer. Check pigment, UVs, tangents and attributes. Recreate custom shading under app lights. Relight a bent fold or lock. Toggle toon and outline separately. Label app-only effects.

1. Track primitives despite duplicate names. Use `mesh.geometry.morphAttributes.position[mesh.morphTargetDictionary[name]]`. Numeric names may enumerate out of order. Flag missing or ambiguous matches.
2. Compare decoded morph offsets per target **per primitive** across packing. Names and bounds can survive zeroed sparse offsets. Measure peak travel, moving landmark and protected neighbor in common units. Match patches across topology changes. Include a distinct pose to prove sensitivity.
3. For shading faults check posed normals and morph deltas transformed exactly once. For moving hairlines inspect skin and outline triangles independently. Try both quad diagonals across expressions and repair folds if both fail.
4. Interrupt a fade, restart a fading gesture, release a manual expression mid-clip and check stale weights, jumps and held blinks. Verify planted soles at the intended root speed.

## Matching a drawing in 3D

[Sources](references/sources.md#matching-a-drawing-in-3d)

### Resolve conflicting views

Honor the chosen design and primary view. Rank evidence **by feature**, calibration, visibility and pose. Style cues supply traits. Specific art governs proportions. Prefer originals unless the user adopts a replacement.

- Use front for width, spacing and expression, profile for depth and stance, back for rear construction.
- **Give a reliable three-quarter view decisive weight** for recognition, cheek turn, jaw depth, eye placement, fringe gaps and overlap, especially in anime. Match turn, tilt and gaze.
- If conflicts exceed uncertainty, preserve coherent volume and the best-supported cue. Simplify weaker marks, recheck the primary view and record the compromise. Generated panels cannot verify hidden form.

### Generated character sheets

#### Preserve identity across sheets

Keep the strongest supplied portrait beside the full figure at native resolution. Enlarging adds no information. Mark tilt, ear exposure, cheek and jaw taper, brow gap, iris coverage, smile, fringe gaps and hidden cues.

For missing angles explicitly supply the chosen original. Resolve large head-and-shoulder views **before** a body sheet. Hold expression and haircut at source angle, turn and profile. Compare equal-size heads. Reject drift in identity, age, skull or sweeps. Supply accepted head for identity and figure for pose and costume. Ignore drifted small faces. [Judge the model against the chosen portrait](#head-structure-and-expression). Repeat if target changes.

#### Establish the full figure

For new full-body art start with one master unless otherwise specified. Try this prompt.

> Four full-body orthographic views side by side at identical scale. Left to right, front, 39° toward screen left, strict left-facing profile and back. Keep camera and head level, chin neutral, pose and expression fixed. Turn hips, shoulders, head and gaze together. Eyes look along the nose, away from the camera in angled views. Show each whole figure.

39° suggests 30–45°. Estimate head and torso turns separately by far eye, seam shift and far arm. Select inputs explicitly. Edit one issue, e.g. repeated front panel. Verify unchanged panels and prints. Removing hair, jewelry or clothing detail may suggest support. Check landmarks and label inferred reveals.

Track asymmetry on character. A left clip appears screen right from front, left behind, near in left-facing profile and far facing right. Specify occlusion. For extra profiles and obliques hold front and back fixed. Mirroring adds no evidence.

With regular Python, NumPy and Pillow run `python -B scripts/sheet_check.py left.jpg right.jpg --a-pose` on four separate figures against flat contrast. Supply sheet two only for shared front/back. Omit flag for heads. Hand span assumes rigid symmetry, clear hands and level orthographic views. Check flags against pose, asymmetry and JPEG noise on originals.

### Registration

- Preserve pixel aspect and resolution. Log projection, orientation, scale, pose and crop. Center unflipped with background Fit. Try orthographic for parallels. For photos check lens, sensor, distance versus zoom, vanishing points and distortion. One drawing leaves turn and depth uncertain.
- Use linked copies of one neutral mesh or several cameras. Fit rigid pose and **uniform** scale per panel, head separately as needed. Spread anchors including ear root or other depth cues. Omit disputed and moving features. Downweight uncertain marks. Drop one to test sensitivity. Reserve an independent check.
- Compare opaque and overlaid versions. Reproject both after camera changes. Inspect adjacent angles and the reverse. For turntables match landmarks before using timestamps. Watch for changing hair, pose or clothing.

#### Blender example

In isolation use an unparented neutral mesh about its own datum, facing −Y, Z up. Pass `(name, center_px, xyz_degrees, uniform_scale)` per panel to the [helper](#blender-python-helpers). Top-left pixel center is (0, 0), half a pixel inside. Include source scale, pivot and local offset.

~~~python
q = helper("reference_stage")["Sheet"](bpy.context.scene, original_path, span_BU / span_px)
linked = q.link_views(source, registered_views, screen=bpy.context.screen, alpha=.25)
print(q.verify())  # Plane round-trip in pixels
~~~

The helper hides source. Links share vertices, groups and keys, omit parents, constraints and modifiers. Edit one Basis. Match subdivision or refresh evaluated snapshots. Test a withheld anchor via `q.project(linked[0].matrix_world @ vertex.co)`. Alt Z toggles viewport X-ray.

`q.comparison([linked[0]], opacity=(.06,.6))` adds a backdrop and replaces each supplied study mesh with a private snapshot for frontmost-hit camera color and grazing tint. Rebuild after edits. Keep backdrop behind subject and sheet camera, framing, aspect and pixel grid fixed. Hide guides and unrelated objects. Use Standard with neutral look, exposure and gamma for sRGB art. Tinted folds or backfaces can resemble silhouettes. Transparency can stack hidden colors.

### Optional reference maps

Prefer existing alpha or masks. If needed request one map at a time with Imagegen or Flow’s Nano Banana 3, always from the full-resolution original with pose, projection, features, scale and crop fixed. Overlay on the original, verify target and neighbor, discard shifted or mislabeled spans.

- **Silhouette.** White on black with fine tips and open gaps. Threshold and compare local contour distances both ways. Global overlap hides lost tips.
- **Segmentation.** Give visible parts across a boundary distinct flat fills even within one material, e.g. green face, blue neck, magenta ears, black elsewhere. Omit ink and shading. Reuse palette with color tolerance. Compare visible extent and overlap per part. Neither map proves depth.

### Turntable blockout

Build a visual hull from many silhouettes of one rigid subject at fixed scale, camera and axis. Otherwise use sections. Check endpoints, gaps, shadows and crop. Try 24 samples, withholding some and omitting repeated end. Verify front and direction by landmark. Positive turns move nose screen right. Round forms weakly constrain angle.

In Blender supply ordered `frame_paths` from front. Example assumes green background, 720 × 1280, −Y facing, Z up, pixel lengths at axis. Adapt camera and search extent with margin. Default fits uneven turns around one positive revolution. Supply `turns` in degrees for reverse or partial arcs, `closed=False` for partial. Check order. Optional camera trials minimize uncovered area before finer angular fitting.

~~~python
h = helper("turntable_hull")
masks = [h["load_mask"](p, background=(0,1,0)) for p in frame_paths]
view = dict(center=(360,640), distance=6000, tilt=0)
trials = [dict(view, distance=d, tilt=t) for d in (2500,3500,6000) for t in (0,2.5,5)]
solid, turns, view, score = h["fit_hull"](masks, view, (440,400,1100), trials=trials, step=4, misses=1)
bpy.context.scene.collection.objects.link(h["to_mesh"](solid, 4))
~~~

Score measures missing area on fitted masks with strict carve. Compare `misses=0` and tolerant carve at equal step via `h["coverage"](solid, 4, held_masks, held_angles, view)`. Verify angles by landmark. Check missed and excess fractions at heels, fingers and hair gaps. Expand touched bounds. Blender uses OpenVDB. Build cage from section centers, widths and depths. Reconstruct recesses and omit hull.

### Verify landmarks and contours

**Interpret each span before fitting.** Split at changes of meaning or visibility. Identify the producing surface in another view. Withhold ambiguous spans.

| Mark | Test |
|---|---|
| Silhouette | Track which surface supplies the visible edge as the view turns. |
| Ridge or plane change | Follow the turn in section, clay and moving light, including inside the outline. |
| Overlap or contact | Identify both surfaces, depth order and disappearance point. |
| Ink, shade or material | Hide artwork or change lighting. Require independent support for relief. |

Magnify with labeled grid and stable neighbor. Record ordered pixels at endpoints, slope changes and along curves. Inspect clean art, grid and trace over art between samples. Separate lid from lash, cheek from chin, neighboring locks and gaps. Correct traces first. Check a withheld landmark and opaque result at viewing size.

Use a fresh [Sheet](#blender-example) with model hidden. For grid alone omit `paths`. Replace these example coordinates.

```python
q.comparison()  # Reference backdrop only
box = (120, 80, 320, 190)  # Left, top, right, bottom. Right and bottom are excluded.
visible = [[(151, 140), (173, 126), (188, 124)], [(211, 125), (244, 137)], [(203, 157)]]
grid, trace = q.guides(box, step=10, paths=visible, zoom=4)
```

One path per visible interval, singleton for a ring. Zoom preserves original coordinates. Render separately with `grid.hide_render = True` for traces, then `trace.hide_render = True` for clean art. Exclude guides from export.

### Diagnose a proportion mismatch

Lock scale outside disputed region. Compare evaluated dimensions in BU separately from registered projections. Identify edge ownership including cuff, thumb and occlusion. Independent framing hides scale errors. Test pose before resizing. Preserve gaps, profile and readability.

### Check the form through a turn

Hide details and layers. Compare edges, width and midpoint at shared heights. Openings constrain exposed spans only. Check front width, profile depth and connecting arcs. For an oblique bulge find the contour owner and reshape between approved extremes. Watch for flats and creases. Restore layers and cameras. Moving along an orthographic ray preserves that pixel position but may change visibility, shading and other views.

#### When a detail looks short on the turn

Follow endpoints and interior samples against depth or camera rays. Toggle occluders and [check seating](#fit-a-detail-to-a-curved-surface). For bunching inspect foreshortening and stroke taper. Hide detail, repair faulty support first and refit. Otherwise test depth reversibly while protecting approved span. For smiles [check both corners](#mouth-corners-and-cheeks).

### A practical contour test

1. Sample normal to the stroke at the ink center or relevant boundary. Include thickness in uncertainty. Exclude poor contrast, crossings, gaps and ambiguous ownership. Never connect invisible intervals.
2. Project the corresponding **visible** feature. Inspect 3D hits from another angle. A convex hull loses indents. For star-shaped intervals use interior rays and filtered projected edges. For folds, holes or competing parts use depth-tested contours. Refresh after deformation.
3. Record `(model − reference) · n` for outward unit normal n, positive outside. Project radial errors onto n and reject near tangencies. Balance views or resample by arc length. Compare width where both edges show, corners, slope and profile depth. If within stroke uncertainty seek another cue.
4. For a few changes use falloff, a lattice or sculpt. For many samples fit a small set of section controls, penalizing abrupt curvature changes and anchor motion. Impose only intended symmetry. Reproject each trial. Check hidden depth independently.
5. Compare frozen prior, withheld landmarks and free turn. Trace dents, changed thickness or asymmetry to projection, pose or ownership. Log per region and view source, pose, scale, interval, target, uncertainty, sample count, mean absolute and worst error with location, before/after and decision. Mark withheld and unmeasured spans. Judge smoothed, dressed result at delivery size.

## Character build order

[Sources](references/sources.md#character-build-order)

**For new human characters, start with the closest compatible [bundled face and figure](README.md#choose-a-starting-point)** by style, proportions and expression. Anime bases are 01 Woman, 02 Younger Woman, 03 Man and 04 Younger Man. Choose 05 Realistic Man or 06 Realistic Woman for realism. Honor a specified base, supplied mesh or scratch build. Skip incompatible anatomy or topology.

- **New project.** Run `python -B "<skill>/scripts/baselines.py" 02 --out hero.blend` with the skill path and chosen number. Edit the copy. Portrait and Full figure share one unrigged character. F12 renders the studio. On 01–04 frames 1–24 orbit in EEVEE with Freestyle. On 05–06 frames 1–6 switch Cycles cameras.
- **Existing scene.** `figure = helper("baselines")["append"]("02")` appends an independent collection without the studio or renderer settings. Use the returned collection for name collisions. See [setup](#blender-python-helpers).
- **Adapt.** Preserve subdivision, UVs, edit groups and keys. On 01, 02 and 06 carry shared edits through both shapes. Check support at 1 fitted and 0 with top and hardware hidden. Refit layers. Retarget anime face shading and ink falloff after proportion edits and into head space before binding. On 05–06 protect the Skin UVs, [fine hair](README.md#check-changes), lashes and tear lines.

1. Register art and set scale, stance and motion. Fit or block head to feet including hands and removable proxy hair, clothes and props. Compare overlays and opaque views. Resolve stance and largest proportion error through a turn.
2. **Pass the [rough portrait](#head-structure-and-expression) before detailed hair or costume.** Prove a difficult join in context, e.g. eye with brow and cheek or two fingers with web and palm. Leave joinable boundaries. Test a local edit and any intended bend. Isolate join, pose, subdivision and occlusion for assembly faults.
3. Verify uncovered posed anatomy. Fit to correct support state, then finish hair and accessories. Prototype difficult reflections, transparency and shadows early. Finalize UVs, maps, shaders and binding on stable surfaces.

### Character review checklist

For full figures check **both sides and every join**, including unnamed parts. For local edits follow dependencies. Check [curvature and fit](#curvature-heat-maps) before fitting. Resolve placeholders and accidental asymmetry. Keep continuous anatomy under layers and proxies. Document requested omissions.

- **Head.** Bare skull, cheek, jaw, openings, gaze, ear and neck. Restore haircut and jewelry for portrait, attachments, roots and tips from behind and below.
- **Torso.** Clavicle through shoulder and underarm, resting chest into ribs, back, waist, seat and thigh roots. Look beneath clothing for capped limbs, dents and gaps.
- **Limbs.** Trace bends and roll through wrists and ankles. Inspect both hand surfaces, thumb sides, gesture, every digit, web, knuckle, intended nail, arch, heel and sole contact. Expose both feet.
- **Layers.** Compare bare support, isolated layer and assembly. Check thickness, straps, trim, fasteners and rigid supports individually. Distinguish compression from crossing in section. After reshaping support, recheck evaluated attachments even when their data and UVs stayed unchanged.

### Pose and material response

Find support, pelvic and rib angles, shoulder line, head tilt, gaze and resting hands. Compare silhouette and gaps in intended and reverse views. Preserve specified poses apart from bind. For uncertain attitude try a restrained variation.

In profile mark ear, shoulder, ribs, waist, pelvis, knee, ankle and contact. Compare torso edges at matched heights. Shared shifts suggest placement or tilt, opposing shifts depth. Check arms, cloth and camera. Balance neck to sacrum before arching back or enlarging seat. Check front and both turns.

Compare clay, base color and finished shading under a moving broad neutral source at fixed exposure. Separate gloss, normals and light from underlying planes. Match highlight width, strength and color.

- **Skin.** Broad regional color and roughness. Check scattering against scale, ear thickness and lid/lip clarity. Match graphic shadow breaks. Add pores or gloss only where warranted.
- **Hair and jewelry.** Compare grouped shine with small accents. Keep bevel glints distinct from skin.
- **Directional cloth.** Start dielectric. Compare smooth panel, fold and garment head-on and grazing. Check weave, roughness and tangents across panels. Rotate tangent to test anisotropy. Isolate profile, reflection source and shader for identical hard stripes.

### Fitted clothing

1. **Drape.** Mark anchors, contacts, free spans and excess. Fit a smooth panel over simplified major volumes. Trace edge to first contact. Tension bridges hollows, gravity lowers free spans, compression permits buckling. Account for directional stiffness and [support](#natural-shape-and-garment-support).

2. **Folds.** Try one tension fan or compression group. Trace crests to their causes. Use panel tangent and normal for a broad rise beside a narrower hollow in roll direction. Vary width, depth and taper into seams, contacts or free spans. Keep adjustable by panel, e.g. with a masked relative key. Leave quiet areas. Toggle edge-on. For repeated ridges or stacked corners check anchors, section and reference silhouette.

3. **Openings.** Preserve anatomy. Inspect rim fit, spanning faces, passage, lining, piping and hem from both ends. Compare sheet, subdivision and both Solidify walls at slits, straps, rolls and tight bends. Measure clamped thickness and [self-crossings](#check-for-crossings-and-gaps). Open turn, redistribute rows, vary thickness or build a return. Include thin accessories and scalp shells.

4. **Rim capture.** If nearest points catch an opening extend a fit proxy past it, closing away from contact. Verify normals and fade weights before exposed skin. Where static fits allow hidden changes try Shrinkwrap Inside on body copy inset from real layers. Protect exposed contours. Inspect below hem and recheck garment through required bends.

5. **Sliding or missing folds.** Compare neutral and dressed sections at two angles. On sound geometry sweep a graded reflection strip over fixed glossy cloth. Check spill on trim, hardware and skin. In Cycles try gradient emission, glossy-only visibility and direct emission sampling off. Toggle and relight. Exclude studio helpers from export. For moving creases [test direction inputs](#geometry-and-shader-corrections).

#### Keep raised trim attached

Try one braid across hardest bend. If separate weights slide sample **evaluated outer panel** at fixed material coordinates. Use unique UVs, preserving art. Exclude duplicate walls, lining and ink. Check subdivided seams. Start with independent unmodified trim at applied scale, no second armature or dependency cycle.

Blender 5.2 Geometry Nodes takes one `(u, v, height)` per trim cage vertex. For existing trim project in bind pose onto the intended panel, rejecting remote, reversed or ambiguous hits. Interpolate triangle corner UVs barycentrically. In trim space dot `vertex − hit` with interpolated unit normal for signed height.

~~~python
# In a working copy at bind pose. Replace the panel UV, bone names and angles.
trim = helper("surface_trim")
mod = trim["bind"](braid, sleeve, samples, uv="Seat", compression=fold_weights)
trim["drive_compression"](mod, rig, ("Upper", "Lower", "Hand"), start=70, full=125)
print(trim["check_attachment"](braid))
~~~

- Use `exclude=("Return", "Ink")` for support groups marking generated walls. For seated trim set `max_shift` to the plausible local bind displacement. Missing or ambiguous UVs fail. Verify actual panel and `invalid` indices before and after downstream trim subdivision, through motion and after reopening.
- `fold_weights` remove 0–1 of positive height at full bend. Zero elsewhere. Driver measures flexion from straight at three bone heads. Check pivots and uniform rig scale. Greater of bend response and manual Compression wins. Zero Bend influence and Compression for a bypass. Check straight, partial, deep, twist and release for seated buried edges and internal crossings.
- Move a small sleeve patch on a copy. Compare braid, skin and opposite sleeve at rest and bent. Edit `Trim | UV and height` for slide or relief. Ordinary cage edits add object-space offsets that may turn incorrectly.

## Head structure and expression

[Sources](references/sources.md#head-structure-and-expression)

**Before detailed hair or clothing, match the intended person, apparent age, head shape, expression and attitude in a rough portrait at the original angle.** Resolve likeness failures even if contours pass.

1. **Match.** Include neck, shoulders, rough hair and opaque feature colors. Match projection, tilt, turn, gaze, expression and head size. For small [originals](#preserve-identity-across-sheets) compare at native head size. Test slight camera changes against independent landmarks before sculpting a subtle mismatch. Label inferred detail. Judge face, skull, haircut and smoothness separately.
2. **Isolate.** Hide hair, ink, makeup and eye art. Match bare views where available. In profile trace crown, forehead, brow, bridge, tip, lips, chin, throat and skull back. From above, below and both obliques check [cheek and jaw](#check-facial-volume), lid seats and lip corners. Sweep a reflection from lid to smile. Check kinks in sections, edges and [curvature](#curvature-heat-maps).
3. **Read.** Name gaze target, tension, quiet areas and nearest wrong expression. Judge eyes and brows with mouth hidden, then mouth with cheeks, then whole. Restore fringe, lashes, ink, shadows and shine singly. For age check cheek height and fullness, lower-face length, jaw taper, chin projection and relative eye size. Isolate smile lift, framing and light before reshaping.
4. **Decide.** At viewing size compare exact profile, a nearby turn and a low oblique, bare then with eyes, lashes and brows. Follow brow–lash gap, exposed iris and continuous sweep from chin along jaw toward ear and throat. **Reject a lost gap, second ledge, clipped chin or wrong expression even when outlines match.** Include a withheld turn where visibility changes. Save approved cues and view. Recheck whole head and figure after local edits, shading and motion.

For a ridge or hollow beside an eye, trace first visible skin in adjacent cuts. A hidden lid fold can reverse the apparent turn. In a matched section compare eye surface depth at center to the line joining skin just beyond both rims. Check lid clearance and [related heads](#judge-a-region-before-moving-on). Match intended projection without imposing one depth on every face.

### Build from the openings outward

Start with cranium, facial wedge, ear roots and neck insertion. Rough in eyes and framing early. Establish forehead into temples, brow over socket, cheek over mouth, nose base, muzzle, chin pad and jaw turn. Even shallow graphic features need the designed plane changes in clay.

Lay lids corner to corner over globe or curved guide. Extrude short strips into brow shelf and cheek. Wrap mouth seam around muzzle with short returns and lip rows. Join broad skull spans. Pair closing landmarks, sample full contact and redirect excess rows away from folds. Test partial and full closure for sliding corners, gaps, pinches, exposed interiors and stretched art. For stills [test a local edit](#test-the-editable-source).

### Ear construction

- Place upper root, widest turn, lower attachment and lobe beside temple and jaw. Check upper rim and lobe stand-off from front and rear. Shape cup back into skull with a crease behind the free rim. Check thickness edge-on.
- Roll helix from inside bowl over top, thinning toward lobe. Use outside wall, rounded crest and inner return with varying overhang. Recess concha, branch raised antihelix into unequal arms around a hollow. Oppose tragus and antitragus across a notch. Let lobe attach or hang as drawn.
- Route a strip into the fork. Separate bowl and notch boundaries. End rows on quiet planes. Check subdivided root, fork, lobe, stud and hair clearance in both turns and profile. For anime match detail to lids and nose. A curled rim, broken fork, bowl and lobe may suffice. Try grazing light before deepening.

### Jaw and neck

#### Check facial volume

**A drawn jawline may follow the side plane toward the ear, becoming silhouette only under the chin.** Check [3D hits](#a-practical-contour-test) from below and front. If a trace covers only midline and underside report that limit and locate the lateral angle separately.

- Cut horizontally at cheek prominence, smile corners and jaw. Compare width and reach separately. Follow side plane toward ear. Cut vertically at center and both sides to separate cheek, border, underside and throat.
- In low and opposing obliques follow far cheek taking the silhouette, exposed smile and rear jaw rise. Locate hard bands below eyes, bulges beside mouth and shelves above neck in **both curvature maps and fit error**. Judge fullness against art.
- For inflated cheeks with correct outlines, test reduced forward projection or a higher broader transition. Preserve eye seats, mouth corners and chin. Recheck width, profile, expression and age.

#### Follow the jaw into the neck

Protect chin tip and taper. Trace where the lower edge rises, sweep length, turn toward ear and throat setback. A premature rise flattens the rear jaw. Control cheek, side edge, underside and throat independently. Inspect from below opposite the light. Toggle ink and move light separately for double shadows.

If an intersection dictates shape, isolate the parts. For continuous skin route chin to ear, then underside, sides and nape into an open neck loop. Check front width, underside ridge and secondary edge behind ear. Test modular seams through the turn.

### Mouth corners and cheeks

For a short profile smile [test occlusion and foreshortening](#when-a-detail-looks-short-on-the-turn), stroke taper, lip support, corner depth and cheek separately. Through high, level and low turns compare **each** corner to center via orthographic `(corner − center) · camera_up` or projected perspective heights. Verify visible seam. Averages hide reversals.

Prefer shorter strokes to pits, shelves or lost expression. Preserve dimples and asymmetry. For a second crease inspect normals across it, then [ease cheek](#soften-a-local-transition) protecting lip seal and jaw. Refit strokes and shells. Check doubling, clipping and lost smile tips.

### Anime-specific face construction

Respect intentional omissions. For open designs study comparable genre, angle and expression. **Try live toon shading on the rough head.** Hold a slight turn. Sweep key azimuth and elevation separately through mouth and chin transitions. Reject stray patches, doubled jaw bands or changed expression. Recheck neighboring angles and turn under fixed light. Compare clay, sections and [hard and soft keys](#diagnose-a-visible-break) before reshaping.

1. Compare cheek/chin widths, nose–mouth–chin spacing, smile relative to eyes and fringe gaps. Check a true profile at equal scale in short intervals, especially bridge, tip, lip closure and chin. Compare guide sculpt with evaluated cage. For a doubled nose hook on the turn isolate shape, shadow and ink.
2. Shape far cheek from below outer eye toward jaw. Turn slightly each way. Adjust neighboring rows for smooth silhouette travel without a permanent crease. If only the turn looks broad try narrowing rear jaw at fixed front cheek span. Check temples and brow step into inner eye.
3. Separate slant (corner line), opening (lid margins at iris center) and gaze. Trace opening extremes excluding liner and lash extensions. Compare upper and lower iris coverage, side whites and brow gap along its length. In matching fronts compare opening height / iris spacing and iris spacing / face width. Use ranges for sparse pixels.
4. Sample both lid curves inner to outer to bound graphic eye patch or mask. Derive lash roots from upper margin. Keep iris and pupil in eye coordinates under lids. Remapping to a shrinking patch squashes them. Check aperture change, contact, lash band, tips, crease and glints edge-on.

### Anime expression and appeal

Preserve signature lid curves, slant and spacing. Try placement before redrawing. Hold camera, light and unrelated cues fixed. Reset between alternatives, refit details and reconnect related motion. For a pasted smile try cheek and lower lid response at fixed mouth width. Respect deliberate restraint.

| Symptom | Isolate first |
|---|---|
| Smile reads as glare | Soften inward brow slope, flatten outer upper arc, try a short level lower lid or taper toward nose, one at a time. Hold smile and gaze. |
| Eyes too wide or intense | Hold lids and gaze. Vary iris size against lower and side whites, then pupil size against colored ring. Check downward glance separately. |
| Restrained looks startled | Hold slant, iris and gaze. Test upper coverage at pupil, then where lower lid rises. Separate brow gap from fringe. |
| Opening matches, gaze drifts | Hide glints. Check pupils and exposed whites against one shared target. |
| Far eye too wide, white leaks or slant reverses | Follow occlusion by bridge or silhouette. Curve outer corner back with inner corner and gaze fixed. Check high, low and reverse turns. Rotating a flat panel can move the error. |
| Raised eye patch | Hide eye. Restore brow, inner corner and cheek turn first. Then check shell projection, edge contact and lash thickness. |
| Styling changes focus | Restore brow, lashes, fringe, shadow and ink individually. Identify dark marks and preserve sclera color across lighting. |

### Anime facial shading

- Check active output. Shader to RGB requires EEVEE. Test a flat Cycles ramp there before reshaping. Compare Standard and final color settings. [Isolate outline shadows](#fit-a-detail-to-a-curved-surface) for speckles.
- At viewing size balance dark upper band, iris gradient, pupil, white and lower rim without glints. Keep lid shadow separate. Group upper tips with deliberate breaks and taper. Match lower lash weight. Simplify merged marks or try a darker local hue for softer ink.
- Toggle ink, cast shadows and altered normals separately. For ambiguous marks inspect diffuse before banding, color line sets separately or display the mask on each affected material. A lip seam can still cast through a skin-only exception. Check shared materials elsewhere too. Compare light paths at patch center and edge. A bright spot can be exposed skin surrounded by shadow. Check fringe, nose and smile corners for pops, reversal or frozen shadows.
- For broken bands on smooth cheeks try Normal Edit Radial with a head-following target, feathered group and modest mix. Protect lids, nose, lips and jaw. Directional face shadow maps require [explicit approval](#geometry-and-shader-corrections).

For bright islands on sound geometry [limit excess light with a smoother cheek normal](scripts/face_shader.py). In a private EEVEE group use white zero-roughness Diffuse BSDF → Shader to RGB → RGB to BW → face ramp. Measure nose tip, lip seam, chin bottom and cheek half-width in object space or a head-following Empty’s frame (`head=frame`, −Y forward, +Z up).

~~~python
limit, chin = helper("face_shader")["insert"](ramp.inputs[0], nose=(0,-.135,1.557),
    lip_z=1.527, chin_z=1.492, half_width=.08, mask=skin_weight, chin_input=diffuse.inputs["Normal"])
~~~

Use a scalar mask or `region=(center, radii)` for a soft ellipsoid. Optional `chin_input` tilts normals down below the lip, fading toward ears. Check shared normal users, both profiles and nose definition under high and rear light. Zero Strength and Turn to bypass.

#### Live catchlights in EEVEE

In Blender 5.2 insert glossy response just before display into an existing **lit** color on a private material. Remove fixed glints and duplicate coat.

~~~python
eye = helper("eye_shader")
# display is the final Emission node, with its Color already linked.
# iris_mask and gaze_center are output sockets in the same shader tree.
coat = eye["insert"](display.inputs["Color"], mask=iris_mask, uv="Iris", center=gaze_center)
coat.inputs["Strength"].default_value = .9
~~~

For modeled cornea omit `uv` and `center`. Shallow eyes need clean tangent UV, U across and V up. Share iris center `(u, v, 0)`. Dome adjusts the clear normal around it. Mask eligibility. Let light and view place glints and lids occlude them. Use Roughness and lamp size for spread, Threshold and Softness for core. Check both eyes through blink and glance for focus, lash merges, fixed or floating glints and lid crossings. Bypass at zero Strength. [Relight](#geometry-and-shader-corrections).

## Anime hair and highlights

[Sources](references/sources.md#anime-hair-and-highlights)

Match the particular drawn shapes. For realistic fibers follow the destination groom workflow. A UV root may translate without turning the strand. After skin edits compare direction, exit, re-entry and tip clearance including radius. [Sample bound curves](scripts/groom_review.py) on 05–06. Refit affected strands and recheck after reopening.

### Establish the haircut

1. Mark part, crown, lifted roots, eye and brow openings, exposed ears, jaw sweep and nape on registered views. Trace curves, overlaps, tip gaps and asymmetry.
2. Seat continuous foundation along hairline and under gaps. Share upper surfaces and spread roots along part and hairline to avoid a pinwheel. Scatter by area, rejecting opposite-side hits by depth and normal from planting direction. Check above part, behind ears and inside thickened shell at gathers.
3. Set principal tips and work back to roots. Control edges independently over a shared head section. Span with shallow convex sections. For lifted fringe rise to a crest then turn down toward brow. Use ordered 3D stations where heights repeat. Resolve profile before thickness.
4. Split only to change silhouette, frame eyes or express overlap. Vary widths, spacing and valleys. Merge repeated petals into longer curves. Add wisps visible at delivery size. To expose an iris edit inner edge at eye height, retaining crest and tip. Check far eye and refit accessories.

### Fit both edges of a lock

- Pair **physical** margins at root, crest, crossing, widest span, curl and tip even if screen order reverses. A rounded silhouette can migrate. Exclude hidden points.
- In registered level orthographic views azimuth a from −Y toward +X projects to `(x cos a + y sin a, z)`. Fit margins by weighted least squares on reliable openings and depth cues. Inspect residuals and withhold view or landmark. For one view label depth inferred from support. Use actual projection for tilt or perspective.
- `fit_edge([(azimuth_degrees, trace, confidence), ...])` returns XYZ stations and per-view reprojection distances in model units. Use `(u,z)` or `None` per station and two independent views per fitted point. Confidence may vary per station. Missing or zero weight yields `NaN` residual. Give `support` one ordered XYZ polyline per attached row, else `None`. Fade `attach` from 1 on support to 0 free.
- Seat roots on intended arcs. Check clearance across rows. Lift sections together and ease into neighbors with roots tucked. For visible undersides join rounded face and shallower return at both margins. Maintain outward direction, vary thickness separately from width, taper both into tip. Check subdivided margins, reversed rows and inside bends. Unseen backs may stay open.

### Group long hair before detailing

Pull scalp rows from hairline and nape into tie. Compress under fastener, expand beyond. Carry tapered core along main sweep. Split or end before intended gaps. Wrap flattened locks, staggering twist, release, crossings and tips. Hide accents and shine to test mass, then core to locate gaps. Look behind tie and below tips.

Share the [motion chain](#animation-and-secondary-motion) through tie and core. Let free lengths lag. Check turn and stop against jaw, shoulders and collar for slip or exposed core. Follow inner fringe at neutral and raised cheeks. Ease head-space rotations around contact. Full-cheek proxies may overcorrect neutral. Verify clearance, eye framing and loop seam.

### Separate form lighting from linework

With gloss off and mesh fixed, isolate the cause.

- **Inflated locks.** Blend local shading normals with a head-centered sphere or ellipsoid gradient `(position − center) / (r * r)` componentwise in one space. Normalize. Compare local, shared and blended under one sweep. Favor shared on fringe and local at curls, tips and returns. Keep geometric normals for fit.
- **Blank cap.** Check lit and shadow palette under actual illumination. Try real fill or environment with key fixed before adding locks.
- **Striping or lost layers.** Store across/along coordinates and distances to each edge separately. Take minimum **after interpolation** in shader, then remap narrow range to ink. Earlier minima can fill faces spanning both margins. Vary marked boundaries, taper ends, soften shared roots and align accents with flow.

### Light the hair at render time

Use smooth tangents across groups. Match width, tint and rhythm. **Derive position every frame.** Vary threshold for scallops. Mask filler, returns and tips. Never paint the band or shadow.

The Blender 5.2 EEVEE shader shapes the sum of glossy responses at seven normals around the tangent. Shader to RGB reads diffuse and glossy lighting. Emission displays it without named lamps or scripts.

~~~python
# Lit EEVEE study with camera. Pass corresponding left and right rails.
bang, mat, checks = helper("hair")["live_lock"](bpy.context.scene.collection, "Fringe", left, right,
    depth=[.05,.10,.10,.06,0], outward=(0,-1,.4), surface_weight=[.5,1,1,.25,0])
print(checks)  # Reflective triangles and evaluated tangent continuity
mat.node_tree.nodes["Live hair"].inputs["Strength"].default_value = .26  # Zero bypasses gloss.
~~~

- **Shape.** Paired parent-local XYZ rows. `depth` is outer rise, `underside` defaults to .35 times rise. Aim `outward` away from support at root. Only final pair may coincide at zero depth. Default two subdivision levels preserve UV boundaries. Supply linear RGB `base` or reuse `material` for shared controls. See [sample rails](scripts/hair.py).
- **Flow.** `HairFlow` U along, V across. `HairSurface` weight 0–1. On existing meshes use `material(uv="Flow", mask=None)` or name a weight attribute. Swap axes on a dedicated UV copy if needed. Check collapsed UVs and nonzero eligible count.
- **Jumping tip glints.** On evaluated triangles/quads `tangent_report` locates lowest adjacent reflective U-direction dot and world midpoint. Near 1 is aligned. Inspect drops and seams in moving light. Triangulate n-gons on a copy. Weld 3D tip and center each UV tip over its span. Feather `surface_weight` near roots or tips.
- **Tuning.** Try white Sun near 3, soft environment and zero Breakup. Roughness sets spread, Threshold cutoff, Softness feather. Check engine, eligibility, flow and reflections before lowering threshold for lost shine. Raise for washout. Restore Breakup and tune Frequency per UV span. Broaden isolated spots or reduce contrast. Time warm frames apart from compilation.
- **Other renderers.** Try live anisotropic gloss in Cycles. In runtime normalize deformed tangent T, view V and direction to light L in one space. Project T onto shading plane and renormalize. Center near `abs(dot(T, normalize(L + V))) = 0`. Skip degeneracy and backlighting. Weight each contribution by light color, intensity, attenuation and shadow visibility.

### Review the rendered result

Toggle gloss and [relight](#geometry-and-shader-corrections). Track shine against landmarks. Check overhead, rear and both turns for exposed scalp, floating fringe, lost eyes, repeated tips, seams and rings. Move head and camera separately for jumps, flicker and slip. Judge portrait and delivery sizes in target renderer.

## Bust modeling and garment support

[Sources](references/sources.md#bust-modeling-and-garment-support)

### Establish the chest first

Isolate ribs, pectorals, clavicles, shoulders and upper arms. Set arm direction and both underarm folds. Protect upper chest, back and arms. Keep a recoverable foundation, e.g. volume key with gradual falloff. For shoulder shift or arm bow on toggle check influence and topology first. Label inferred depth, pressure and contact. Openings constrain only exposed contours.

Block each side by chest-wall footprint, width, projection, direction and height of fullness. Try oriented ellipsoid guides with a small quad patch near prominence. Vary surrounding row centers, tilt and spacing into sternum, ribs and pectoral. Turn arm opening independently. Move low point at fixed reach, upper slope and shoulder, then reverse. Check central and outer ring imprints.

#### Build the resting volume in sections

Mark posed gravity and varying attachment heights. Trace inner, central and outer curves **in order** over fullness, under low point and back to chest. Peak projection, low point and attachment may differ. One depth per height loses upward returns. Give underside its own rows.

Connect landmarks across width, staggering turns. Wrap edges around ribs and share perimeter indices. Avoid one torso-wide height multiplier. For low weight let upper taper feed broader fullness below. Reshape a straight lower ramp directly. Lowering the peak alone can leave it intact. Allow shallow returns where warranted. Keep folds distinct. These guides describe one pose.

### Verify the unsupported form

**Disable garment and support before fitting.** Save rest in intended pose. Softening fitted shape may retain cup contour. Mark upper, inner, outer and lower roots. Compare [both sides](#compare-paired-forms) overhead, in true profile and low oblique. Cut vertically at several widths and horizontally above, at and below fullness. Separate fold from lowest point. Rebuild ball-like joins from chest wall.

Follow approach, contact and release above and below. Preserve separate inner walls and intended gaps after subdivision. Inspect [both curvature maps and fit](#curvature-heat-maps) across upper transition, outer attachment and lower return. Check narrow bands or peaks along and across low point in adjacent cuts. Spread accidental pinches while preserving weight.

### Check the transitions

| Matched sections | Fault and response |
|---|---|
| Vertical at several widths | Shelf, sudden rise or guide outline. Lengthen taper, checking curvature even where tangents agree. Preserve lower return. |
| Horizontal at several heights | Ridge into arm or second groove. Preserve front armpit fold, soften intervening span, wrap volume around ribs and check opening. |
| Side to side at successive depths | Sharp crest, flat span or high trough. Spread turn across width and ease depression toward upper chest. Preserve contact farther forward and recheck projection. |

### Natural shape and garment support

Preserve verified rest and approved fit. Label inferred rest. Make substantial support reversible. Trace forces from cut, stretch, relaxed size, lining, fastenings, anchors and hidden layers. Separate cloth strain from pressure and padding or shell thickness from displacement. If uncertain test passive first and state assumptions.

| Evidence | Response |
|---|---|
| Loose or light tension | Leave body intact. Touch high points, bridge hollows and fall free. |
| Tight anchored panel | Assess local flattening, reduced projection and redistribution toward less constrained areas. Compression alone need not lift. |
| Band, cup, sling or structured bodice | Locate support below and beside. Judge lift, gathering, separation and projection independently. Protect ribs, arm and shoulder. |
| Restrictive rim or poor fit | Inspect adjacent slices. Where supported by the art, shape a shallow indentation with soft return or displaced fullness. A gap can indicate mismatch. Avoid automatic grooves or overflow. |

### Verify garment support

From identical cameras compare rest, supported body alone, smooth shell and folds. Track height, projection, width, spacing and lower contact in one chest frame. Investigate volume changes across slices or pure translation under compression. Test support controls alone, mixed, intermediate and at swap endpoints. Trace lower and outer returns across masks. For dents check displacement, falloff, relative key, mix and masks. Verify restored rest after reopening.

Fit to that verified state. Check opening, trim at peak, center and underarm and [evaluated thickness](#fitted-clothing). Recheck after either layer changes. Test arm elevation and transitions for motion. Report poses and layers tested.

### Anime-specific interpretation

Preserve exaggerated relationships to ribs, waist, arms and costume. Identify short outer marks as possible overlap, hem, shadow or fold by toggling layers and turning. Compare art angle and neighbors under ambient plus one directional light, then intended shader. Isolate rim or tint before deepening.

## Arm modeling

[Sources](references/sources.md#arm-modeling)

### Check the whole arm

Expose shoulder through hand before fitting sleeves or gloves. Place joint under deltoid, elbow axis and wrist center in front and profile. Check rear and oblique for abrupt turns. Separate carrying angle, flexion and palm rotation. Hold hand center, orientation and gesture. Work from both ends. Revisit pose or projection for length faults. Compare forearm maximum, wrist minimum and palm width and depth before resizing hands.

### Shoulder transitions

Trace clavicle ends over deltoid around to scapular spine, tapering down arm. Join chest fold to rear fold across recessed armpit floor. Check blade planes in moving light. Slice below opening against ribs. Separate rest ridges from [reach defects](#shape-the-joint-before-checking-for-clipping).

For remeshed guides keep originals and production cage. Blend locally, fading where normals align or oppose to protect creases. Avoid abrupt cuts. For signed distances a,b negative inside and k positive, compact smooth minimum is `min(a,b) − max(k − abs(a−b), 0)² / (4k)`. Maximum change k/4. Skip zero width. Faceted nearest-normal signs are approximate. Check cap, dimples and ripples.

### Shape the elbow and forearm

- Vary depth, width and orientation from deltoid to wrist. Flatten triceps tendon above rear tip. Place both side prominences and tip, near a line in extension and triangle in flexion. Offset their arcs. Compress inside hollow and preserve outer tip without a circular groove.
- Carry radial mass from above outer elbow toward thumb and ulna from tip toward little finger. Taper fuller proximal forearm to flatter wrist. Use palm and thumb for final orientation. Distribute twist along shaft. Match wrist outline and next rows to avoid a welded bulge.
- Verify row rotation, spacing, inside compression and outside stretch. Check internal caps, disconnected borders, normals, crossings, attributes and keys after joins. Protect shoulder and hand. Restore layers separately and test flexion, roll and wrist motion.

## Hand modeling

[Sources](references/sources.md#hand-modeling)

### Establish proportions and joint centers

Measure wrist center to middle knuckle and across index to little knuckle. Mark knuckle centers, webs, bends and nails separately. Distinguish joint-to-tip length from exposure beyond the web. For curls use a neutral copy or chain length. Take stylization from the art and check grouping and opposition against a comparable real pose.

1. Block heel, thumb and little-finger pads, hollow and transverse arch. Stagger four knuckle centers. Run broad forms toward wrist along metacarpals. Check each against its joint in bare clay.
2. Prove two adjacent digits with palm. Stagger openings along arch, varying root depth and distance from wrist on each side. Turn rows through saddles so webs reach farther on the palm. If fingers emerge from one shelf, rebuild individual openings.
3. Shape each segment on its axis for length, width, taper, flatter back and pad depth. Leave bend room and redirect surplus rows before wrist. Test index and little finger separately. Refit pads, nails and cuffs after changes.

#### When the hand looks oversized

Compare neutral wrist–middle tip to elbow–wrist and stature. Check [wrist taper](#check-the-whole-arm). Measure index-to-little knuckle breadth without thumb. Compare projected spans with and without it. If only thumb adds excess test base and first web. Try forearm roll and grouping separately before scaling.

### Thumb, webs and gesture

Cut an oblique opening around the thumb mound. Feed heel and index web separately. Oppose thumb pad to finger pads. Hide the body and check the gap from palm, back and along it after subdivision. For reversed index contours hold the root and redistribute web rows. Check the little-finger edge separately.

Trace the thumb from wrist through mound to pad. Cut perpendicular to its local axis beyond the web, through the joint and toward the nail. **Compare width, depth and center path together.** A narrowing shaft can bulge front to back. A hook can come from concentrating the bend at the tip. Preserve intended knuckle and pad relief. [Measure resting digits](README.md#check-changes) with [digit_sections.py](scripts/digit_sections.py). Discard partial cuts into the web.

### Relaxed hands and joint relief

- Block palm wedge, grouped fingers and opposing thumb. At figure scale trace both forearm edges through wrist to knuckles. Identify lead finger, followers and largest gap. Resolve tense wrist, abrupt palm bulge and thumb angle before splitting.
- Isolate each digit. Trace joints, pad and taper from the nail side and edge-on. Sight down the tips for nail fan, curl and web depths. Distribute curl along the joint chain. Let the web follow the thumb.
- **Return to the whole hand against the body.** Replay the failing view, nearby turns and reverse at delivery size on both sides. Track which tips appear and in what order. For a peg-like thumb, doubled hook or fingers merging into one slab, test forearm roll, knuckle stagger and root directions separately before spreading tips. Allow natural overlap.
- Shorten inside rows into the pads and carry longer back planes. For beaded joints hold centers and reduce repeated side flare. Spread abrupt hinges across sections. Compare bare clay before restoring creases, nails and tint separately. Resolve grouped contours before tendon detail.

### Fingertips and nails

Align pad, bed, folds and plate to terminal segment. Vary by digit, often flatter across thumbnail. Check skin beside corners, rounded pad and side walls with and without plate.

- Turn root and lateral folds over plate. Crown across width and length. Evaluate procedural curves at actual positions of inset and support rows to prevent transverse ridges.
- Where visible extend free edge beyond bed with thin rounded rim and underside meeting flesh. Short nails may leave pad beyond. Section lengthwise for trapped edges. Taper pale margin along detached portion. For pinched highlights carry terminating rows around rim and inspect endpoints below.
- For simpler geometry tuck open patch under folds and shape free edge. Painted nails can suffice at distance. Check above, both turns, profile and below in color and clay. Apply to toes too.

### Fit gloves

Fit on posed copy retaining knuckles and tips with reduced nail and crease relief. Check real hand and arm through cuff. Limit offsets between fingers. Inspect both web surfaces. Let tension bridge palm hollow. After nail or pose changes check grazing reflections, containment and crossings within and between evaluated surfaces. Test opening, closing, opposition and separate nails. Limit static claims to tested pose.

## Legs, feet and footwear

[Sources](references/sources.md#legs-feet-and-footwear)

### Shape the seat and thigh junction

Mark sacrum, outer hip, greater trochanter and thigh back. Roll each side into its own root. A loaded fold may return briefly and fade outward. Control crease, greatest projection and widest hip independently. Check rear, low oblique and profile for bridges or ring grooves. For moving faults [check sockets](#pelvis-hip-sockets-and-upper-thighs).

### Follow the leg from hip to heel

- Locate kneecap, condyles and tibia top in actual bend. Give kneecap a short front plane tapering into tendon and shin. Offset inner and outer turns. Frame rear hollow with thigh tendons above calf. Check both obliques for a knob, sliding joint or pinched ring.
- Section perpendicular below hem, above and below knee, at fullest calf and above ankle. Compare edges, width, depth and centers from front, side and opposing diagonals. Skip hidden spans. Test pose alone. Reshape a broad diagonal between approved spans. Preserve shin and ankle through smoothing.
- Inner calf head typically reaches lower. Let soleus carry contour toward Achilles opposite flatter shin. For rings after hiding boots or hems slice across old boundary for caps, row crowding, slope or abrupt mask. Keep intentional compression in worn state.

### Block the ankle and foot

1. Mark ankle bones (inner usually higher), Achilles narrowing, heel pad and inner and outer ball. Connect heel, higher inner arch, flatter outer border and forefoot. Slope instep toward little toe. Check transverse arch and bottom footprint against support. Restore heel turn and ball before digits.
2. Stagger toe bases over continuous ball pads. Test two neighbors. Move one tip and direction while holding adjacent web and pad contacts. Check below for shelf and above for crossings.
3. Give big toe a broad pad and one interphalangeal joint. Vary smaller lengths, taper, direction and joint rhythm. Bend from each root onto pad. Align nails. Replace flattened end faces with curved grid fills. Inspect every gap on both feet after smoothing, especially first web.

### Fit the footwear

- Preserve rest and reproducible heel pose. Mark inferred anatomy. Set heel seat, pitch, ball and toe box. Bend toes onto support. Rigid rotation can pierce sole. Separate toe spring from heel lift. Allow heel width, instep, girth, longest toes, lining and sole thickness. Fashion tips may extend farther.
- **Check foot to insole separately from shoe to ground.** Section loaded heel, both ends of ball and toe pads after thickening. Measure patch gaps. Check strap compression, forefoot support with raised heels and deliberate arch or toe clearance.
- Compare bare foot, shoe and assembly. Inspect shaft through ankle, calf, knee and thigh, interior rims, trim, strap returns, end caps, heel tip and outsole. Check doubled cage rows and evaluated containment. Test ankle flexion, plant and heel lift for seating and allowable shoe bend.

## Neutral character and rig review

Preserve bind, inverse binds, weights, constraints, keys, actions and retarget reference before rest changes.

1. Match target axes, proportions and pose. Otherwise try balanced A-pose, relaxed diagonal arms, slight elbow/knee flexion, aligned wrists, planted separated feet and space at underarms, fingers and thighs. Expose nonhuman hinges at midpoint. Separate actors and props.
2. Inspect Rest Position and undeformed mesh. Isolate actions, constraints and correctives on a copy. Frame one alone cannot prove bind. Check jaw, eyes, digit spacing, knuckle arc and thumb opposition.
3. Put pivots at bend centers. Aim segments toward next joints with consistent axes and roll. Check mirrored hierarchy, IK poles, spaces and supported IK/FK switching. Grasping hands need articulated segments and opposing thumbs. Document simplifications.
4. Prove one [weighted rig](#skinning-and-corrective-deformation) before repeating. Test isolated and combined bends and intermediates on both sides. Include open, half and gripping hands as needed. Check [weights](#interpret-binding-weights), influence limits and actual skin.
5. Match cleared controls, rest mesh and skeleton. Separate actions, props and presentation pose. Deliver neutral on open when requested. Check exported rest, inverse binds, animation and retarget reference. Report missing clips.

## Build character motion

[Sources](references/sources.md#build-character-motion)

Start with a clear acting brief, comparable footage or permitted capture. Credit sources. Compare front, profile and several cycles if available. Preserve timing and intent independently of capture proportions.

1. Try a short skeleton action with simple shoes before costly secondary layers. Mark support, weight transfer, reach, hip, knee, ankle and sole at contact and passing. Check each frame. For knee snap inspect pelvis height and heel-lift timing.
2. Build a walk around the planted foot and actual sole roll. For relaxed heel-first gait yield at knee, rise over support, peel heel and pass free leg. Adapt to footwear and pace. For crouch or waddle inspect hip offsets, step width, toe direction and trunk lean.
3. Cover legs and read loaded side. Check pelvis shift and tilt, chest counterturn, arms and wrist follow-through. Prepare a wave with chest and shoulder, vary beats and settle. In idle separate breath, glance and support as appropriate.
4. Restore layers. For in-place gait move root at cycle distance / duration. Track loaded heel, ball or toe. Check opposing shoes and calves every passing frame, then hands against clothes. On shared mesh verify rest labels after evaluation. Position-based sides can swap at crossings.
5. Inspect extreme poses, entry and release under arms and behind knees with ink and shading. If playback is unavailable disclose it and compare fixed front and side strips at even intervals. Match phases. Track pelvis height, chest turn, joint angles and spacing jumps.

### Animation and secondary motion

- Track each contact through release, e.g. thumb and index pads against one strand. Combine [subframe checks](#check-a-moving-assembly) with a view along the gap. Confirm sides and touch. After proportion edits retarget from new landmarks, e.g. mouth in head space for a bite. Check grip and full sweep including interruptions and reversals.
- Use fixed and delivery cameras. Track off-axis features or joint orientation when bounds stay constant. Include peaks missed by uniform steps. Match exports by time accounting for frame origin and rate. Check loop seam in pose and velocity. Omit repeated endpoint from encoding.
- **Cloth.** Set scale, clean colliders, pin groups and penetration-free start. Tune steps, distance and damping on repeatable bend, turn and stop. Isolate failing layer and check final surface follows proxy.
- **Chains.** Pin roots, track inertia, solve length and contact, damp free motion. Compare with rigid parenting. Record solver, step rate, collisions, cache or action, reset and rebake. Distinguish constrained chains, simulation and keyed playback.

#### Check character identity in motion

Pick recurring cues, e.g. eyes lead, chest follows a beat later, steps stay short. Separate observed and inferred timing. Identify attitude from unlabeled silhouette. Restore face and layers for gaze, follow-through and contact. Check transfer to another required action or transition at speed.

**One take suffices for clear acting.** For ambiguity or on request compare two. Fix rig, route and camera. Vary hesitation, weight transfer, lift or swing. Match events across timing changes. Use study Actions in separate nonoverlapping NLA strips, Extrapolation Nothing. Check overriding Action. Preview both intervals together. Omit studies unless requested.

#### Test combined expressions and motion

Use a short repeatable transition. Record controls, values, frames and overrides. Test alone, then offset onsets across partial, peak and release. Check neutral for residue.

| Combination | Follow |
|---|---|
| Blink over absent, partial, full and changing smile | Both lid seams, iris coverage, lashes, cheek and reopening |
| Speak while smiling | Seal, open vowel, round mouth, corners, teeth and double jaw drop |
| Look sideways through head turn | Both pupils, shared target and far-eye occlusion |
| Tilt and stop | Roots, tips, earrings and collar through overshoot and settling |

Step every frame of the short transition following one feature. Pair fixed wide view with constant-scale close-up. Watch at speed. Compare first fault to neighbors and mute inputs singly. Inspect mixing and drivers before base mesh. Replay after fix and on export.

For doubled opening give jaw one driver or correct only missing displacement. For additive relative keys sharing Basis build `Basis + desired − current_combined` at full mix in one space. Try driving by weight product. Check singles, partials, mix and release in profile with chin and teeth.

## Skinning and corrective deformation

[Sources](references/sources.md#skinning-and-corrective-deformation)

### Separate the pose from the surface

Reproduce view, frame and lead-in. Hold camera, light, time and facing across variants. Compare armature, plain skin and dressed model. Orbit the same pose to separate occlusion from clipping.

| Earliest failure | Inspect |
|---|---|
| Rest | Form, routing, poles, long faces and room on both sides of crease. Add or redirect rows if needed. |
| Bone path | Pivot in two projections, parent transforms, roll, IK target and pole through return. Correct path before weights. |
| Surface only | Freeze pose. Isolate groups, keys and modifiers. Compare cage, evaluation and destination. |

### Shape the joint before checking for clipping

Shape each side of skin or cloth toward pivot independently. Forced separation can hollow limbs, bow shafts or shift creases. Allow visual overlap only if buried through entry, compression and release in tested views and actions. Fix breakthroughs, flicker and trapped trim. Honor clearance, mechanical, simulation and manufacturing constraints.

- **Elbow.** Follow bones nearly to hinge. Restrict inner weights to crease and spread outer point over wider arc. For facets try local support preserving approved rows and weights. Sight along hinge at several bends, e.g. 60°, 90°, 120° from straight within range. Scrub with and without roll for intermediate slits.
- **Sleeve.** Compare bare arm, plain cloth then ink. Spread axial roll for twisted bands. If cloth hangs as if lowered, test raised drape with elbow flexion. Verify outline returns from compressed armpit, including exported normals and shell. Check competing hair paths on recovery.

### Make a short range-of-motion action

Choose demanding motions **within intended range**. Reserve splits, kicks or deep squats for relevant briefs. Label exploratory stress separately. Hold parent, sample intermediate angles, isolate swing and twist, then combine.

- Hip flexion, abduction and rotation into a required stride or squat. Watch waist, seat, thigh shaft, inner seam and planted side.
- Shoulder reach forward and overhead, then rotate and cross chest. Bend elbow with upper arm still to detect leakage into cap. Track clavicle and underarm.
- Elbow or knee flexion with roll or planted foot. Check inside crease, outer point and width from front and side. Inspect cuffs and trim for shear.

### Review a raised leg from both sides

Trace hip to ankle with slight flexion for bend plane. Track loaded ball or heel through turn. Freeze demanding step and orbit 180°. Mirroring swaps load. Hide bones. Trace waistband to ankle over seat and knee. Sight along inner seam. Follow folds and rows across frames. Try off-axis light and low fill for dark cloth, then restore production lighting.

### Choose the smallest effective correction

1. Try temporary rigid assignment to reveal displaced pivot. Block trunk and shafts before painting bends. Lock unrelated groups. Check leaks across limbs, digits or layers. Keep middle stable with inside bunching and outside lengthening. Check neighboring rows and opposite side after edits.
2. Check roll before distributing twist with auxiliary bones. For repeatable volume loss try local helper or posed corrective driven by relative joint motion. Preserve target sculpt and recompute against changed weights. Verify zero neutral response, nearby poses, mirrors and inactive combinations.
3. Transfer layers only from corresponding panels. Check [trim registration](#keep-raised-trim-attached). Give shot-specific corrections a labeled bypass. Disable with bones fixed, then retime and compare same pose and release. Record linked channels and cache rebuilds.

### Decide from playback

Track bone-space centers for drift, widths for thinning, edge lengths for strain and hinge-axis rays for slits. Use crossings to locate frames. Review reversals at speed and slowed, with withheld motion or angle. Compare identical poses. Report animation edits separately. Verify destination skinning, joint indices, binds, influence budget, drivers, contacts and [textured bends](#check-textures-through-a-bend).

## Pelvis, hip sockets and upper thighs

[Sources](references/sources.md#pelvis-hip-sockets-and-upper-thighs)

### Locate the pivots first

Overlay rest deform bones. Mark waist, widest hip, front fold, lowest point between legs, seat underside, knee and heel in front, profile and oblique. Locate lower-back pivot above sockets independently of parent control. For humans try sockets a third up **bony pelvis**, slightly forward and medial to outer femur bulge. Garment seams cannot locate pivots.

Rigidly weight pelvis and shafts on a copy. Fix pelvis to check forward and sideways knee arcs. For pivot changes preserve rest knees and ankles, recompute inverse binds and recheck reach and plantar contact. With moving pelvis track thigh in pelvis and world frames. Check support, counterbalance and turn timing.

### Weight the surface in regions

Block pelvis to low trunk, spine toward belly and each femur to its shaft. Mask edits by loop arcs. Read all influences at landmarks. A uniform height gradient couples unrelated surfaces.

- **Rear.** Keep upper seat mostly with pelvis. Roll lower edge into thigh over several rows. Spread stretch progressively. Watch for shelf, rising block or one overloaded row.
- **Front.** Follow knee to socket. Preserve rounding and [buried compression](#shape-the-joint-before-checking-for-clipping). For mid-thigh notch inspect blend cutoff or folded skin before moving femur.
- **Sides.** Open leg sideways. Maintain outer contour, start inner transition by leg opening.
- **Center.** Pelvis or shared helper carries seam. Balance symmetric motion, then lift one leg and protect planted inner thigh. Verify mirrored constraints, weights and piping.

### Add a correction for a repeatable fault

Parent helper to pelvis. Map relative thigh motion in matching axes to bounded translation or rotation. Test extremes and neutral. World turn or pure twist must leave flexion correction inactive. Sculpt combined compression and stretch on evaluated duplicate. Verify export constraints, baked or recreated drivers, surviving weights, normals and gaps.

### Review the result

Compare peak compression, lead-in and recovery from moving side, low rear oblique and opposite side. Track seat in pelvis space and shaft in femur space. Check row direction, flipped triangles and crossings despite normal radius and weights. Retain frames and replay without guides.

### Evaluate a rigging reference

Match load, inside and outside views, transition and withheld motion. Verify version, active deform flags, influences, stack, drivers, mute states and garment masks. Disable only proposed mechanism at fixed pose. Test transfer at target density, joints, twist, clothes, motion and renderer. Reject regressions. Treat uninspected demonstrations as leads.

In the Rain study (Blender 5.2.6), similarly named forward and side thigh shapes were muted on jeans and active on shirt. Disabling rear thigh helper constraints changed the seat outline with hip and knee fixed. Hem concealed part of the front fold. Inspect each layer and what actually evaluates.

## Fitting and finishing parts

[Sources](references/sources.md#fitting-and-finishing-parts)

Work in Object Mode on copies. These Blender helpers can change meshes, selection and active object. Preserve geometry, materials, UVs and motion. Snapshot evaluated surfaces for tools that read original data.

### Register before editing

Confirm units, handedness, axes, pivot, rest pose and an asymmetric marker. Identify a real shared feature, e.g. flange seat. Use ≥3 spread non-collinear world landmark pairs. Allow uniform scale only if unknown. Hold out a point or section. Measured dimensions and standoff govern.

~~~python
part, surf = helper("part_tools"), helper("surface_tools")
review = helper("mesh_review")["review"]
bpy.context.view_layer.update()
delta, fit = part["fit_points"](source_world_points, target_world_points, scale=False)
# Optional when fitting two overlapping samples of the same surface.
delta, icp = part["refine_fit"](moving, fixed, initial=delta, indices=seat_ids,
                                max_gap=fit_tolerance, keep=.85)
moving.matrix_world = delta @ moving.matrix_world
bpy.context.view_layer.update()
~~~

Apply once to a free object. Nonuniform parents can distort. Refine close overlaps by rigid ICP (iterative closest point). Limit both patches. Set gap below competing distance. Check retained count, worst residual, normals, withheld points and sections. Planes, cylinders and repeats can slide. For uneven index sampling resample by area. ICP cannot infer labels or offsets.

### Reopen a textured GLB

Compare default import and `bpy.ops.import_scene.gltf(filepath=str(path), merge_vertices=True)`. Merging rejoins matches before custom normals, keeping corner UVs. Hard splits may remain. Keep default for original order, coincident layers or indexed data. Check components, boundaries, normals, UVs and grazing light through re-export. In a 23,998-triangle test 588 pieces became one closed shell with <0.006° normal drift. Later welding altered some normals >100°.

### Choose a repair by defect

Use private unbound copies before groups, keys or UVs. Apply rotation and scale. Review before and after each justified operation.

| Defect | Operation and check |
|---|---|
| Accidental split | Weld below smallest intended gap. Check open and overused edges. Revert and isolate seam if either worsens. |
| Missing cap | Fill selected rim. Bounded hole fill affects every qualifying loop by edge count, zero disables. Inspect wire and section. |
| Reversed patches | Recalculate on closed shell. Verify outside, cavities and mirrors. |
| Solids intended as one | Exact Boolean union. Inspect seam, slivers, internal walls and components. Joining alone retains internal faces. |
| Fragmented sculpt | Voxel rebuild when volume takes priority. Use several voxels through thinnest detail. Compare finer local trial, open gaps, relief and leaks. Small voxels cost memory. |
| Heavy static mesh | Collapse to measured triangles. Check crests, silhouette, boundaries and normals. For deformation plan flow and prove bend. |

~~~python
before = review(work)
# Use only operations justified by the observed defect.
part["clean"](work, weld=seam_tolerance, holes=max_rim_edges, orient=True)
part["union"](work, operand)  # leaves operand in place, exclude it from delivery
part["clean"](work, voxel=voxel_size)
actual = part["simplify"](work, triangle_target)
after = review(work)
islands = part["components"](work)
~~~

For short edges retry collapse from baseline with `post_weld=tolerance` below intended gaps. Verify count, winding, boundaries and discarded triangles on reimport. Components include loose points. Inspect small islands before removal. Even a closed mesh can have bow ties, reversed faces, crossings or zero thickness.

For small internal shells in a solid exterior study section first. `part["remove_enclosed"](work, max_faces=limit)` checks limited disconnected pieces against largest manifold exterior by intersection and six exit rays. Verify removals, silhouette and exported triangles. Avoid for open, overlapping, intentionally hollow, moving or cutaway parts.

### Transfer surface detail

Transfer only [intrinsic inputs](#geometry-and-shader-corrections) by default. Check inherited lighting. Preserve high source. For indexed samples verify order and positions, regenerate after remeshing. On high copy set `surf["point_emission"](high, values, "Base")` with N×3 linear RGB and bake EMIT. For packed data use `data_map=True` to bypass color conversion.

1. Align high and low exactly. Finalize low normals, seams and export triangulation before tangent bake. Check posed silhouette too.
2. Preserve painted UVs. For new bake unwrap without overlaps. Smart atlas can start irregular static parts. Allow dilation and mip padding without collapsing small islands. Reduce margins or split if needed.
3. Compare cage and evaluated `surf["uv_report"](low)` for area, collapse and out-of-tile corners. Area double-counts overlap. [Test paint surfaces](#audit-a-shared-atlas) and verify orientation, stretch and density with checker or stroke. Inspect seam tangents in moving light.
4. Bake one pair at a time on disposable copies. Separate close layers or tailor cage. Inspect ray misses, wrong walls, relief and folds in relit turn.

~~~python
# high and low are visible separate copies. low has no existing appearance to preserve.
surf["smart_uv"](low, margin=.018)
surf["assign"](low, surf["material"]("Bake target"))
normal = surf["bake"](high, low, normal_png, size=2048, kind="NORMAL",
                      cage=outward_offset, distance=ray_limit, margin=12)
surf["assign"](low, surf["material"]("Finished", normal=normal,
                                     albedo=color_png, orm=orm_png))
~~~

Cycles selected-to-active uses one low material. `cage` is outward extrusion in BU. Use DIFFUSE for color alone, EMIT for verified unlit input, AO only on request. Choose fresh PNGs. Pack standalone files and test clean import.

Treat masks, metallic, roughness, AO and normals as non-color. Match target tangent convention via Normal Map node. ORM packs occlusion (default red 1), roughness green and metallic blue. Helper sends occlusion to glTF export outside Principled display. For banding disable tangent map and inspect clay. Try `surf["material"]("Surface", normal=normal, normal_strength=amount)` for amplified voxel steps. Repair dents in geometry.

#### Audit a shared atlas

~~~sh
blender -b --disable-autoexec model.blend --python-exit-code 1 -P scripts/uv_audit.py -- --object Body --object Brows --uv Paint --resolution 4096 --gap-px 8 --out atlas.json
~~~

Group by **paint target**. Identical UV names can serve different tiles. Test one square 0–1 atlas on cage and render subdivision. Match endpoints on the same mesh edge before applying measured `--join-tolerance`. Check collapse, flips, positive-area overlaps within and between objects, density, stretch, tile margin and gaps within search radius. Verify stacks and mirrors. Default sign follows dominant area per island. Inspect negative islands or set `--expected-sign` to 1 or −1. Recheck borderline results.

Isolate paint from lining, rims, bevels and ink. `--exterior` tags generated Solidify and Bevel faces temporarily, assuming original sheet faces out. Verify coverage. Use `--exclude-material` or per-stage polygon masks in `audit(objects, masks={name: mask})`. For subdivision-only flips test UV interpolation first. For one mesh try `uv_report(obj, detailed=True)`.

#### Check textures through a bend

Trace actual UV islands around a moving mark and stable neighbor. Seam flags may differ. At fixed camera, checker scale and light compare checker and marking through rest, partial, peak, twist and return. Watch the same squares for compression, shear, slide and jumps. Sweep light for highlight faults.

Repeat on export by time. For export-only checker distortion compare evaluated shape, weights, correctives and skinning (try toggling Preserve Volume on a copy). If checker holds isolate mapping, tangents and normal map.

~~~python
# obj is the posed mesh. Refresh the evaluated object after each frame change.
posed = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
edges = {"seam": ((.075, .75), (.325, .75)), "control": ((.075, .5), (.325, .5))}
print(surf["uv_edge_lengths"](posed, edges, uv_name="Cloth"))
~~~

Compare world lengths of seam and control edges to their own rest values. Supply actual map and unique UV endpoint pairs either way. Vertex order may change. For ambiguous stacks, changed splits or new layouts match landmarks. Verify map name on import.

#### Multi-view color projection

Project same-pose pigment only. Omit lighting, occluders and unreliable regions. Hold out a view. For orthographic use world eye, target, up and **horizontal** BU span at square pixels. Calibrate perspective separately.

~~~python
views = [dict(image=front_png, eye=(0,-4,1), target=(0,0,1), width=2.4),
         dict(image=back_png, eye=(0,4,1), target=(0,0,1), width=2.4)]
coverage = surf["project_views"](projection_copy, views, min_cos=.35)
color = surf["bake"](projection_copy, low, color_png, kind="EMIT",
                     size=2048, cage=outward_offset, distance=ray_limit, margin=12)
~~~

Projection replaces materials on the high copy. Most frontal eligible image wins per face. Tests corners for framing and centroid for self-occlusion. No other-object or per-texel test, blending or art correction. Subdivide near boundaries. Uncovered local area misses alpha holes. Try conspicuous fallback. Inspect seams, sides and hidden regions. Fill gaps or add views.

### Fit a detail to a curved surface

Deform with support. Inspect between controls and across width after smoothing. Subdivide and refit cutting spans locally. Check edge-on and [through a turn](#when-a-detail-looks-short-on-the-turn).

For doubled ink toggle inverted hull, inspect underlying crease and taper expansion locally while preserving outer silhouette. In EEVEE check shell `use_backface_culling` and `use_backface_culling_shadow` separately. Camera-hidden faces can still cast shadows.

#### Protect a shared outline

Solidify has one active thickness group. On a private cage in Object Mode call `helper("geometry")["outline_taper"](outline, {"Nose": .2, "Elbow": .65})`. Values are remaining width at weight one. Strongest reduction wins. Start with a fresh output name and any active inverted source at original width.

**Rebuild from every original source with the same output name. Never feed the output back in.** Width 1 releases a source. Reserve `rebuild=True` for known older unmarked outputs with complete source lists. Keep animated inputs live upstream. Locked output or animated inversion/width block rebuilding. Verify active group, inversion, drivers and ink on/off in each region, including a pose changing only one.

### Fit a rigid accessory

Mark contacts and required clearance. A badge may touch only at fasteners.

1. Fit length, angle, spacing and ends from two views and grazing. Sample intended patches across evaluated footprint. Verify hit identity and depth. Reposition unsupported seats.
2. Fit outward tangent plane to spread samples. Project along normal. A low-order height fit can guide tilt and one smooth arc. Inspect largest residual and clear highest point. Conform backing within allowed curvature and tolerance.
3. Sample underside between vertices, at seams, edges and ends. Report worst gap and intrusion separately along seating direction. Test skin and hardware. Embed only in permitted compressible layers. Recheck after support edits and motion.

### Rigid and deforming parts

Use own pivot, bone parent or full weight on one deform bone without double transforms. Identify connected region before binding. Distance alone cannot identify touching layers.

~~~python
part["bind_rigid"](clasp, rig, "Latch")
stats = part["transfer_weights"](sleeve, donor_sleeve, rig, max_gap=gap_limit,
                                 influences=4, bones=allowed_deform_bones)
binding = review(sleeve)["deform_modifiers"]
~~~

Start with clean unparented target without modifiers or deform groups. Align donor cage and rig at rest. Isolate panel and allowed bones. Transfer interpolates nearest nondegenerate world triangle barycentrically, keeps strongest influences then normalizes. Set physical gap. Rig, axes, modifiers, constraints, masks, envelopes and actions stay separate. Data Transfer is a native alternative.

Verify rigid distances to attachment and several off-axis points through rest, extremes and intermediates. Use IK and stable pole for planted supports. Set stride timing by travel and contact. Retarget in bone-local rest frames. Check quaternion continuity.

## Blender Python helpers

Run in disposable background Blender from the skill directory. Replace names, units and paths. Review commands leave the blend untouched. Set view parameters directly. Avoid `RegionView3D.update()` in background Blender 5.2, where it can crash.

Mesh, edit, UV, rest and motion checks print a summary, examples and full JSON path. Use `--out fresh.json` to keep results, omit for temporary file or `--out -` to print. Inspect affected entries before deciding. Preview lists first output and count, `--verbose` every path.

For snippets set `skill_path` to this directory.

~~~python
import bpy, runpy
from pathlib import Path
from math import radians
def helper(name):
    return runpy.run_path(str(Path(skill_path) / "scripts" / (name + ".py")))
~~~

### Script index

- [Character bases](scripts/baselines.py) · [Sheet check](scripts/sheet_check.py) · [Registration](scripts/reference_stage.py) · [Hull](scripts/turntable_hull.py)
- [Geometry](scripts/geometry.py) · [Trim](scripts/surface_trim.py) · [Locks](scripts/hair.py) · [Parts](scripts/part_tools.py)
- [Face](scripts/face_shader.py) · [Eyes](scripts/eye_shader.py) · [Hair shader](scripts/hair_shader.py) · [UVs and baking](scripts/surface_tools.py)
- [Mesh](scripts/mesh_review.py) · [Edits](scripts/edit_checks.py) · [Atlas](scripts/uv_audit.py) · [Rest](scripts/rest_review.py) · [Motion](scripts/inspect_motion.py)
- [Preview](scripts/preview_studio.py) · [Light sweep](scripts/light_sweep.py) · [Curvature](scripts/curvature.py) · [Inspector](scripts/inspect_surface.py)

### Build a small editable part

Pass collection, parent-local BU, optional material and smoothing angle in radians. Origin in the same space preserves placement.

```python
make = helper("geometry")
parts = bpy.context.scene.collection
rim = make["revolve"](parts, "Rim",
    [(0.08, -0.01), (0.10, -0.01), (0.10, 0.01), (0.08, 0.01)],
    segments=48, loop=True, smooth=radians(35))
make["bevel"](rim, 0.001, segments=2)
path = [(0, 0, 0), (0.04, 0, 0.03), (0.08, 0.01, 0.04)]
strand = make["sweep"](parts, "Taper", path, [0.006, 0.004, 0.0],
                       segments=10, smooth=radians(60))
```

- `surface(collection, name, vertices, faces, ...)` recalculates normals unless `orient=False` for authored winding. Verify outside before thickness.
- `loft(collection, name, rings, ...)` bridges matched winding and seam indices. One-point end makes pole. Use planar n-gon ends, `caps=False` for open or `loop=True` to close without repeating first.
- `revolve` takes radius and axial distance with optional center and axis. `sweep` transports rings with minimal rotation on sampled open path and one or many radii. Split reversals, sample bends and check inner radius for folds.
- `bevel` limits by angle with optional weighted normals. Overlap clamp can collapse narrow chamfers. Check evaluated width against short edges and revise source profile or radius.

### Inspect the rest skeleton

```sh
blender -b --disable-autoexec model.blend --python-exit-code 1 -P scripts/rest_review.py -- --armature Rig --chain upper_arm.L forearm.L hand.L --out rest.json
```

Specify armature if several. Give `--chain` ordered bones through end. Compare rest and posed joints at saved frame in armature space. Check gaps, parentage, digit branches and head-chain bend (straight zero). Twist bones or controls may explain gaps.

Read `mesh_bindings`, `rigid_parents` and `assigned_vertices`. Counts cover positive source groups on deform bones with Armature modifier in active layer. Check masks, envelopes, generated geometry, constraints and indirect controls separately.

### See the topology that exists

[Mesh review](#mesh-review) reports vertex/edge/face `counts`, `triangular_faces`, `quads`, `ngons` and triangulated equivalent `triangles`. Wire shaders invent diagonals on quads. For static overlay use matte mesh, orthographic camera, auto sensor fit and square pixels.

`wire = helper("mesh_review")["camera_edges"](parts, scene, pixels=.55)` draws actual edges of mesh objects in `parts` with radius in pixels. For cage disable render modifiers on a copy. For evaluation retain modifiers, match viewport and render settings, update view layer and pass `deps=bpy.context.evaluated_depsgraph_get()`. Rebuild the static curve for each pose and framing. Isolate dense regions. Wire shaders suffice for triangulated imports.

### Interpret binding weights

Read each vertex-group Armature modifier in `deform_modifiers`. CLI uses viewport visibility. Render graph uses render visibility. Disabled, missing rig or unresolved cage mask gives `skipped`. Use `deform_groups` for one resolved active binding only.

`weights.cage` counts source vertices. `tested` covers positive mask after inversion, without scaling weights by coverage. `unweighted` sums ≤0.000001. `sum_outside_001` differs from one by >0.001 including unweighted. Check intended rigid areas and pose before editing. Never sum across rigs.

### Check a moving assembly

```sh
blender -b --disable-autoexec study.blend --python-exit-code 1 -P scripts/inspect_motion.py -- --collection "Asset" --camera "Orbit" --pair "Moving" "Fixed" --track "Pivot" --range 1 96 4 --out motion.json
```

- Optional camera and pair. Separate contacts using disjoint asset subsets. Choose `--frames 1 24 48` or inclusive `--range START END STEP`. Repeat `--track` for world matrices. Bounds can miss rotation. Track evaluated points for deformation.
- Default uses evaluated world vertices on active-layer meshes, even hidden. Camera margins are image fractions. Negative means crop, missing may mean points behind camera. Check depth clipping and aspect. Frame and subframe restore.
- No instance expansion, particles, curves, render-only effects, occlusion, reflections or motion blur. Pair overlap tests triangle surfaces after bounding boxes. Check containment, coplanarity, narrow gaps and between-sample events separately.

~~~sh
blender -b --disable-autoexec study.blend --python-exit-code 1 -P scripts/inspect_motion.py -- --collection Asset --pair Hand Strand --region-a "Index pad" --range 98 110 0.5 --nearest --out reach.json
~~~

Both schedules accept fractions. Motion and curvature reports pair requested `frame` with `evaluated_frame` when rounded. Verify rig and cache interpolation. Refine near contact and reversal. `--region-a` and `--region-b` limit both tests to triangles with all three stage weights ≥.5. Check coverage per mesh and retest edges unrestricted.

Read `intersections` and `contact_examples` first. `--nearest` samples vertices against opposite triangles both ways. Inspect world BU witnesses in section and adjacent times. The smaller distance is an **upper bound** at that instant. Edges may pass closer. Repeat with `--cage` for raw control meshes without key or modifier deformation. Keep stage-specific triangle and polygon IDs. `geometry(objects, deps, triangles=True)` yields name, world vertices and native loop triangles. Pass `None` for cage.

### Render matched views and poses

For organic approval, use exposed support. Omit `curvature` for rigid work.

~~~sh
blender -b --factory-startup --disable-autoexec study.blend --python-exit-code 1 -P scripts/preview_studio.py -- --collection "Asset" --angles 0 45 90 180 --elevation 0 --modes shaded clay cage wire curvature --out review-01
~~~

Azimuth runs around Z from −Y toward +X in degrees. Negative elevation looks up without floor. CLI fits all angles and poses to shaded bounds. **Reuse `--match review-01/framing.json`** for wide center, scale, floor, angles, elevation and resolution. Engine, lights, key angle and view transform carry over unless overridden. Specify poses, detail, modes, samples and curvature limit separately. Python uses `save_framing=path` then `match=path`. For clipping refit both to larger bounds. Without JSON rerun baseline or reuse saved cameras.

- **Passes.** Default `shaded` starts at `preview.png` except numbered ranges. `clay` strips custom normals. `wire` adds evaluated edges. `cage` retains pose and recognized point deformations including UV-bound trim on evaluated panels. It skips Mirror, Bevel, Subdivision and unrecognized Geometry Nodes. Verify generated parts against source. Include `curvature` for [organic approval](#curvature-heat-maps).
- **Scope.** Select visible meshes without construction objects. Bounds may miss instances, displacement, visibility, transparency or render-only effects. Clay and derivatives omit flipped Solidify ink with separate backface-culled material. `--clay-hide "Outline"` drops faces by material. Check missing thickness.
- **Engine.** Connected Shader to RGB on assigned faces in any sampled pose, even inside groups, selects EEVEE, Standard and white sun. Otherwise Cycles, AgX and three area lights. Override via `--engine eevee` or `cycles`, `--lights key` or `studio`, `--view-transform Standard`.
- **Sun.** Change azimuth `--key-angle -35` or height `--key-elevation 37` (−90° to 90°, negative omits floor). Either selects the key. With `--match` the other axis and camera stay fixed. Try quick shaded tests first. Confirm weak transitions with the saved lamps and ink.
- **Scene.** `--lights scene --view-transform scene` retains lamps, world and colors without floor. Camera changes and compositing turns off. Use original for finals. `--resolution` sets square width, `--samples` render samples.

To [sweep an existing light](scripts/light_sweep.py) at the saved camera and pose, use its object name. For local lights add `--pivot X Y Z` in world BU. A Sun rotates in place.

~~~sh
blender -b --disable-autoexec study.blend --python-exit-code 1 -P scripts/light_sweep.py -- --light "Soft key" --frame 2 --quick --out scout
~~~

Toggle the saved light in `scout/sheet.html`. Confirm weak angles and neighbors in a fresh folder. Replace `--quick` with e.g. `--direction 0 61 --direction 0 68 --direction 110 30` (world azimuth, elevation) to restore resolution, samples and Freestyle.

~~~sh
blender -b --factory-startup --disable-autoexec study.blend --python-exit-code 1 -P scripts/preview_studio.py -- --collection "Asset" --range 10 12 0.5 --angles 0 35 --elevation 0 --detail "ReviewFace" --detail-width 1.6 --out review-motion
~~~

Use saved time, `--frames 104 104.5 105` or inclusive range (default step 1). Compare one angle at a time. Detail follows evaluated origin at fixed BU width. Track head-bone Empty for portrait, or fix `--detail-point X Y Z`. Fractional, range, detail and diagnostic previews disable motion blur.

`--uv-check "Sleeve" --uv-map "Cloth" --uv-tiles 16` pairs raw `-uv.png` at both scales. Defaults to render UVs and 16 squares per unit. Resolve several across [bend](#check-textures-through-a-bend). Judge transforms, transparency and displacement in material view.

#### Render curvature heat maps

Use exposed support. Adjust focus and width for scale. Example jaw on a 1.6 BU figure. Add `shaded cage wire` when due.

~~~sh
blender -b --factory-startup --disable-autoexec study.blend --python-exit-code 1 -P scripts/preview_studio.py -- --collection "Body" --modes clay curvature --curvature-limit 80 --angles 0 35 90 -45 --elevation -18 --detail-point 0 -0.04 1.45 --detail-width 0.25 --out jaw-review
~~~

- `-curvature-max.png` and `-curvature-min.png` show larger and smaller signed principal bends. With outward normals red convex, ivory zero, blue concave. Saddles may show opposite signs. Gray masks unreliable faces.
- `-curvature-fit.png` shows unexplained normal change from dark zero to gold error limit. Magenta means missing support including boundaries, marked seams and sharp splits. [Inspect all three with clay](#curvature-heat-maps).
- `preview-curvature.json` records palette, limits, reliability, masks, percentiles and clipping per object and time. Maps use unlit Standard sRGB. Fix symmetric limit, default 80/BU. Choose `1 / radius` of tightest bend to resolve (80 for .0125 BU).

For difficult surfaces add only the diagnostic needed.

- `--variation-limit 6400` adds peak neighboring change of either signed bend per edge length in BU⁻², navy to gold, gray unknown. Match ranges and sampling. Short edges and noisy fits can amplify variation. Rank suspects, never impose a universal cutoff.
- `--compare-seams` pairs the default with a pass ignoring only marked UV seams on smooth welded surfaces. Check gained **and lost** estimates, disagreements and real cuts. Keep the default.
- `--modes clay curvature stripes` adds reflection stripes. Vary `--stripe-phase` in degrees at fixed framing, or sweep interactively.

Pass disposable evaluated world-space mesh with consistent winding to `from_mesh(mesh)`. Read `k_max`, `k_min`, `error` and `reliable` together. Optional `with_variation=True` adds variation. Fit uses up to two edge rings, flagging sparse or directional support and high residuals. Confidence cannot establish likeness.

### Check the helpers after a Blender change

Run each linked script in place of `check_review.py`. Judge artwork separately.

~~~sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/check_review.py
~~~

- [Bases](scripts/check_baselines.py) · Standalone copies, studio scenes, controls, catalog, independent appends, thumb sections and fine hair.
- [Review](scripts/check_review.py) · Keyed snapshots, edit response, quad turns, contacts, atlas masks, inspector and examples.
- [General](scripts/check_helpers.py) · Mesh, weights, motion, projection, camera, edges, shader selection and cleanup.
- [Parts](scripts/check_parts.py) · Registration, repair, binding, hulls, UVs, occlusion, material restoration and bakes.
- [Curvature](scripts/check_curvature.py) and [hair](scripts/check_hair.py) · Signed bends, confidence, animated maps, lock fitting, sections, tangents and live lighting. Regular Python with NumPy runs only analytic and fitting cases.
- [Details](scripts/check_details.py) · Trim, compression, posed cages, outlines, subframes, framing and live eyes.
- [Lighting](scripts/check_lighting.py) · Face shading, posed head, fixed-camera sweeps and scene restoration.

**End of Blender modeling guide / 1af48cf0db0c9a8f**
