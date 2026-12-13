MEMO Apartment C | Revit 2027 only
Extract all files. Close Revit. Run Setup.cmd. It copies the DLL and manifest to the current user's Revit 2027 add-ins folder.
Start Revit. Open the unmodified experimental Apartment C RVT or a blank new architectural project at elevation zero with loaded wall-hosted doors, windows and architectural columns.
Choose Add-Ins > External Tools > MEMO Apartment C. Save As a new RVT. Inspect the result before accepting any inferred component. The add-in skips unsupported placements and reports them.
To remove, close Revit and remove ApartmentC.addin and MEMO-C/Memo.dll from %APPDATA%/Autodesk/Revit/Addins/2027.
Experimental. Build tested against API references. Revit runtime testing pending.
