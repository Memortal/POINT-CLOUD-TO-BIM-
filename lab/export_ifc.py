"""IFC4 in local metres. Only approved openings are cut."""
import ifcopenshell as ifc
import ifcopenshell.geom as geom
import ifcopenshell.validate as validate
import json,uuid,sys
import shapely as s
from pathlib import Path

def export(model,path):
    f=ifc.file(schema='IFC4')
    nodes=model['nodes']
    def group(kind):return [v for v in nodes if v['category']==kind]
    def point(p):return f.createIfcCartesianPoint(tuple(map(float,p)))
    def axis(z):return f.createIfcAxis2Placement3D(point([0,0,z]))
    def root(kind,key,**attrs):
        gid=ifc.guid.compress(uuid.uuid5(uuid.NAMESPACE_URL,'memo/scan/'+path.stem+'/'+key).hex)
        return f.create_entity('Ifc'+kind,GlobalId=gid,Name=key,**attrs)
    unit=f.createIfcSIUnit(None,'LENGTHUNIT',None,'METRE')
    context=f.createIfcGeometricRepresentationContext(None,'Model',3,1e-6,axis(0))
    project=root('Project','MEMO',UnitsInContext=f.createIfcUnitAssignment([unit]),RepresentationContexts=[context])
    def place():return f.createIfcLocalPlacement(None,axis(0))
    storey=project
    level=group('Level')[0]
    z,h=level['elevation'],level['height']
    for kind in ['Site','Building','BuildingStorey']:
        obj=root(kind,kind,ObjectPlacement=place(),CompositionType='ELEMENT')
        root('RelAggregates','contains '+kind,RelatingObject=storey,RelatedObjects=[obj])
        storey=obj
    storey.Elevation=z
    def solid(poly,bottom,height):
        def curve(r):return f.createIfcPolyline([point(p) for p in r.coords])
        outer=curve(poly.exterior)
        profile=(f.createIfcArbitraryProfileDefWithVoids('AREA',None,outer,[curve(r) for r in poly.interiors])
                 if poly.interiors else f.createIfcArbitraryClosedProfileDef('AREA',None,outer))
        return f.createIfcExtrudedAreaSolid(profile,axis(bottom),f.createIfcDirection((0.,0.,1.)),float(height))
    def body(kind,key,solids):
        rep=f.createIfcShapeRepresentation(context,'Body','SweptSolid',solids)
        return root(kind,key,ObjectPlacement=place(),Representation=f.createIfcProductDefinitionShape(None,None,[rep]))
    objects=[body('Slab','F1',[solid(s.Polygon(r[0],r[1:]),z-.2,.2) for r in group('Boundary')[0]['loops']])]
    objects[0].PredefinedType='FLOOR'
    bands=[]
    hosts={}
    for w in group('Wall'):
        line=s.LineString([w['start'],w['end']])
        bands.append(line.buffer(w['thickness']/2,cap_style='square'))
        obj=body('Wall',w['id'],[solid(line.buffer(w['thickness']/2,cap_style='flat'),z,h)])
        obj.Description=w['method']
        hosts[w['id']]=(obj,line,w['thickness'])
        objects.append(obj)
    for v in group('Door')+group('Window'):
        if v['status']!='approved':continue
        host,line,width=hosts[v['host']]
        edge=s.LineString([line.interpolate(v['offset']+sign*v['width']/2) for sign in (-1,1)])
        def part(t,key,d):
            return body(t,key,[solid(edge.buffer(d,cap_style='flat'),z+v['sill'],v['head']-v['sill'])])
        key=v['id']
        opening=part('OpeningElement','Cut '+key,width)
        filling=part(v['category'],key,.025)
        filling.OverallWidth=v['width']
        filling.OverallHeight=v['head']-v['sill']
        root('RelVoidsElement','void '+key,RelatingBuildingElement=host,RelatedOpeningElement=opening)
        root('RelFillsElement','fill '+key,RelatingOpeningElement=opening,RelatedBuildingElement=filling)
        objects.append(filling)
    rooms=[]
    for r in group('Room'):
        poly=s.Polygon(r['loops'][0],r['loops'][1:]).difference(s.union_all(bands))
        room=body('Space',r['id'],[solid(a,z,h) for a in s.get_parts(poly)])
        room.LongName=r['name']
        rooms.append(room)
    root('RelAggregates','spaces',RelatingObject=storey,RelatedObjects=rooms)
    root('RelContainedInSpatialStructure','products',RelatingStructure=storey,RelatedElements=objects)
    f.write(str(path))
    return check(path)

def check(path):
    file=ifc.open(str(path))
    log=validate.json_logger()
    validate.validate(file,log)
    assert not log.statements,log.statements[:2]
    products=[o for o in file.by_type('IfcProduct') if o.Representation]
    for o in products:
        shape=geom.create_shape(geom.settings(),o)
        assert len(shape.geometry.faces)>0,o
    return len(products)

if __name__=='__main__':
    p=Path(sys.argv[1] if len(sys.argv)>1 else 'model.json')
    print(export(json.loads(p.read_text()),p.with_suffix('.ifc')),'geometries checked')
