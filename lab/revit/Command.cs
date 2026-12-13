using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.DB.Structure;
using Autodesk.Revit.UI;
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using J = System.Text.Json.JsonElement;

namespace Memo;
[Transaction(TransactionMode.Manual)]
public class Command : IExternalCommand {
    static double Ft(double m) => m / .3048;
    static XYZ P(J p,double z=0) => new XYZ(Ft(p[0].GetDouble()),Ft(p[1].GetDouble()),Ft(z));
    static double N(J v,string k) => v.GetProperty(k).GetDouble();
    static string S(J v,string k) => v.GetProperty(k).GetString();
    static CurveLoop Profile(J ring) {
        var loop=new CurveLoop();
        for(int i=1;i<ring.GetArrayLength();i++)
            loop.Append(Line.CreateBound(P(ring[i-1]),P(ring[i])));
        return loop;
    }
    static T Sized<T>(Document d,double width) where T:HostObjAttributes {
        string name="MEMO "+typeof(T).Name+" "+Math.Round(width*1000)+"mm";
        var types=new FilteredElementCollector(d).OfClass(typeof(T)).Cast<T>()
            .Where(t=>t is not WallType wt||wt.Kind==WallKind.Basic).ToList();
        var existing=types.FirstOrDefault(t=>t.Name==name);
        if(existing!=null)return existing;
        var basis=types.FirstOrDefault(t=>t.GetCompoundStructure()?.LayerCount==1)
            ?? throw new InvalidOperationException("Load a single-layer "+typeof(T).Name);
        var result=(T)basis.Duplicate(name);
        var cs=result.GetCompoundStructure();
        cs.SetLayerWidth(0,Ft(width));
        result.SetCompoundStructure(cs);
        return result;
    }
    public Result Execute(ExternalCommandData data,ref string message,ElementSet elements) {
        var pick=new Microsoft.Win32.OpenFileDialog{Filter="MEMO graph|*.json"};
        if(pick.ShowDialog()!=true)return Result.Cancelled;
        var doc=data.Application.ActiveUIDocument.Document;
        try {
            using var json=System.Text.Json.JsonDocument.Parse(File.ReadAllText(pick.FileName));
            var root=json.RootElement;
            if(S(root,"units")!="m")throw new InvalidDataException("Expected metres");
            var nodes=root.GetProperty("nodes").EnumerateArray().ToArray();
            IEnumerable<J> Of(string category)=>nodes.Where(v=>S(v,"category")==category);
            var datum=Of("Level").Single();
            double z=N(datum,"elevation"),height=N(datum,"height");
            using var tx=new Transaction(doc,"MEMO reconstruction");
            tx.Start();
            var level=new FilteredElementCollector(doc).OfClass(typeof(Level)).Cast<Level>()
                .FirstOrDefault(l=>Math.Abs(l.Elevation-Ft(z))<.0001)??Level.Create(doc,Ft(z));
            var ft=Sized<FloorType>(doc,N(Of("Floor").Single(),"thickness"));
            foreach(var region in Of("Boundary").Single().GetProperty("loops").EnumerateArray())
                Floor.Create(doc,region.EnumerateArray().Select(Profile).ToList(),ft.Id,level.Id);
            var hosts=new Dictionary<string,Wall>();
            foreach(var w in Of("Wall")){
                var axis=Line.CreateBound(P(w.GetProperty("start"),z),P(w.GetProperty("end"),z));
                var type=Sized<WallType>(doc,N(w,"thickness"));
                var wall=Wall.Create(doc,axis,type.Id,level.Id,Ft(height),0,false,false);
                wall.get_Parameter(BuiltInParameter.WALL_ATTR_ROOM_BOUNDING).Set(1);
                hosts.Add(S(w,"id"),wall);
            }
            doc.Regenerate();
            foreach(var v in nodes.Where(v=>S(v,"status")=="approved")){
                var cat=S(v,"category");
                if(cat=="Grid"){
                    double a=Ft(N(v,"coordinate"));
                    XYZ p=N(v,"axis")==0?new XYZ(a,0,0):new XYZ(0,a,0);
                    Grid.Create(doc,Line.CreateBound(p,p+(N(v,"axis")==0?XYZ.BasisY:XYZ.BasisX)*Ft(15)));
                    continue;
                }
                var bic=cat switch{
                    "Door"=>BuiltInCategory.OST_Doors,"Window"=>BuiltInCategory.OST_Windows,
                    "Column"=>BuiltInCategory.OST_StructuralColumns,"Cluster"=>BuiltInCategory.OST_Furniture,
                    _=>throw new InvalidOperationException("Unsupported reviewed category "+cat)};
                var symbol=new FilteredElementCollector(doc).OfCategory(bic).OfClass(typeof(FamilySymbol))
                    .Cast<FamilySymbol>().Single(x=>x.Name==S(v,"family"));
                if(!symbol.IsActive){symbol.Activate();doc.Regenerate();}
                if(cat=="Door"||cat=="Window"){
                    var inst=doc.Create.NewFamilyInstance(P(v.GetProperty("position"),z+N(v,"sill")),
                        symbol,hosts[S(v,"host")],level,StructuralType.NonStructural);
                    if(inst.Host?.Id!=hosts[S(v,"host")].Id)throw new InvalidOperationException("Host mismatch");
                }else{
                    var p=P(v.GetProperty("center"),z);
                    doc.Create.NewFamilyInstance(p,symbol,level,cat=="Column"?StructuralType.Column:StructuralType.NonStructural);
                }
            }
            doc.Regenerate();
            var report=new List<string>();
            foreach(var r in Of("Room")){
                var p=P(r.GetProperty("location"));
                var room=doc.Create.NewRoom(level,new UV(p.X,p.Y));
                room.Number=S(r,"id");room.Name=S(r,"name");room.UpperLimit=level;room.LimitOffset=Ft(height);
                doc.Regenerate();
                if(room.Area<=0)throw new InvalidOperationException("Unenclosed "+room.Number);
                report.Add($"{room.Number}   {room.Area*.09290304:F2} m²");
            }
            if(tx.Commit()!=TransactionStatus.Committed)return Result.Failed;
            TaskDialog.Show("MEMO · net room areas",string.Join(Environment.NewLine,report));
            return Result.Succeeded;
        }catch(Exception e){message=e.Message;return Result.Failed;}
    }
}
