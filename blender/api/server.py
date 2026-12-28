class LocalMica:
    def __init__(self):
        self.jobs=RenderJobs()
        self.playing=False
        self.clients={}
        self.server=socket.socket()
        if os.name=='nt':
            self.server.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        else:
            self.server.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        self.server.bind(('127.0.0.1',PORT))
        self.server.listen(8)
        self.server.setblocking(False)
        self.key=secrets.token_hex(24)
        with open(KEYPATH,'w',opener=lambda p,f:os.open(p,f,0o600)) as file:
            file.write(self.key)
        self.tickfn=self.tick
        self.cleanup=self.close
        self.quit=False
        bpy.app.handlers.load_pre.append(self.cleanup)
        bpy.app.timers.register(self.tickfn,first_interval=.01)
    def close(self,*args):
        self.quit=True
        self.jobs.cancel()
        self.server.close()
        for c in list(self.clients):self.drop(c)
        if bpy.app.timers.is_registered(self.tickfn) and not args==('timer',):
            bpy.app.timers.unregister(self.tickfn)
        if self.cleanup in bpy.app.handlers.load_pre:bpy.app.handlers.load_pre.remove(self.cleanup)
        if bpy.app.driver_namespace.get('_mica_api') is self:bpy.app.driver_namespace.pop('_mica_api')
        try:
            if KEYPATH.read_text()==self.key:KEYPATH.unlink()
        except OSError:pass
    def drop(self,c):
        self.clients.pop(c,None)
        c.close()
    def status(self):
        return dict(character=character(),robot=R.name,motion=plan['name'] if S!=source_scene else R.get('motion_current','original'),frame=S.frame_current,
                    fps=S.render.fps/S.render.fps_base,end=S.frame_end,playing=self.playing)
    def play(self):
        self.start=time.monotonic()
        self.first=S.frame_current
        self.playing=True
    def command(self,raw,body):
        parts=raw.decode('latin1').split('\r\n')
        method,path,_=parts[0].split()
        headers={}
        for line in parts[1:]:
            key,value=line.split(':',1)
            headers[key.lower()]=value.strip()
        if headers.get('host') not in ('127.0.0.1:'+str(PORT),'localhost:'+str(PORT)) or 'origin' in headers or not secrets.compare_digest(headers.get('x-mica-key','').encode(),self.key.encode()):
            return 403,{'error':'Use local CLI or X-MICA-Key'}
        name=path[1:]
        if _gait_pending:flush_gait()
        if name=='gait' and method=='GET':
            return 200,dict(fields=GAIT_FIELDS,styles=GAIT_STYLES,
                            scene=current if in_lab() else None,
                            profiles=plan['report']['profiles'] if in_lab() else {})
        if method=='POST' and (name=='gait' or name.startswith('gait/')):
            if bpy.context.scene!=S:return 409,dict(error='Select MICA scene')
            data=json.loads(body.decode('utf-8-sig') or '{}')
            if name=='gait':
                check(data,'count angle')
                angle=num(data.get('angle',25),0,90,'angle')
                start_gait(data.get('count',5))
                S.gait_angle=angle
                self.play()
                return 200,plan['report']
            index=int(name[5:])
            result=set_lane(index,data)
            load_gait_controls(index)
            return 200,result
        if name=='jobs' or name.startswith('jobs/'):return self.jobs.query(method,name)
        if name in ('camera','lights','snapshot','render'):
            if bpy.context.scene!=S or R.mode=='EDIT':return 409,{'error':'Use MICA scene in Object Mode'}
            if method=='GET' and name=='camera':return 200,describe_camera()
            if method=='GET' and name=='lights':return 200,describe_lights()
            if method!='POST':return 405,{'error':'Expected POST'}
            data=json.loads(body.decode('utf-8-sig') or '{}')
            if name=='camera':return 200,update_camera(data)
            if name=='lights':return 200,update_lights(data)
            return self.jobs.submit(name,data)
        if method=='GET':
            if name=='status':return 200,self.status()
            if name=='motions':return 200,{k:x['description'] for k,x in spec.items()}
            if name=='catalog':return 200,catalog()
            if name=='timeline':return 200,dict(source=current,**timeline(plan)) if S!=source_scene or R.get('motion_current')!='original' else (dict(source=None,name='original'))
            if name=='pose' and S!=source_scene:
                bpy.context.view_layer.update()
                return 200,world_snapshot(S)
            if name=='pose':
                bpy.context.view_layer.update()
                return 200,dict(**self.status(),space='world',bones={b.name:dict(head=list(R.matrix_world@b.head),tail=list(R.matrix_world@b.tail),matrix=[list(row) for row in R.matrix_world@b.matrix]) for b in P})
        if method!='POST':return 404,{'error':'Unknown route'}
        if name=='shutdown':
            self.quit=True;return 200,{'server':'stopping'}
        name=aliases.get(name,name)
        if bpy.context.scene!=S or R.mode=='EDIT':return 409,{'error':'Use MICA scene in Object Mode'}
        if name in ('mica','waiter','cat'):
            set_character(name)
            return 200,self.status()
        if name in ('compose','validate','add'):
            doc=json.loads(body.decode('utf-8-sig'))
            if name=='add':
                if not isinstance(doc,dict):raise ValueError('Expected clip object')
                doc=append_clip(doc)
            candidate=norm(doc)
            if name=='validate':return 200,timeline(candidate)
            t=S.frame_current if name=='add' else 1
            stop_preview();bake(doc,t);self.play()
        elif name in docs or name in spec:
            stop_preview();bake(docs.get(name) or single(name));self.play()
        elif name=='original':stop_preview();original();self.play()
        elif name.startswith('frame/'):
            frame=int(name[6:])
            if not S.frame_start<=frame<=S.frame_end:return 400,{'error':'Frame outside action'}
            stop_preview();S.frame_set(frame)
        elif name=='stop':stop_preview();S.frame_set(S.frame_start)
        elif name=='pause':stop_preview()
        elif name=='play':
            stop_preview()
            if S.frame_current>=S.frame_end:S.frame_set(S.frame_start)
            self.play()
        else:return 404,{'error':'Unknown route'}
        return 200,self.status()
    def tick(self):
        try:
            return self.poll()
        except Exception as exc:
            print('MICA API stopped:',exc)
            self.close('timer')
            return None
    def poll(self):
        self.jobs.poll()
        if self.quit:
            self.close('timer');return None
        if self.playing and not bpy.app.background and bpy.context.screen and bpy.context.screen.is_animation_playing:self.playing=False
        if self.playing:
            f=self.first+int((time.monotonic()-self.start)*S.render.fps/S.render.fps_base)
            if in_lab():f=1+(f-1)%S.frame_end
            elif f>=S.frame_end:self.playing=False
            if S.frame_current!=f:S.frame_set(min(f,S.frame_end))
        for _ in range(4):
            if len(self.clients)>=8:break
            try:c,_=self.server.accept()
            except BlockingIOError:break
            c.setblocking(False)
            self.clients[c]=[time.monotonic(),b'',None]
        for c,(at,data,out) in list(self.clients.items()):
            if time.monotonic()-at>(60 if out else 5):self.drop(c);continue
            try:
                if out is None:
                    chunk=c.recv(8192)
                    if not chunk:self.drop(c);continue
                    data+=chunk
                    if len(data)>147456:self.drop(c);continue
                    if b'\r\n\r\n' not in data:
                        self.clients[c][1]=data;continue
                    raw,body=data.split(b'\r\n\r\n',1)
                    try:
                        hdr={r.split(b':',1)[0].lower():r.split(b':',1)[1].strip() for r in raw.split(b'\r\n')[1:]}
                        n=int(hdr.get(b'content-length',b'0'))
                        if not 0<=n<=131072 or b'transfer-encoding' in hdr:raise ValueError('Use Content-Length up to 128 KiB')
                        if len(body)<n:
                            self.clients[c][1]=data;continue
                        code,obj=self.command(raw,body[:n])
                    except (ValueError,TypeError) as exc:code,obj=400,{'error':str(exc)}
                    except Exception as exc:code,obj=500,{'error':str(exc)}
                    payload=json.dumps(obj).encode()
                    out=('HTTP/1.1 %d %s\r\nContent-Type: application/json; charset=utf-8\r\nContent-Length: %d\r\nConnection: close\r\nCache-Control: no-store\r\n\r\n'%(code,'OK' if code==200 else 'Accepted' if code==202 else 'Error',len(payload))).encode()+payload
                    out=memoryview(out)
                    self.clients[c][0]=time.monotonic()
                    self.clients[c][2]=out
                rest=out[c.send(out):]
                if not rest:self.drop(c)
                else:self.clients[c][2]=rest
            except BlockingIOError:continue
            except OSError:self.drop(c)
        return .016 if self.playing or self.clients else .045

