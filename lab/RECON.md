# MEMO RECON — research build 01

## Open the evidence workstation
Serve the repository from its root with `python -m http.server 8000` and open
http://localhost:8000/recon.html. The existing index remains unchanged. On a
Pages deployment the same relative URL works. The workstation displays the
actual stored Apartment C graph and survey points, not an invented scan.
Baseline reference metrics are shown only for baseline graphs.

## Reconstruct and optimize
From lab, in the existing Python environment:
```sh
python -m unittest -v test_recon
python recon.py --iterations 3 --out recon-result
python export_ifc.py recon-result.json
```
Load recon-result.json and recon-result-report.json in the workstation.
For your own already registered metric survey:
```sh
python recon.py /path/to/survey.xyz --out survey-recon
```
The geometry engine does not read the reference IFC. Existing comparison tools
remain separate; adapt their registration to a held-out building before making
external accuracy claims. Report/graph pairs must come from the same run.
The custom graph upload does not yet display its raw cloud.

## What this increment implements
- Existing automatic spatial partition and wall/opening hypotheses.
- Candidate shared coordinate corrections from paired wall face evidence.
- Fixed scan sample, finite face residual and model-to-scan proximity objective.
- Reject invalid partitions, changing room count and excessive gross area drift.
- Candidate decision trace, topology and host audit, horizontal mode candidates.
- Exploratory circle and sphere least-squares fits with alternate point validation.
- Four-view evidence workstation, graph inspector and graph download.
- Regression tests and CI configuration for an actual Apartment C optimization.

## Release gates
This is single-level orthogonal authoring, not a general multistory or heritage
reconstructor. Face samples ignore occlusion, visibility and opening voids.
The score is in-sample because candidate generation uses the entire capture.
Primitive fits are diagnostic and must not be authored as confirmed domes or
columns. Automatic opening improvements, floor-to-floor segmentation, stair
inference, verified structural grids, regional primitive fitting, actual RVT
generation, Revit drawings and held-out benchmarks remain release gates.
Existing Revit command needs an installed runtime and verified families.
No credentials or cloud RVT service are configured.

## Next measurable experiments
1. Blind corridor merge/split search with independent room reference scoring.
2. Opening visibility model and precision/recall on multiple real buildings.
3. Multi-level segmentation and vertical topology; stair/column/grid constraints.
4. Segment curved surfaces before competing plane/cylinder/sphere fits.
5. Author native elements using Revit runtime; compare resulting native
   schedules, counts, room enclosure and hosted opening geometry.
6. Hold out buildings; publish per-category precision, recall, geometry error,
   time and operator interventions, with no claim until independently measured.

## Build 02
```sh
python recon_v2.py --iterations 2 --topology-iterations 2 --out recon-v2
python export_ifc.py recon-v2.json
```
Load the graph then its matching report. SHA-256 identifies the report's exact graph bytes. Optional CI benchmark JSON displays the before/after metrics using a frozen baseline registration. The original viewer now links to RECON Lab. Room merge candidates are evaluated using shared-wall occupancy and geometric loss, with a gross area guard; they remain inferred. Opening diagnostics are not confirmed voids or approved native families. The current workflow validates against Apartment C only. No direct RVT, multilevel or curved element export is implemented by this increment.

## Undet project import
Open undet.html and select an extracted Index/Grid.pts (24-byte records) or GridSkelet.coordpts (12-byte packed little-endian XYZ). Browser preview/export runs locally. The full Grid.pts in the tested Office building archive contained 12,248,488 records; the skeleton contained 7,978,272. Both had identical bounding extents and finite coordinates. This is an experimentally inferred layout, not a vendor format specification. Unknown attribute fields are ignored. The source archive is not published.

From lab, after installing requirements:
```sh
python -m unittest -v test_undet
python undet.py "/path/Office building.7z" --out office.xyz --limit 500000
# Crop a single storey before reconstruction; choose actual bounds in source units.
python undet.py "/path/Index/Grid.pts" --crop xmin ymin zmin xmax ymax zmax --out storey.xyz
python recon_v2.py storey.xyz --out office-storey
```
Replace crop placeholders with measured numbers. Direct archive read in ingest also works for the supported layout, with a 500,000-point cap. The py7zr archive route is not verified against this archive in CI; local extraction was verified with libarchive. Full-building multi-level authoring, scanner poses, intensity, panoramas and proprietary non-coordinate formats remain unsupported. Confirm source units; use --scale when necessary.

## Full-resolution scan viewer and conversion
The updated undet.html draws all coordinate records in a single GPU buffer (12 bytes per point; 12,248,488 records require about 147 MB for position data alone). Orbit, zoom, orthographic plan/elevation and XYZ clipping do not decimate the source. Hardware acceleration and sufficient GPU memory are required.

To enable the conversion button, use a local checkout. From lab:
```sh
python -m pip install -r requirements.txt
python serve.py
```
Open http://127.0.0.1:8000/undet.html, load Grid.pts, enter explicit crop bounds in metres for one storey, and choose Reconstruct. The loopback endpoint crops the source before sampling, runs the existing optimizer and topology checks, validates IFC geometry, and returns model.ifc, model.json and report.json. Open IFC in Revit or use the existing Revit 2027 native authoring add-in with model.json (see lab/README.md). This is not direct RVT generation. The office exterior capture does not establish concealed interior walls or room layout; do not treat inferred reconstruction as survey truth. Full-building multi-level conversion remains unimplemented. The public static site is viewer-only. The new endpoint and GPU viewer still require end-to-end testing.
