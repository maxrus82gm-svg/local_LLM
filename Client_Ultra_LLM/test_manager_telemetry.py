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
                gpu=dict(state='live',sampled_at=99,value=[{'device_id':'d'}]),engine=dict(slots=rows)))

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


if __name__=='__main__':unittest.main()
