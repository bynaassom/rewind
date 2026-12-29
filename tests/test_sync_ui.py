import os, sys, types, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'engine'))
import console

class SyncUITests(unittest.TestCase):
    def setUp(self):
        self.old = console.buffer.current
        console.buffer.current = 'key-current'
    def tearDown(self): console.buffer.current = self.old
    def diagnose(self, report, key='key-current'):
        fake = types.ModuleType('calibration'); fake.diagnose = lambda _buffer: report
        previous = sys.modules.get('calibration'); sys.modules['calibration'] = fake
        try: return console.action(None, 'diagnose_sync', {'key':key})['sync_diagnosis']
        finally:
            if previous is None: sys.modules.pop('calibration', None)
            else: sys.modules['calibration'] = previous
    def test_multicamera_action_exact_types(self):
        p=self.diagnose({'ok':True,'offsets':[0,-2],'offsets_ms':[0,-80],'polarity':'rise','confidence':'high','min_peak':70,'max_spread_ms':80,'message':'ok','cameras':[{'camera':'A','ok':True,'frame':20,'peak':70,'polarity':'rise','error':None},{'camera':'B','ok':True,'frame':18,'peak':80,'polarity':'rise','error':None}]})
        self.assertEqual(p['offsets'],[0,-2]); self.assertTrue(all(type(x) is float for x in p['offsets_ms']))
        self.assertIs(type(p['min_peak']),float); self.assertIs(type(p['cameras'][0]['ok']),bool)
    def test_isolated_camera_failure(self):
        p=self.diagnose({'ok':False,'offsets':None,'offsets_ms':None,'polarity':None,'min_peak':0,'max_spread_ms':None,'message':'falha B','cameras':[{'camera':'A','ok':True,'frame':1,'peak':31,'polarity':'rise','error':None},{'camera':'B','ok':False,'frame':None,'peak':None,'polarity':None,'error':'segmento'}]})
        self.assertEqual(p['cameras'][1]['error'],'segmento'); self.assertIsNone(p['offsets_ms'])
    def test_capture_changed(self):
        with self.assertRaisesRegex(ValueError,'Captura mudou'): console.action(None,'diagnose_sync',{'key':'different'})
if __name__=='__main__': unittest.main()
