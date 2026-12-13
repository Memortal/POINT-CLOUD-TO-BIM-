import json,glob,tempfile
from pathlib import Path
import numpy as np
import shapely as s
from build import prepare,reconstruct
from partition import audit
from collections import Counter

data=prepare(sorted(glob.glob('../real/hl2-c-*/scan.xyz')))
assert data[-1]['raw']==213066
assert np.allclose(np.linalg.norm(data[1],axis=1),1)
assert abs(np.linalg.det(data[-1]['sourceToLocal'])-1)<1e-8
for auto in (False,True):
    m=reconstruct(data,auto)
    suffix='-auto' if auto else ''
    saved=json.load(open('model'+suffix+'.json'))
    nodes={v['id']:v for v in m['nodes']}
    def group(k):return [v for v in nodes.values() if v['category']==k]
    assert len(nodes)==len(m['nodes'])
    assert all(x['parent'] in nodes for x in m['nodes'][1:])
    assert len(group('Room'))==(8 if auto else 7)
    assert json.loads(json.dumps([r['loops'] for r in group('Room')]))==[r['loops'] for r in saved['nodes'] if r['category']=='Room']
    a=m['metrics']
    assert np.isclose(a['net']+a['wallArea'],a['gross'])
    assert a['gap']==a['overlap']==a['outside']==0 and np.isclose(a['coverage'],100)
    assert a['vertices']>4 and a['components']==1
    walls=group('Wall')
    lines=[s.LineString([v['start'],v['end']]) for v in walls]
    assert np.isclose(sum(l.length for l in lines),s.union_all(lines).length)
    for r in group('Room'):
        assert all(r['id'] in nodes[i]['connected'] for i in r['connected'])
        poly=s.Polygon(r['loops'][0],r['loops'][1:])
        assert poly.contains(s.Point(r['location']))
        assert np.isclose(poly.length,sum(w['length'] for w in walls if r['id'] in w['rooms']))
    for v in group('Door')+group('Window'):
        host=nodes[v['host']]
        assert v['status']=='review' and v['rooms']==host['rooms']
        assert v['width']/2<=v['offset']<=host['length']-v['width']/2
        assert s.LineString([host['start'],host['end']]).distance(s.Point(v['position']))<1e-7
    assert group('Cluster') and all(v['points']>=45 for v in group('Cluster'))
    assert not group('Grid') or len(group('Column'))>=2
    print(m['mode'],Counter(v['category'] for v in nodes.values()))
    if auto:
        blind=reconstruct((data[0],data[1],np.zeros_like(data[2]),data[3]),True)
        assert m==blind
    else:
        assert len(walls)==32 and group('Door')
        w=walls[0]
        new=reconstruct(data,review={'history':[dict(op='width',edge=[list(w['start']),list(w['end'])],value=.18)]})
        assert new['metrics']['net']<a['net']
        for bad in [[poly,poly],[poly.buffer(-.1)]]:
            try:audit(poly,bad)
            except ValueError:continue
            raise AssertionError('Bad partition passed')
print('Topology, evidence, edits and blind regression passed')

# Use one real room for format round trips. No independent format benchmark implied.
import laspy,pye57,plyfile
from ingest import read
q=read('../real/hl2-c-01/scan.xyz')
with tempfile.TemporaryDirectory() as folder:
    base=Path(folder)/'capture'
    np.savetxt(base.with_suffix('.pts'),q,header=str(len(q)),comments='')
    las=laspy.create()
    las.header.scales=np.array([.00001]*3)
    las.x,las.y,las.z=q.T
    for ext in ['.las','.laz']:
        las.write(base.with_suffix(ext))
    a=np.empty(len(q),dtype=[(k,'f8') for k in 'xyz'])
    for k,c in zip('xyz',q.T):a[k]=c
    plyfile.PlyData([plyfile.PlyElement.describe(a,'vertex')]).write(str(base.with_suffix('.ply')))
    obj=pye57.E57(str(base.with_suffix('.e57')),mode='w')
    obj.write_scan_raw({'cartesian'+k:c.copy() for k,c in zip('XYZ',q.T)})
    obj.close()
    for path in sorted(Path(folder).glob('capture.*')):
        assert np.allclose(read(path),q,atol=1e-5,rtol=0)
        print(path.suffix,len(q),'points verified')
