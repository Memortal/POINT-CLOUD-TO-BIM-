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
data=json.loads("{\"units\":\"m\",\"elements\":[{\"id\":\"W1\",\"type\":\"Wall\",\"min\":[4.911,0.085,0.001],\"max\":[5.09,9.946,2.899],\"support\":301},{\"id\":\"W2\",\"type\":\"Wall\",\"min\":[-0.119,0.095,0.001],\"max\":[0.12,9.683,2.899],\"support\":306},{\"id\":\"W3\",\"type\":\"Wall\",\"min\":[8.91,0.097,0.001],\"max\":[9.091,9.872,2.899],\"support\":307},{\"id\":\"W4\",\"type\":\"Wall\",\"min\":[12.881,0.073,0.001],\"max\":[13.12,9.877,2.899],\"support\":289},{\"id\":\"W5\",\"type\":\"Wall\",\"min\":[0.122,-0.121,0.001],\"max\":[12.881,0.121,2.899],\"support\":397},{\"id\":\"W6\",\"type\":\"Wall\",\"min\":[0.214,9.88,0.001],\"max\":[12.805,10.12,2.899],\"support\":388},{\"id\":\"W7\",\"type\":\"Wall\",\"min\":[0.119,5.91,0.001],\"max\":[12.769,6.09,2.899],\"support\":243},{\"id\":\"W8\",\"type\":\"Wall\",\"min\":[0.029,3.91,0.001],\"max\":[12.882,4.09,2.899],\"support\":161},{\"id\":\"F1\",\"type\":\"Floor\",\"min\":[0.078,0.071,-0.199],\"max\":[12.883,9.945,0.001],\"assumedThickness\":true},{\"id\":\"C1\",\"type\":\"Ceiling\",\"min\":[0.078,0.071,2.899],\"max\":[12.883,9.945,3.049],\"assumedThickness\":true}],\"diagnostics\":[\"Axis 0: 8 faces, 4 wall pairs\",\"Axis 1: 8 faces, 4 wall pairs\"]}")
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
