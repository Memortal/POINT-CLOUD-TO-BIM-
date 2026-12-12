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
data=json.loads("{\"units\":\"m\",\"elements\":[{\"id\":\"hl2-c-01-W1\",\"type\":\"Wall\",\"min\":[2.25917,4.32787,0.10744],\"max\":[3.7707,4.67583,2.49895],\"support\":867},{\"id\":\"hl2-c-01-F1\",\"type\":\"Floor\",\"min\":[2.29353,3.9831,-0.09256000000000002],\"max\":[3.74668,6.17743,0.10744],\"assumedThickness\":true},{\"id\":\"hl2-c-01-C1\",\"type\":\"Ceiling\",\"min\":[2.29353,3.9831,2.49895],\"max\":[3.74668,6.17743,2.6489499999999997],\"assumedThickness\":true},{\"id\":\"hl2-c-02-F1\",\"type\":\"Floor\",\"min\":[2.2557,6.58315,-0.09188000000000002],\"max\":[3.76021,8.71324,0.10812],\"assumedThickness\":true},{\"id\":\"hl2-c-02-C1\",\"type\":\"Ceiling\",\"min\":[2.2557,6.58315,2.51113],\"max\":[3.76021,8.71324,2.66113],\"assumedThickness\":true},{\"id\":\"hl2-c-03-W1\",\"type\":\"Wall\",\"min\":[4.95293,0.81068,0.08541],\"max\":[5.13133,3.40499,2.65583],\"support\":2681},{\"id\":\"hl2-c-03-W2\",\"type\":\"Wall\",\"min\":[4.98141,3.33776,0.08541],\"max\":[9.78553,3.52585,2.65583],\"support\":5978},{\"id\":\"hl2-c-03-F1\",\"type\":\"Floor\",\"min\":[4.87611,0.70329,-0.11459000000000001],\"max\":[9.76129,3.51931,0.08541],\"assumedThickness\":true},{\"id\":\"hl2-c-03-C1\",\"type\":\"Ceiling\",\"min\":[4.87611,0.70329,2.65583],\"max\":[9.76129,3.51931,2.80583],\"assumedThickness\":true},{\"id\":\"hl2-c-04-F1\",\"type\":\"Floor\",\"min\":[0.27287,1.00596,-0.09964],\"max\":[3.73794,3.80225,0.10036],\"assumedThickness\":true},{\"id\":\"hl2-c-04-C1\",\"type\":\"Ceiling\",\"min\":[0.27287,1.00596,2.67828],\"max\":[3.73794,3.80225,2.82828],\"assumedThickness\":true},{\"id\":\"hl2-c-05-W1\",\"type\":\"Wall\",\"min\":[4.85447,2.59749,0.10181],\"max\":[5.06357,12.07588,2.5218],\"support\":9560},{\"id\":\"hl2-c-05-F1\",\"type\":\"Floor\",\"min\":[3.69958,2.71212,-0.09819000000000001],\"max\":[5.01702,12.07017,0.10181],\"assumedThickness\":true},{\"id\":\"hl2-c-05-C1\",\"type\":\"Ceiling\",\"min\":[3.69958,2.71212,2.5218],\"max\":[5.01702,12.07017,2.6717999999999997],\"assumedThickness\":true},{\"id\":\"hl2-c-06-W1\",\"type\":\"Wall\",\"min\":[0.3041,11.49932,0.11786],\"max\":[3.69437,11.76039,2.68615],\"support\":3083},{\"id\":\"hl2-c-06-F1\",\"type\":\"Floor\",\"min\":[0.81506,9.46483,-0.08214],\"max\":[3.72932,11.54471,0.11786],\"assumedThickness\":true},{\"id\":\"hl2-c-06-C1\",\"type\":\"Ceiling\",\"min\":[0.81506,9.46483,2.68615],\"max\":[3.72932,11.54471,2.83615],\"assumedThickness\":true},{\"id\":\"hl2-c-07-F1\",\"type\":\"Floor\",\"min\":[4.84595,3.62702,-0.12407000000000001],\"max\":[10.43317,7.02458,0.07593],\"assumedThickness\":true},{\"id\":\"hl2-c-07-C1\",\"type\":\"Ceiling\",\"min\":[4.84595,3.62702,2.65433],\"max\":[10.43317,7.02458,2.8043299999999998],\"assumedThickness\":true}],\"diagnostics\":[\"Combined independently reconstructed room models in the dataset's shared scan coordinate frame; no reference geometry used. Partial geometry only; no merging or registration to reference IFC.\"]}")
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
