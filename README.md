# Apartment C reconstruction

[Current viewer](https://memortal.github.io/POINT-CLOUD-TO-BIM-/) · [Setup, Revit, methods and benchmark](lab/README.md) · [IFC4](lab/model.ifc) · [Accuracy](lab/report.json)

The notes below describe the original experiments.

# MEMO Scan → BIM Lab

Static browser research prototype. Site: https://memortal.github.io/POINT-CLOUD-TO-BIM-/ (requires Pages enabled). Locally clone and run python -m http.server 8000, then visit http://localhost:8000.

Ten synthetic orthogonal architectural benchmarks with noisy sampled surfaces, outliers and dropout. Each examples/NN folder includes scan.xyz (metres), separate reference.json, reconstructed.json, score.json, reconstructed.ifc and native_revit.py. Reconstruction sees only the raw points. Reference enters scoring only. Catalog results were computed before committing.

Upload XYZ/PTS/ASCII PLY; choose units before upload. Reference schema: {"units":"m","elements":[{"id":"W1","type":"Wall","min":[0,0,0],"max":[0.2,5,3]}]}. Reference must already be aligned. Same-class one-to-one greedy IoU matching at >= 0.25. Score = 100*(0.6*F1+0.4*mean matched IoU).

## Export
IFC4 files use classified IfcWall, IfcSlab, IfcCovering and swept solids. Open via Revit File > Open > IFC. They are not native RVT files and were not opened in Revit here.
Native generation: new architectural Revit project > Manage > Dynamo > Python Script (PythonNet3). Paste native_revit.py, run once, inspect OUT.created and OUT.errors, save as RVT. Requires basic wall, floor and ceiling compound types. Native Revit API script not executed in this environment.

## Limitations
Aligned single-storey orthogonal walls with both faces, rectangular slabs and ceiling, assumed slab thickness. Disconnected walls may merge. No openings, MEP, machine learning, scan registration, E57/RCS/RCP or direct RVT writing. Real scans not processed. Reference resources: https://zenodo.org/records/7948116 and https://www.integrated-projects.com/samples.

## Regression tests
node test.js verifies ten scan-only reconstructions, scores, and deterministic exports. It does not validate the IFC schema or Revit behavior.


## Real capture library
See [attribution and importer](real/README.md). Imported room captures are separate from synthetic benchmarks, and have no score until the reference is registered.
