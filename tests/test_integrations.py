import json, tempfile, threading, unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from engine.integrations import start_server
from engine.backend.catalog import Catalog


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'db.sqlite'
        cat=Catalog(self.path)
        with cat.db:
            cat.db.execute("INSERT INTO event VALUES(1,'Evento')")
            cat.db.execute("INSERT INTO fight VALUES(1,1,'Luta')")
            cat.db.execute("INSERT INTO round(fight_id,number) VALUES(1,1)")
            cat.db.execute("INSERT INTO file(path,frames,fps_num,fps_den) VALUES('local.mp4',100,30,1)")
            cat.db.execute("INSERT INTO clip(round_id,name,file_id,start,end,athlete,highlight) VALUES(1,'Lance',1,0,50,'João',1)")
            cat.db.execute("INSERT INTO clip(round_id,name,file_id,start,end,athlete,highlight) VALUES(1,'Lance B',1,0,50,'João',1)")
            cat.db.execute("INSERT INTO sequence VALUES(1,'Resumo')")
        from engine.backend import angles
        angles.link(cat,1,2,0,0,'B')
        cat.db.close()
        def action(cat,op,b):
            if op=='state': return {'state':True}
            if op=='status': return {'status':True}
            if op=='add_fight':
                with cat.db:
                    fid=cat.db.execute("INSERT INTO fight(event_id,name) VALUES(1,?)",(b.get('title','Nova'),)).lastrowid
                    cat.db.executemany('INSERT INTO round(fight_id,number) VALUES(?,?)',[(fid,n) for n in range(1,b.get('rounds',3)+1)])
                return {'id':fid}
            if op=='tag_clips':
                cat.tag_clips(b.get('ids'),athlete=b.get('athlete'),highlight=b.get('highlight')); return {}
            if op=='build_highlights':
                return cat.build_highlight_queue(1,fight_id=b.get('fight'),round_number=b.get('round'),athlete=b.get('athlete'),only_highlights=b.get('only_highlights',True))
            if op=='build_multicam': return cat.build_multicam_queue(1,clip_id=b.get('clip_id'),angles=b.get('angles'))
            if op=='restore_queue': return cat.restore_sequence(1,b.get('snapshot_id'))
        self.server=start_server(self.path,action,threading.Lock(),0,'secret')
        self.base='http://127.0.0.1:%d'%self.server.server_address[1]
    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.tmp.cleanup()
    def req(self,path,method='GET',obj=None,token='secret',raw=None):
        headers={}
        if token is not None: headers['Authorization']='Bearer '+token
        data=raw if raw is not None else (json.dumps(obj).encode() if obj is not None else None)
        if data is not None: headers['Content-Type']='application/json'
        try:
            with urlopen(Request(self.base+path,data=data,headers=headers,method=method)) as r:return r.status,json.loads(r.read())
        except HTTPError as e:
            try: return e.code,json.loads(e.read())
            finally: e.close()
    def test_auth_health_state(self):
        self.assertEqual(self.req('/health',token=None)[0],200)
        self.assertEqual(self.req('/state',token=None)[0],401)
        self.assertEqual(self.req('/state',token='wrong')[0],401)
        self.assertEqual(self.req('/state')[0],200)
    def test_highlights_filters(self):
        self.assertEqual(self.req('/highlights?fight=1&round=1&athlete=Jo%C3%A3o')[1]['count'],2)
        self.assertEqual(self.req('/highlights?only_highlights=false')[1]['count'],2)
        self.assertEqual(self.req('/highlights?fight=bad')[0],400)
    def test_post_non_string_op(self):
        for op in ([], {}):
            status,payload=self.req('/action','POST',{'op':op})
            self.assertEqual(status,400)
            self.assertEqual(payload,{'error':'Operação inválida'})
            self.assertEqual(self.req('/health',token=None)[0],200)

    def test_post_restrictions(self):
        self.assertEqual(self.req('/action','POST',{'op':'add_fight','title':'Nova','rounds':2})[0],200)
        self.assertEqual(self.req('/action','POST',{'op':'tag_clips','ids':[1],'athlete':'João','highlight':True})[0],200)
        self.assertEqual(self.req('/action','POST',{'op':'build_highlights','fight':1,'round':1})[0],200)
        self.assertEqual(self.req('/action','POST',{'op':'build_multicam','clip_id':1})[0],200)
        cat=Catalog(self.path); cat.snapshot_sequence(1); cat.db.close()
        self.assertEqual(self.req('/action','POST',{'op':'restore_queue'})[0],200)
        self.assertEqual(self.req('/action','POST',{'op':'add_round'})[0],403)
        self.assertEqual(self.req('/action','POST',{'op':'delete_clips'})[0],403)
        self.assertEqual(self.req('/missing')[0],404)
        self.assertEqual(self.req('/highlights?fight=%EF%BC%91')[0],400)
        self.assertEqual(self.req('/action','POST',raw=b'{')[0],400)
        self.assertEqual(self.req('/action','POST',raw=b' '*65537)[0],413)

if __name__=='__main__': unittest.main()
