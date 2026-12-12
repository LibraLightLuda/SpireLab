import queue,threading,time,tempfile,hashlib
import core as C,overlay,saves
from pathlib import Path
def test_copy(tmp):
 saves.root=tmp/'steam';saves.documents=lambda:tmp/'archives';saves.stopped=lambda:None
 slot=saves.root/'123'/'profile1';(slot/'saves').mkdir(parents=True)
 for f in ['current_run.save','progress.save']:(slot/'saves'/f).write_text('{}')
 (slot/'old.run').write_bytes(b'run')
 old=saves.hashes(slot);saves.copy_slot('123',1,2)
 assert saves.hashes(saves.root/'123/modded/profile2')==old
 try:saves.copy_slot('123',1,2)
 except ValueError:pass
 else:raise AssertionError('overwrite')
 archive=next(saves.documents().iterdir())
 saves.copy_slot('123',1,3,archive.name)
 assert saves.hashes(slot)==saves.hashes(saves.root/'123/modded/profile3')==old
 print('copy, restore to unused slot and overwrite guard passed')
def test_live(tmp):
 now=time.time()*1000
 assert overlay.storage_label(dict(at=now,storage='normal'))=='일반 세이브 · 원본'
 assert overlay.storage_label(dict(at=now,storage='modded'))=='모드 세이브'
 assert overlay.storage_label(dict(at=now-4000,storage='normal'))=='연결 대기'
 assert overlay.storage_label(dict(at=now))=='저장소 확인 중'
 source=overlay.LIVE/'live.bin';fallback=C.home('IRONCLAD')/'example-1.bin'
 if not source.exists():source=fallback
 raw=source.read_bytes()
 if int.from_bytes(raw[:4],'little')!=22:source=fallback;raw=source.read_bytes()
 overlay.LIVE=tmp;f=tmp/'live.bin';f.write_bytes(raw)
 stop=threading.Event();out=queue.Queue()
 def push(seq,wrong=False):
  C.write(tmp/'current.json',dict(status='ok',character='IRONCLAD',seq=seq,at=int(time.time()*1000),session='qa',hash='wrong' if wrong else hashlib.sha256(raw).hexdigest()))
 push(1)
 th=threading.Thread(target=overlay.worker,args=(out,None,stop),daemon=True);th.start()
 try:
  start=time.monotonic()
  while not (tmp/'advice.json').exists():
   push(1);time.sleep(.2)
   if time.monotonic()-start>40:raise TimeoutError(list(out.queue))
  response=C.read(tmp/'advice.json')
  assert response['seq']==1 and response['order'] and response['session']=='qa'
  _,stage,rows,_=list(out.queue)[-1][2]
  panel=response['panel']
  state=C.read(tmp/'current.json')
  assert overlay.live_display(state)[2][2][0][0]==rows[0][0]
  assert overlay.live_display(dict(state,session='other'))=='AI 분석 중'
  assert not (tmp/'watch').exists()
  assert panel['stage']==stage
  assert panel['rows']==[dict(name=name,probability=f'{p:.1%}',hint=hint,spans=overlay.hint_spans(hint)) for name,p,hint in rows[:5]]
  hint='직접 피해 12   방어 5   턴 종료 시 손실 3 HP'
  spans=overlay.hint_spans(hint)
  assert ''.join(s['text'] for s in spans)==hint
  assert [s['color'] for s in spans if s['text'].isdigit()]==list(overlay.STAT_INK.values())
  assert not overlay.hint_spans('직접 피해 0   방어 0   턴 종료 시 손실 0 HP')
  expected=response['order'] if len(response['order'])>1 else []
  assert panel['plays']==[overlay.desc(C.parse(raw),i) for i in expected]
  sequence=response['order'];obs=C.parse(raw);assert not obs.tok_priv.any()
  print('verified source',source.name,obs.hp,obs.floor,sequence,'display',list(out.queue)[-1][2][2][:2])
  push(2,True);time.sleep(.6);assert C.read(tmp/'advice.json')['seq']==1
  push(2);time.sleep(1);assert C.read(tmp/'advice.json')['seq']==2
  time.sleep(2.6);assert '대기' in list(out.queue)[-1]
  print('stale and mismatched frame rejection passed')
 finally:stop.set();th.join(timeout=5)
if __name__=='__main__':
 with tempfile.TemporaryDirectory() as d:test_copy(Path(d));test_live(Path(d))

