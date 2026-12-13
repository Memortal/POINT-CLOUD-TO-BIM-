# Apartment C • Reconstruction lab

Start at the [viewer](https://memortal.github.io/POINT-CLOUD-TO-BIM-/). The [previous topology experiment](../legacy.html), [other scans](../apartment.html), [dome](../dome.html), source files and [attribution](../real/README.md) remain available. Input is seven mesh-sampled HoloLens 2 XYZ captures, already levelled and co-registered. The point cloud has been downsampled upstream. Reconstruction does not open the reference IFC.

## Interview walkthrough

1. Select Captured points, Plan and Vertical normals. Compare the density layer to the thin upright returns. Switch back to Raw XYZ.
2. Advance through Boundary and Spatial partition. Inspect the kitchen recess and select the corridor. Switch to Unlabeled cloud to see the extra corridor zone. Both partitions pass the area audit.
3. Switch back to Capture seeds and enable Reference. The magenta lines are projected IFC profiles placed at their extracted elevations. Isolate IFC to inspect the reference alone. One camera controls all layers.
4. Choose Walls and Deviation. Red indicates median residual to the nearest modeled face of at least 60 mm. Gray has no returns. Support colors change at 85%. Select a wall for the measured peaks or assumed width.
5. Review the orange opening hypotheses and their hosts, then residual components. No orange hypothesis is in the baseline IFC. Show the actual [metrics](report.json) and explain the false positives.
6. For live editing run the local service. Select a wall to move its complete coordinate line or change thickness. Merge adjacent room IDs, split a room at X or review a hypothesis. Edits queue until Recompute. Export the updated graph or save a replay file. Keep mode fixed during a review.

## Reproduce on Python 3.12

From the lab directory in a virtual environment run

```
python -m pip install -r requirements.txt
python build.py
python diagnostics.py
python export_ifc.py
python export_ifc.py model-auto.json
python compare.py
python test_lab.py
python check_exports.py
python serve.py
```

Open http://127.0.0.1:8000/ for editing. The service caches preprocessing and rebuilds downstream geometry. Use python build.py --review review.json --out revised then python export_ifc.py revised.json (revised-auto.json for unlabeled). Reviews use geometric anchors and IDs. Topology changes can invalidate earlier decisions. Review them again before authoring. A protected lock system is not implemented. Original downloads stay on the baseline. Run python smoke.py with Playwright and a Playwright Chromium installation for browser checks.

For a new levelled cloud run python build.py survey.laz --scale 1 --out survey. Single files use automatic mode. Multiple files assume one seed per capture unless --auto. Units are metres after scaling. XYZ and PTS are whitespace separated. PLY, LAS/LAZ and E57 have readers but only repository XYZ is benchmarked. The other readers pass coordinate round trips on the first 15,789-point capture. Crop large data before loading. The browser dashboard is configured for Apartment C. Never overwrite its files with a custom run.

## Revit 2027

The [external command](revit/Command.cs) requires Windows, Revit 2027 and the .NET 10 SDK. Close Revit, run revit/install.ps1 in PowerShell and keep the build directory. In a new blank architectural project with single-layer basic wall and floor types, choose Add-Ins → External Tools → MEMO, select model.json and inspect net room areas. Save As RVT after checking joins and room placement. Remove MemoScan.addin from the user add-ins folder to uninstall.

The command creates a level if needed, floor loops, wall types, native walls and rooms. Approved doors/windows require unique matching preloaded wall-hosted type names and dimensions. Columns and furniture require appropriate level-based symbols. Check actual dimensions, orientation and constraints. Unsupported approved categories abort the transaction. Grid generation requires aligned column evidence. No native services, ceilings, roof or separator authoring in this version. No Revit runtime or APS credentials were available here. Compilation and Revit execution remain unverified. For hosted automation a separate noninteractive [APS app bundle and activity](https://aps.autodesk.com/en/docs/design-automation/v3/developers_guide/revit/) must receive a template and graph, save an RVT and return it through an authenticated work item. No such endpoint is connected.

## Geometry and benchmark

The scan is rotated using the fourth circular moment of PCA normals. Adaptive voxel sampling follows a local neighbor rejection pass. The median floor and ceiling peaks set one height. The 100 mm projected density grid is closed over 400 mm and regularized by edge votes. This is an orthogonal approximation of the observed apartment, with no guarantee of the true exterior face. Large enclosed gaps are void candidates. Small holes can disappear. No arc fitting, arbitrary sloped surfaces, multilevel inference or out-of-core tiling yet.

Capture-seeded classification uses signed distance to per-capture occupancy. Blind classification uses eroded free space after detecting persistent vertical barriers. Overlay cells share the same coordinates. Polygons are unioned per connected zone, noded once, and checked for gap, overlap and exterior spill. Seven of 32 seeded walls have paired peak estimates. Remaining widths assume 120 or 200 mm. Boundary support samples at roughly 50 mm intervals test for nearby vertical returns within a 290 mm strip and 80 mm along the wall. This support is not survey accuracy. Net estimates subtract square-ended wall bands. IFC wall solids have flat ends and can overlap or leave corner gaps. IFC validation checks schema attributes and tessellation, not construction joins.

[Seeded](report.json) and [blind](report-auto.json) reports use independent IFC projection after reconstruction. Fit a rigid XY transform from reference space perimeters to modeled net perimeters using four yaw starts and capped nearest-neighbor loss. Fit and scoring share the same apartment, so these are in-sample registration results. Sample outer boundaries at 40 mm in both directions comparing the gross shell with the outer envelope of reference spaces plus walls. Match rooms at IoU ≥0.25, wall axes at Hausdorff distance ≤0.35 m and same-class openings within 0.5 m via one-to-one assignment. Window geometry comes from the linked opening void. Different wall splits depress match counts.

The seeded net union IoU is 92.39%. Mean absolute room area error is 0.515 m². The largest underestimate is the living room at 2.09 m². Boundary MAE is 66 mm and P95 is 157 mm. 18 of 29 reference walls match. Five of six doors and zero of five windows match. Seven candidates are false positives. The exploratory composite weights coverage 15%, outer IoU 35%, opening candidate F1 20%, combined room/wall/opening recall 25% and valid parent links 5%. Parent integrity is a narrow graph check. No measured object or structural accuracy is available.

Residual clustering uses a 115 mm connectivity radius, PCA axes, profile variation and endpoint proximity. Clusters can contain multiple objects. The vertical and elongated detections are hypotheses. There are no verified structural grids or service networks. [Industrial3D](https://pointcloudyc.github.io/industrial3d/dataset.html) is a follow-up dataset for MEP testing.
