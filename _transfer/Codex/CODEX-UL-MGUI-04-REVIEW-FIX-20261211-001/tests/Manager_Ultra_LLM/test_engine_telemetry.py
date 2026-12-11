import threading
import time
import unittest
from unittest.mock import patch

from engine_telemetry import ColibriAdapter
from hardware_telemetry import Source, graphics


class TelemetryContract(unittest.TestCase):
    def test_slow_driver_does_not_block_cpu_or_duplicate_readers(self):
        started, release = threading.Event(),threading.Event()
        calls=[]
        def wait_driver():
            calls.append(1)
            started.set()
            release.wait(5)
            return [42]
        gpu, cpu = Source(wait_driver,'slow'),Source(lambda:0,'cpu')
        self.addCleanup(release.set)
        self.assertIsNone(gpu.snapshot()['value'])
        self.assertTrue(started.wait(1))
        for _ in range(20):self.assertIsNone(gpu.snapshot()['value'])
        self.assertEqual(len(calls),1)
        cpu.snapshot()
        for _ in range(50):
            s=cpu.snapshot()
            if s['state']=='live':break
            time.sleep(.005)
        self.assertEqual(s['value'],0)
        release.set()

    def test_stale_and_driver_failure_have_no_live_values(self):
        s=Source(lambda:1/0,'driver')
        s.snapshot()
        for _ in range(100):
            if s.snapshot()['state']=='unavailable':break
            time.sleep(.005)
        self.assertEqual(s.snapshot()['state'],'unavailable')
        with s.lock:
            s.data=99
            s.sample=time.monotonic()-60
            s.state='live'
        self.assertIsNone(s.snapshot()['value'])
        self.assertEqual(s.snapshot()['state'],'stale')

    def test_two_cards_same_name_keep_ids_and_unknowns(self):
        values=[('dedicated_used_bytes','luid_0x0_0x2_phys_0',0),
                ('shared_used_bytes','luid_0x0_0x1_phys_0',15)]
        with patch('hardware_telemetry.adapters',return_value=[(1,'GPU',100,20),(2,'GPU',200,30)]), \
             patch('hardware_telemetry.properties',side_effect=lambda n:((n,0,0),3)), \
             patch('hardware_telemetry.nvidia',return_value={(1,0,0):{'uuid':'GPU-A'},(2,0,0):{'uuid':'GPU-B'}}), \
             patch('hardware_telemetry.pdh_gauges',return_value=values):
            a,b=graphics()
        self.assertEqual([a['device_id'],b['device_id']],['GPU-A','GPU-B'])
        self.assertIsNone(a['dedicated_free_bytes'])
        self.assertEqual(a['shared_used_bytes'],15)
        self.assertEqual(b['dedicated_free_bytes'],200)

    def test_rf02_ambiguous_hardware_identity_invalidates_gpu_only(self):
        with patch('hardware_telemetry.adapters', return_value=[(1,'Twin',8,20),(2,'Twin',10,20)]), \
             patch('hardware_telemetry.properties', side_effect=lambda n: ((n,0,0),3)), \
             patch('hardware_telemetry.nvidia', return_value={(1,0,0):{'uuid':'same'},(2,0,0):{'uuid':'same'}}), \
             patch('hardware_telemetry.pdh_gauges', return_value=[]):
            self.assertIsNone(graphics())
        source = Source(lambda: None,'ambiguous GPU')
        source.collect(time.monotonic(),time.time())
        self.assertEqual(source.state,'unknown')

    def test_rf03_native_partial_nvml_stays_separate_from_wddm(self):
        counters = [('dedicated_used_bytes','luid_0x0_0x2_phys_0',6),
                    ('shared_used_bytes','luid_0x0_0x2_phys_0',3)]
        with patch('hardware_telemetry.adapters', return_value=[(2,'GPU',10,20)]), \
             patch('hardware_telemetry.properties', return_value=((2,0,0),3)), \
             patch('hardware_telemetry.nvidia', return_value={(2,0,0):{'uuid':'a','vram_total_bytes':8}}), \
             patch('hardware_telemetry.pdh_gauges', return_value=counters):
            gpu, = graphics()
        self.assertEqual([gpu['vram_'+k+'_bytes'] for k in ('total','used','free')],[8,None,None])
        self.assertEqual([gpu['dedicated_'+k+'_bytes'] for k in ('total','used','free')],[10,6,4])
        self.assertEqual(gpu['shared_used_bytes'],3)

    def test_zero_devices_and_indirect_display(self):
        with patch('hardware_telemetry.adapters',return_value=[(4,'remote',10,10)]), \
             patch('hardware_telemetry.properties',return_value=(None,834)), \
             patch('hardware_telemetry.nvidia',return_value={}),patch('hardware_telemetry.pdh_gauges',return_value=[]):
            self.assertEqual(graphics(),[])

    def test_instance_binding_grants_and_units(self):
        adapter=ColibriAdapter()
        row=dict(slot_id='mine',instance_id='new',engine_state='ready',availability='busy',
                 models=['m'],live_performance=dict(instance_id='old',prompt_tokens=24),scheduler=dict(active=1,queued=0))
        instance=dict(slot_id='mine',instance_id='old',released=False,state='READY',mode='cuda',model_id='m',
                      memory=dict(age_seconds=0,ram_gib=1,private_commit_gib=2))
        snapshot=dict(slots=[row,dict(slot_id='other',availability='denied')],
            control=dict(instances=[instance],slots=[dict(slot_id='mine',authorized=True),dict(slot_id='other',authorized=False)]))
        def get():return adapter.observe(snapshot,{'mine','other'},None)['slots']
        a,=get()
        self.assertEqual(a['state'],'busy')
        self.assertIsNone(a['request']['prompt_tokens'])
        self.assertIsNone(a['memory_gib']['working_set'])
        instance['instance_id']=row['live_performance']['instance_id']='new'
        b,=get()
        self.assertEqual((b['state'],b['request']['prompt_tokens']),('generating',24))
        self.assertEqual((b['memory_gib']['working_set'],b['memory_gib']['private_commit']),(1,2))
        instance['memory']['age_seconds']=21
        self.assertIsNone(get()[0]['memory_gib']['working_set'])
        self.assertEqual(adapter.observe(snapshot,set(),None)['slots'],[])


if __name__=='__main__':unittest.main()
