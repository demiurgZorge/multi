from MICA_Studio import request
from pathlib import Path
import time,json
def scene(k):return json.loads(Path('scenarios/'+k+'.json').read_text())
assert len(request('catalog')['motions'])==150
print(request('compose',scene('greeting')))
time.sleep(.36)
print(request('add',{'motion':'wave','params':{'side':'R'}}))
print(request('pause',{}))
assert len(request('timeline')['events'])==5
print(request('frame/63',{}))
assert len(request('pose')['bones'])==58
for x in [{'clips':[{'motion':'left'},{'motion':'run','start':1}]},{'clips':[{'motion':'wave','params':{'side':'Z'}}]},{'clips':[{'motion':'test'}]}]:
 try:request('compose',x);raise AssertionError
 except ValueError:pass
assert request('status')['frame']==63
assert request('validate',scene('travel'))['events'][-1]['end_position'][1]<-5
print(request('original',{}),request('squat',{}))
for key in ['exchange','door','route','duet']:
    doc=scene(key)
    assert request('validate',doc)['name']==key
    assert request('compose',doc)['motion']==key
    request('pause',{})
    request('frame/25',{})
    assert set(request('pose')['actors'])==set(doc['actors'])
    assert request('timeline')['name']==key
assert request('hello',{})['motion']=='hello'
print(request('shutdown',{}))
