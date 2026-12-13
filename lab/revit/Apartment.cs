using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.DB.Structure;
using Autodesk.Revit.UI;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using J = System.Text.Json.JsonElement;

namespace Memo;
[Transaction(TransactionMode.Manual)]
public class Apartment : IExternalCommand {
    static double F(double x)=>x/.3048;
    static XYZ Point(J p)=>new XYZ(F(p[0].GetDouble()),F(p[1].GetDouble()),0);
    static string Id(J item)=>item.GetProperty("id").GetString();
    static string Kind(J item)=>item.GetProperty("category").GetString();
    static List<T> All<T>(Document d) where T:Element =>
        new FilteredElementCollector(d).OfClass(typeof(T)).Cast<T>().ToList();
    static T TypeFor<T>(Document d,double size) where T:HostObjAttributes {
        var types=All<T>(d).Where(t=>t is not WallType wt||wt.Kind==WallKind.Basic).ToList();
        string name="MEMO "+typeof(T).Name+" "+Math.Round(size*1000)+" mm";
        var found=types.FirstOrDefault(t=>t.Name==name);
        if(found!=null)return found;
        var source=types.Where(t=>t.GetCompoundStructure()!=null).OrderBy(t=>t.GetCompoundStructure().LayerCount).First();
        var result=(T)source.Duplicate(name);
        result.SetCompoundStructure(CompoundStructure.CreateSingleLayerCompoundStructure(MaterialFunctionAssignment.Structure,F(size),ElementId.InvalidElementId));
        return result;
    }
    static void Mark(Element e,string note) {
        var p=e.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS);
        if(p!=null&&!p.IsReadOnly)p.Set(note);
    }
    static bool Matches(Wall w,XYZ a,XYZ b){
        if(w.Location is not LocationCurve l)return false;
        var p=l.Curve.GetEndPoint(0);var q=l.Curve.GetEndPoint(1);
        return (p.DistanceTo(a)<.005&&q.DistanceTo(b)<.005)||(p.DistanceTo(b)<.005&&q.DistanceTo(a)<.005);
    }
    static double Width(FamilySymbol s)=>s.get_Parameter(BuiltInParameter.FAMILY_WIDTH_PARAM)?.AsDouble()??0;
    static FamilySymbol Symbol(Document d,BuiltInCategory category,double target) {
        var s=new FilteredElementCollector(d).OfClass(typeof(FamilySymbol)).OfCategory(category).Cast<FamilySymbol>()
            .Where(x=>category==BuiltInCategory.OST_Columns||x.Family.FamilyPlacementType==FamilyPlacementType.OneLevelBasedHosted)
            .OrderBy(x=>Math.Abs(Width(x)-F(target))).ThenBy(x=>x.Id.Value).FirstOrDefault();
        if(s==null)throw new InvalidOperationException("No compatible loaded type for "+category);
        if(!s.IsActive){s.Activate();d.Regenerate();}
        return s;
    }
    public Result Execute(ExternalCommandData data,ref string message,ElementSet elements){
        var doc=data.Application.ActiveUIDocument?.Document;
        if(doc==null||doc.IsFamilyDocument){message="Use a project document.";return Result.Failed;}
        try{
            using var input=typeof(Apartment).Assembly.GetManifestResourceStream("ApartmentC.json");
            using var json=JsonDocument.Parse(input);
            var nodes=json.RootElement.GetProperty("nodes").EnumerateArray().ToArray();
            var level=All<Level>(doc).FirstOrDefault(l=>Math.Abs(l.ProjectElevation)<.0001);
            var existing=All<Wall>(doc);
            var hosts=new Dictionary<string,Wall>();
            var notes=new List<string>();
            bool finish=existing.Count>0;
            var rooms=new FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Rooms).WhereElementIsNotElementType().GetElementCount();
            if(rooms!=0||existing.Count>32||(!finish&&All<Floor>(doc).Count!=0))
                throw new InvalidOperationException("Open the unmodified MEMO Apartment C export or a blank architectural project.");
            var consent=TaskDialog.Show("Apartment C · Step 5",
                "Create the seven rooms and fit six inferred corridor doors, two possible windows and one review column using loaded families? Dimensions and locations require review. Use Save As on a new copy.",
                TaskDialogCommonButtons.Yes|TaskDialogCommonButtons.Cancel);
            if(consent!=TaskDialogResult.Yes)return Result.Cancelled;
            double height=nodes.Single(v=>Kind(v)=="Level").GetProperty("height").GetDouble();
            using var tx=new Transaction(doc,"MEMO Apartment C • Step 5");
            tx.Start();
            level??=Level.Create(doc,0);
            if(!finish){
                var profile=new CurveLoop();
                var ring=nodes.Single(v=>Kind(v)=="Boundary").GetProperty("loops")[0][0];
                for(int i=1;i<ring.GetArrayLength();i++)profile.Append(Line.CreateBound(Point(ring[i-1]),Point(ring[i])));
                var slab=Floor.Create(doc,new List<CurveLoop>{profile},TypeFor<FloorType>(doc,.2).Id,level.Id);
                Mark(slab,"F1 | inferred 200 mm slab");
            }
            foreach(var v in nodes.Where(x=>Kind(x)=="Wall")){
                XYZ a=Point(v.GetProperty("start")),b=Point(v.GetProperty("end"));
                var wall=finish?existing.Single(w=>Matches(w,a,b)):
                    Wall.Create(doc,Line.CreateBound(a,b),TypeFor<WallType>(doc,v.GetProperty("thickness").GetDouble()).Id,level.Id,F(height),0,false,false);
                wall.get_Parameter(BuiltInParameter.WALL_ATTR_ROOM_BOUNDING).Set(1);
                Mark(wall,Id(v)+" | "+v.GetProperty("method").GetString());
                hosts.Add(Id(v),wall);
            }
            doc.Regenerate();
            foreach(var r in nodes.Where(x=>Kind(x)=="Room")){
                var p=Point(r.GetProperty("location"));
                var room=doc.Create.NewRoom(level,new UV(p.X,p.Y));
                room.Name=r.GetProperty("name").GetString();room.Number=Id(r);
                room.UpperLimit=level;room.LimitOffset=F(height);doc.Regenerate();
                if(room.Area<=0)throw new InvalidOperationException(room.Number+" is unenclosed");
                notes.Add(room.Number+"  "+(room.Area*.09290304).ToString("F2")+" m²");
            }
            void Attempt(string label,Action work){
                using var sub=new SubTransaction(doc);sub.Start();
                try{work();doc.Regenerate();if(sub.Commit()!=TransactionStatus.Committed)notes.Add(label+" rolled back");}
                catch(Exception ex){if(sub.GetStatus()==TransactionStatus.Started)sub.RollBack();notes.Add(label+" skipped · "+ex.Message);}
            }
            Attempt("E040",()=>{
                var old=new FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Columns).WhereElementIsNotElementType().OfType<FamilyInstance>()
                    .FirstOrDefault(v=>v.Location is LocationPoint l&&l.Point.DistanceTo(new XYZ(F(10.1864),F(4.7209),0))<F(.05));
                var col=old??doc.Create.NewFamilyInstance(new XYZ(F(10.1864),F(4.7209),0),Symbol(doc,BuiltInCategory.OST_Columns,.16),level,StructuralType.NonStructural);
                Mark(col,"E040 | REVIEW | vertical cluster, structural use unknown");
                var top=col.get_Parameter(BuiltInParameter.FAMILY_TOP_LEVEL_PARAM);
                var offset=col.get_Parameter(BuiltInParameter.FAMILY_TOP_LEVEL_OFFSET_PARAM);
                if(top!=null&&offset!=null&&!top.IsReadOnly&&!offset.IsReadOnly){
                    var upper=All<Level>(doc).Where(l=>l.ProjectElevation>0).OrderBy(l=>l.ProjectElevation).FirstOrDefault()??Level.Create(doc,F(height));
                    top.Set(upper.Id);offset.Set(F(height)-upper.ProjectElevation);
                }
            });
            // Coordinates picked in local point-cloud elevations. No reference IFC inputs.
            int count=0;
            foreach(var (key,x,y,sill,width) in new (string,double,double,double,double)[]{
                ("W16",3.8,3.25,0,.76),("W17",3.8,5,0,.76),("W18",3.8,8.2,0,.76),
                ("W19",3.8,10.92,0,.81),("W23",5.1,3.04,0,.81),("W28",5.1,6.52,0,.81),
                ("W12",1.3,12.2,1.02,1.15),("W24",9.9,1.9,.88,1.1)}){
                Attempt(key,()=>{
                    var type=Symbol(doc,sill==0?BuiltInCategory.OST_Doors:BuiltInCategory.OST_Windows,width);
                    var p=new XYZ(F(x),F(y),F(sill));var w=hosts[key];
                    if(w.Location is not LocationCurve line||Math.Min(line.Curve.GetEndPoint(0).DistanceTo(new XYZ(p.X,p.Y,0)),line.Curve.GetEndPoint(1).DistanceTo(new XYZ(p.X,p.Y,0)))<Width(type)/2+.01)
                        throw new InvalidOperationException("Type exceeds jamb clearance");
                    var item=doc.Create.NewFamilyInstance(p,type,w,level,StructuralType.NonStructural);
                    if(item.Host?.Id!=w.Id)throw new InvalidOperationException("Host mismatch");
                    var parameter=item.get_Parameter(BuiltInParameter.INSTANCE_SILL_HEIGHT_PARAM);
                    if(parameter!=null&&!parameter.IsReadOnly)parameter.Set(F(sill));
                    Mark(item,"REVIEW | "+key+" | scan hypothesis, nominal family size");
                    doc.Regenerate();count++;
                });
            }
            if(tx.Commit()!=TransactionStatus.Committed)return Result.Failed;
            TaskDialog.Show("Apartment C · Save As RVT","32 walls · 7 rooms · "+count+" opening placements\n"+string.Join("\n",notes));
            return Result.Succeeded;
        }catch(Exception e){message=e.Message;return Result.Failed;}
    }
}
