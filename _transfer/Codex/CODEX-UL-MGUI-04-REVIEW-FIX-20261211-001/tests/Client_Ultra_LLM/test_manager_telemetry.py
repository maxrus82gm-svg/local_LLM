import unittest

from live_client import read_telemetry


class ManagerTelemetryCompatibility(unittest.TestCase):
    def test_old_manager_future_schema_and_expiry(self):
        self.assertIsNone(read_telemetry({},100))
        p=self.payload()
        for k,v in [('manager_id','other'),('schema','v9'),('sampled_at',60),('sampled_at',130),('snapshot_utc','other')]:
            q=dict(p,telemetry={**p['telemetry'],k:v})
            self.assertIsNone(read_telemetry(q,100))
        self.assertIsNone(read_telemetry(p,120)['gpu']['value'])

    def payload(self):
        rows=[dict(slot_id='s',instance_id='i'),dict(slot_id='x',instance_id='j')]
        return dict(manager_id='m',generated_at_utc='stamp',slots=rows,control=dict(slots=[dict(slot_id='s',authorized=True)]),
            telemetry=dict(manager_id='m',schema='neuropolis.telemetry.v1',snapshot_utc='stamp',sampled_at=100,
                gpu=dict(state='live',sampled_at=99,value=[{'device_id':'d','name':'Twin'}]),engine=dict(slots=rows)))

    def test_scoped_device_and_instance_identity(self):
        a,b=self.payload(),self.payload()
        b['manager_id']=b['telemetry']['manager_id']='b'
        for p in (a,b):
            v=read_telemetry(p,100)
            self.assertEqual(v['manager_id'],p['manager_id'])
            self.assertEqual(v['gpu']['value'][0]['device_id'],'d')
            self.assertEqual(v['engine']['slots'],[dict(slot_id='s',instance_id='i')])
        b['slots']=[dict(slot_id='s',instance_id='replacement')]
        self.assertEqual(read_telemetry(b,100)['engine']['slots'],[])


    def gpu(self, values, manager='m', **source):
        p = self.payload()
        p['manager_id'] = p['telemetry']['manager_id'] = manager
        p['telemetry']['gpu'].update(value=values, **source)
        return read_telemetry(p, 100)['gpu']

    def test_rf01_malformed_gpu_does_not_break_snapshot(self):
        valid = dict(device_id='d', name='Twin')
        for bad in (None, 'gpu', 1, [], {}, dict(device_id='id'), dict(name='GPU'),
                    dict(valid, device_id=' '), dict(valid, name='')):
            for rows in ([valid, bad], [bad, valid]):
                with self.subTest(bad=bad, first=rows[0] is bad):
                    gpu = self.gpu(rows)
                    self.assertEqual((gpu['state'], gpu['value']), ('unknown', None))
        self.assertEqual(self.gpu({})['state'], 'unknown')
        self.assertEqual(self.gpu([])['value'], [])

    def test_rf01_sensor_states_and_invalid_metrics(self):
        for state in ('unknown', 'unavailable', 'stale'):
            gpu = self.gpu([], state=state)
            self.assertEqual((gpu['state'], gpu['value']), (state, None))
        self.assertEqual(self.gpu([], sampled_at=84)['state'], 'stale')
        self.assertEqual(self.gpu([], sampled_at=None)['state'], 'unknown')
        gpu, = self.gpu([dict(device_id='d', name='Twin', utilization_pct=101,
                              temperature_c='5', dedicated_used_bytes=-1, shared_used_bytes=float('inf'))])['value']
        for field in ('utilization_pct','temperature_c','dedicated_used_bytes','shared_used_bytes'):
            self.assertIsNone(gpu[field], field)

    def test_rf02_device_ids_are_scoped_by_manager(self):
        a = dict(device_id='a', name='Twin')
        b = dict(device_id='b', name='Twin')
        for manager in ('first','second'):
            self.assertEqual([x['device_id'] for x in self.gpu([a,b],manager)['value']], ['a','b'])
            for dup in (a,dict(a,name='Other',dedicated_total_bytes=10)):
                for rows in ([a,dup],[dup,a]):
                    with self.subTest(manager=manager, rows=rows):
                        gpu = self.gpu(rows,manager)
                        self.assertEqual((gpu['state'],gpu['value']), ('unknown',None))

    def test_rf03_source_coherent_memory_selection(self):
        nv = dict(vram_total_bytes=8, vram_used_bytes=2, vram_free_bytes=6)
        wd = dict(dedicated_total_bytes=10, dedicated_used_bytes=6, dedicated_free_bytes=4, shared_used_bytes=3)
        def selected(**fields):
            gpu, = self.gpu([dict(device_id='id',name='GPU',**fields)])['value']
            return gpu['memory_source']
        self.assertEqual(selected(**nv, **wd), 'NVML')
        self.assertEqual(selected(**wd), 'WDDM')
        for bad in (None,-1,True,'2',float('inf'),float('nan'),9,2.5,10**400):
            self.assertEqual(selected(**dict(nv,vram_used_bytes=bad),**wd),'WDDM')
        self.assertEqual(selected(**dict(nv,vram_free_bytes=9),**wd),'WDDM')
        self.assertEqual(selected(**dict(nv,vram_used_bytes=7),**wd),'WDDM')
        self.assertEqual(selected(vram_total_bytes=8,dedicated_used_bytes=6),'unknown')
        self.assertEqual(selected(**dict(nv,vram_used_bytes=0,vram_free_bytes=8)),'NVML')


if __name__=='__main__':unittest.main()
