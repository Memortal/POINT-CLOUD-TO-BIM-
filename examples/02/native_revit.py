# MEMO native Revit generator. Dynamo Python 3 / PythonNet3.
# Run ONCE in an empty architectural project. Save the project as RVT afterward.
import clr, json
clr.AddReference("RevitAPI")
clr.AddReference("RevitServices")
from Autodesk.Revit.DB import *
from RevitServices.Persistence import DocumentManager
from RevitServices.Transactions import TransactionManager
from System.Collections.Generic import List
doc=DocumentManager.Instance.CurrentDBDocument
data=json.loads("{\"units\":\"m\",\"elements\":[{\"id\":\"W1\",\"type\":\"Wall\",\"min\":[5.91,0.111,0],\"max\":[6.09,11.882,3.8],\"support\":472},{\"id\":\"W2\",\"type\":\"Wall\",\"min\":[-0.12,0.226,0],\"max\":[0.12,11.821,3.8],\"support\":475},{\"id\":\"W3\",\"type\":\"Wall\",\"min\":[11.91,0.099,0],\"max\":[12.09,11.875,3.8],\"support\":470},{\"id\":\"W4\",\"type\":\"Wall\",\"min\":[17.88,0.121,0],\"max\":[18.121,11.879,3.8],\"support\":465},{\"id\":\"W5\",\"type\":\"Wall\",\"min\":[0.23,-0.12,0],\"max\":[17.746,0.12,3.8],\"support\":724},{\"id\":\"W6\",\"type\":\"Wall\",\"min\":[0.191,11.88,0],\"max\":[17.88,12.12,3.8],\"support\":725},{\"id\":\"W7\",\"type\":\"Wall\",\"min\":[-0.116,4.91,0],\"max\":[17.882,5.09,3.8],\"support\":259},{\"id\":\"W8\",\"type\":\"Wall\",\"min\":[-0.122,7.909,0],\"max\":[17.888,8.09,3.8],\"support\":254},{\"id\":\"F1\",\"type\":\"Floor\",\"min\":[0.039,0.043,-0.2],\"max\":[17.966,11.882,0],\"assumedThickness\":true},{\"id\":\"C1\",\"type\":\"Ceiling\",\"min\":[0.039,0.043,3.8],\"max\":[17.966,11.882,3.9499999999999997],\"assumedThickness\":true}],\"diagnostics\":[\"Axis 0: 8 faces, 4 wall pairs\",\"Axis 1: 8 faces, 4 wall pairs\"]}")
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
