from compare import compare
from export_ifc import check,export
import json,numpy as np,tempfile
from pathlib import Path
import ifcopenshell as ifc

for suffix in ('','-auto'):
    m=json.load(open('model'+suffix+'.json'))
    report,_=compare(m)
    stored=json.load(open('report'+suffix+'.json'))
    assert np.isclose(stored['netIoU'],report['netIoU'],atol=.002)
    assert report['netIoU']>.5
    assert check('model'+suffix+'.ifc')==sum(v['category'] in ('Floor','Wall','Room') for v in m['nodes'])
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'test.ifc'
        export(m,path)
        if not suffix:
            next(v for v in m['nodes'] if v['category']=='Door')['status']='approved'
            export(m,path)
            f=ifc.open(str(path))
            assert len(f.by_type('IfcRelVoidsElement'))==len(f.by_type('IfcRelFillsElement'))==1
print('Registration, IFC geometry, schema and approved door host passed')
