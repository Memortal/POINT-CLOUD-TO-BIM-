function ifc(model,name="MEMO reconstruction"){let lines=[],n=0,g=0;const add=s=>{lines.push("#"+(++n)+"="+s+";");return "#"+n},gid=()=>"'"+(++g).toString(36).padStart(22,"0")+"'",str=s=>"'"+String(s).replace(/[^ -~]/g,"?").replace(/'/g,"''")+"'",num=x=>Number(x).toFixed(6),pt=(...a)=>add("IFCCARTESIANPOINT(("+a.map(num).join(",")+"))"),ax=(x=0,y=0,z=0)=>add("IFCAXIS2PLACEMENT3D("+pt(x,y,z)+",$,$)"),place=(parent,x=0,y=0,z=0)=>add("IFCLOCALPLACEMENT("+parent+","+ax(x,y,z)+")");let origin=ax(),ctx=add("IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,0.00001,"+origin+",$)"),unit=add("IFCSIUNIT(*,.LENGTHUNIT.,$,.METRE.)"),area=add("IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.)"),volume=add("IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.)"),units=add("IFCUNITASSIGNMENT(("+[unit,area,volume].join(",")+"))"),project=add("IFCPROJECT("+gid()+",$,"+str(name)+",$,$,$,$,("+ctx+"),"+units+")"),sp=place("$"),site=add("IFCSITE("+gid()+",$,'Site',$,$,"+sp+",$,$,.ELEMENT.,$,$,$,$,$)"),bp=place(sp),b=add("IFCBUILDING("+gid()+",$,'Building',$,$,"+bp+",$,$,.ELEMENT.,$,$,$)"),lp=place(bp),level=add("IFCBUILDINGSTOREY("+gid()+",$,'Level 1',$,$,"+lp+",$,$,.ELEMENT.,0.)");for(let [a,z] of [[project,site],[site,b],[b,level]])add("IFCRELAGGREGATES("+gid()+",$,$,$,"+a+",("+z+"))");let dir=add("IFCDIRECTION((0.,0.,1.))"),products=[];for(let e of model.elements){let d=e.max.map((v,i)=>v-e.min[i]);if(d.some(x=>!(x>0)))continue;let xy=add("IFCAXIS2PLACEMENT2D("+pt(0,0)+",$)"),profile=add("IFCRECTANGLEPROFILEDEF(.AREA.,$,"+xy+","+num(d[0])+","+num(d[1])+")"),solid=add("IFCEXTRUDEDAREASOLID("+profile+","+origin+","+dir+","+num(d[2])+")"),shape=add("IFCSHAPEREPRESENTATION("+ctx+",'Body','SweptSolid',("+solid+"))"),rep=add("IFCPRODUCTDEFINITIONSHAPE($,$,("+shape+"))"),p=place(lp,(e.min[0]+e.max[0])/2,(e.min[1]+e.max[1])/2,e.min[2]),cls={Wall:["IFCWALL",".STANDARD."],Floor:["IFCSLAB",".FLOOR."],Ceiling:["IFCCOVERING",".CEILING."]}[e.type];if(!cls)continue;products.push(add(cls[0]+"("+gid()+",$,"+str(e.id)+",$,$,"+p+","+rep+","+str(e.id)+","+cls[1]+")"))}if(products.length)add("IFCRELCONTAINEDINSPATIALSTRUCTURE("+gid()+",$,$,$,("+products.join(",")+"),"+level+")");return "ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('ViewDefinition [DesignTransferView]'),'2;1');\nFILE_NAME("+str(name+".ifc")+",'2026-12-12T00:00:00',('MEMO Studio'),('MEMO Studio'),'MEMO Scan to BIM','MEMO','');\nFILE_SCHEMA(('IFC4'));\nENDSEC;\nDATA;\n"+lines.join("\n")+"\nENDSEC;\nEND-ISO-10303-21;\n"}
function revit(model){return `# MEMO native Revit generator. Dynamo Python 3 / PythonNet3.
# Run ONCE in an empty architectural project. Save the project as RVT afterward.
import clr, json
clr.AddReference("RevitAPI")
clr.AddReference("RevitServices")
from Autodesk.Revit.DB import *
from RevitServices.Persistence import DocumentManager
from RevitServices.Transactions import TransactionManager
from System.Collections.Generic import List
doc=DocumentManager.Instance.CurrentDBDocument
data=json.loads(${JSON.stringify(JSON.stringify(model))})
ft=lambda x: float(x)/0.3048
def xyz(x,y,z=0): return XYZ(ft(x),ft(y),ft(z))
def collect(cls): return list(FilteredElementCollector(doc).OfClass(cls).WhereElementIsElementType().ToElements())
def typename(t): return t.get_Parameter(BuiltInParameter.SYMBOL_NAME_PARAM).AsString()
def sized_type(types,base,thickness,prefix):
    name=prefix+" "+str(int(round(thickness*1000)))+"mm"
    for t in types:
        if typename(t)==name: return t
    t=base.Duplicate(name)
    cs=t.GetCompoundStructure()
    if cs is None: raise Exception("Type has no compound structure")
    layers=cs.GetLayers()
    if len(layers)==0: raise Exception("No layers")
    index=max(range(len(layers)),key=lambda i: layers[i].Width)
    target=ft(thickness)-(cs.GetWidth()-layers[index].Width)
    if target<=0: raise Exception("Choose a thinner base family type")
    cs.SetLayerWidth(index,target)
    t.SetCompoundStructure(cs)
    types.append(t)
    return t
def loop(a,b):
    v=[xyz(a[0],a[1]),xyz(b[0],a[1]),xyz(b[0],b[1]),xyz(a[0],b[1])]
    c=CurveLoop()
    for i in range(4): c.Append(Line.CreateBound(v[i],v[(i+1)%4]))
    l=List[CurveLoop]();l.Add(c);return l
walls=[t for t in collect(WallType) if t.Kind==WallKind.Basic]
floors=collect(FloorType)
ceilings=collect(CeilingType)
def simple(ts):
    return sorted([t for t in ts if t.GetCompoundStructure() is not None],key=lambda t: t.GetCompoundStructure().GetWidth())[0]
levels=list(FilteredElementCollector(doc).OfClass(Level).ToElements())
errors=[];made=[]
TransactionManager.Instance.EnsureInTransaction(doc)
try:
    z=min([e["max"][2] for e in data["elements"] if e["type"]=="Floor"] or [0])
    level=next((l for l in levels if abs(l.Elevation-ft(z))<0.01),None)
    if level is None: level=Level.Create(doc,ft(z));level.Name="MEMO Scan Level"
    for e in data["elements"]:
        sub=SubTransaction(doc);sub.Start()
        try:
            a,b=e["min"],e["max"];d=[b[i]-a[i] for i in range(3)]
            if e["type"]=="Wall":
                t=sized_type(walls,simple(walls),min(d[:2]),"MEMO Wall")
                if d[0]<d[1]: x=(a[0]+b[0])/2;p=xyz(x,a[1],z);q=xyz(x,b[1],z)
                else: y=(a[1]+b[1])/2;p=xyz(a[0],y,z);q=xyz(b[0],y,z)
                obj=Wall.Create(doc,Line.CreateBound(p,q),t.Id,level.Id,ft(d[2]),ft(a[2]-z),False,False)
                WallUtils.DisallowWallJoinAtEnd(obj,0);WallUtils.DisallowWallJoinAtEnd(obj,1)
            elif e["type"]=="Floor":
                t=sized_type(floors,simple(floors),d[2],"MEMO Floor")
                obj=Floor.Create(doc,loop(a,b),t.Id,level.Id)
                obj.get_Parameter(BuiltInParameter.FLOOR_HEIGHTABOVELEVEL_PARAM).Set(ft(b[2]-z))
            elif e["type"]=="Ceiling":
                t=sized_type(ceilings,simple(ceilings),d[2],"MEMO Ceiling")
                obj=Ceiling.Create(doc,loop(a,b),t.Id,level.Id)
                obj.get_Parameter(BuiltInParameter.CEILING_HEIGHTABOVELEVEL_PARAM).Set(ft(a[2]-z))
            else: raise Exception("Unsupported type")
            sub.Commit();made.append(e["id"])
        except Exception as ex:
            sub.RollBack();errors.append(e["id"]+": "+str(ex))
finally:
    TransactionManager.Instance.TransactionTaskDone()
OUT={"created":made,"errors":errors}
`}
if(typeof module!=='undefined')module.exports={ifc,revit};