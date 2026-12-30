"""Export SI oriented boxes and independently check tessellated bounds."""

import uuid, numpy as np
import ifcopenshell as ifc, ifcopenshell.api as api, ifcopenshell.geom, ifcopenshell.validate


def write(items, path):
    """Items use SI extents, unique ids and rigid world placement matrices.
    Supply hosts before through-cut openings. Cutters use the host input axes.
    Zero-height items represent measured surface patches.
    """
    if not items or len({r["id"] for r in items}) != len(items):
        raise ValueError("Expected a nonempty model with unique identifiers")
    f = ifc.file(schema="IFC4")

    def op(use, **kw):
        return api.run(use, f, **kw)

    def make(cls, name):
        el = op("root.create_entity", ifc_class=cls, name=name)
        el.GlobalId = ifc.guid.compress(
            uuid.uuid5(uuid.NAMESPACE_URL, cls + "/" + name).hex
        )
        return el

    project = make("IfcProject", "Measured survey | Partial reconstruction")
    op(
        "unit.assign_unit",
        units=[
            op("unit.add_si_unit", unit_type=u)
            for u in ("LENGTHUNIT", "AREAUNIT", "VOLUMEUNIT")
        ],
    )
    model = op("context.add_context", context_type="Model")
    body = op(
        "context.add_context",
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=model,
    )

    def child(parent, cls, name, z=0.0):
        el = make(cls, name)
        op("aggregate.assign_object", products=[el], relating_object=parent)
        mat = np.eye(4)
        mat[2, 3] = z
        op("geometry.edit_object_placement", product=el, matrix=mat)
        return el

    building = child(
        child(project, "IfcSite", "Survey site"), "IfcBuilding", "Survey building"
    )
    levels = {}
    objects = {}
    for r in items:
        name = r["level"]
        if name not in levels:
            levels[name] = child(building, "IfcBuildingStorey", name, r["floor"])
            levels[name].Elevation = float(r["floor"])
        el = make(r["ifc"], r["id"])
        objects[r["id"]] = el
        r["guid"] = el.GlobalId
        if r["ifc"] == "IfcSpace":
            op("aggregate.assign_object", products=[el], relating_object=levels[name])
        elif r["ifc"] == "IfcOpeningElement":
            op("feature.add_feature", feature=el, element=objects[r["host"]])
        else:
            op(
                "spatial.assign_container",
                products=[el],
                relating_structure=levels[name],
            )
        a, b, h = map(float, r["size"])
        if min(a, b) <= 0 or h < 0:
            raise ValueError("Invalid extents")
        placement = np.array(r["matrix"], float)
        if r["ifc"] in ("IfcWall", "IfcOpeningElement") and b > a:
            # Local X follows the long horizontal edge. Retain world corners.
            placement = placement @ np.array(
                [[0, -1, 0, a], [1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
            )
            a, b = b, a
        if h == 0:
            rep = op(
                "geometry.add_mesh_representation",
                context=body,
                vertices=[[(0.0, 0.0, 0.0), (a, 0.0, 0.0), (a, b, 0.0), (0.0, b, 0.0)]],
                faces=[[(0, 1, 2, 3)]],
            )
        elif r["ifc"] == "IfcSlab":
            rep = op(
                "geometry.add_slab_representation",
                context=body,
                depth=h,
                polyline=[(0.0, 0.0), (a, 0.0), (a, b), (0.0, b), (0.0, 0.0)],
            )
        else:
            rep = op(
                "geometry.add_wall_representation",
                context=body,
                length=a,
                thickness=b,
                height=h,
            )
        op("geometry.assign_representation", product=el, representation=rep)
        op("geometry.edit_object_placement", product=el, matrix=placement)
        p = op("pset.add_pset", product=el, name="ScanEvidence")
        op("pset.edit_pset", pset=p, properties=r["properties"])
    f.write(str(path))
    g = ifc.open(str(path))
    log = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(g, log)
    if log.statements:
        raise ValueError(str(log.statements[:2]))
    settings = ifcopenshell.geom.settings()
    settings.set(settings.USE_WORLD_COORDS, True)
    for r in items:
        el = g.by_guid(
            ifc.guid.compress(
                uuid.uuid5(uuid.NAMESPACE_URL, r["ifc"] + "/" + r["id"]).hex
            )
        )
        shape = ifcopenshell.geom.create_shape(settings, el)
        v = np.array(shape.geometry.verts).reshape(-1, 3)
        m = np.array(r["matrix"])
        local = (v - m[:3, 3]) @ m[:3, :3]
        np.testing.assert_allclose(local.min(0), 0, atol=1.0e-5)
        np.testing.assert_allclose(local.max(0), r["size"], atol=1.0e-5)
        if r["ifc"] == "IfcWall":
            import ifcopenshell.util.shape as us

            volume = us.get_volume(shape.geometry)
            along = int(r["size"][1] > r["size"][0])
            expect = np.prod(r["size"]) - sum(
                o["size"][along] * o["size"][2] * r["size"][1 - along]
                for o in items
                if o.get("host") == r["id"]
            )
            np.testing.assert_allclose(volume, expect, atol=0.0001)
    return {
        "schema": g.schema,
        "schema_findings": len(log.statements),
        "entities_reopened": len(items),
        "verified_host_cuts": len(g.by_type("IfcRelVoidsElement")),
    }
