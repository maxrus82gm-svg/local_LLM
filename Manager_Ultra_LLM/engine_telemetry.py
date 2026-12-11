"""Versioned read-only projection of an authorized Manager snapshot."""
import math
import time
from typing import Protocol

from hardware_telemetry import cpu_source, gpu_source

SCHEMA = 'neuropolis.telemetry.v1'


def number(value):
    return value if type(value) in (float,int) and math.isfinite(value) and value >= 0 else None


class EngineAdapter(Protocol):
    def observe(self, snapshot: dict, grants: set, verified_cli: str | None) -> dict: ...


class ColibriAdapter:
    def observe(self, snapshot: dict, grants: set, verified_cli: str | None) -> dict:
        control = snapshot['control']
        authorized = grants.intersection(s['slot_id'] for s in control.get('slots', [])
                                         if s.get('authorized') is True)
        slots = []
        for row in snapshot['slots']:
            slot = row['slot_id']
            if slot not in authorized or row.get('availability') == 'denied':
                continue
            identity = row.get('instance_id')
            matches = [i for i in control.get('instances',[]) if i.get('slot_id') == slot
                       and i.get('released') is False]
            managed = matches[0] if len(matches)==1 and identity and matches[0].get('instance_id')==identity else {}
            ready = row.get('engine_state') == 'ready' and bool(identity)
            perf = row.get('live_performance') or {}
            perf = perf if ready and perf.get('instance_id')==identity else {}
            queue = row.get('scheduler') if ready else None
            memory = managed.get('memory') or {}
            age = number(memory.get('age_seconds'))
            if age is None or age>20:
                memory = {}
            state = 'unknown'
            if managed.get('state') in ('STARTING','STOPPING','ERROR'):
                state = managed['state'].lower()
            elif ready:
                state = 'generating' if perf else 'busy' if row.get('availability')=='busy' else 'ready'
            elif row.get('engine_state')=='not_running' and not matches:
                state = 'stopped'
            definition = next((s for s in control.get('slots',[]) if s.get('slot_id')==slot),{})
            slots.append(dict(slot_id=slot,selection='selected' if definition.get('model_key') else 'empty',
                capabilities=row.get('engine_capabilities',[]) if ready else [], instance_id=identity, state=state,
                model_id=managed.get('model_id') or (row['models'][0] if ready and len(row.get('models',[]))==1 else None), reported_models=row.get('models',[]) if ready else [],
                mode=managed.get('mode') if ready else None, context_tokens=row.get('context_tokens') if ready else None,
                scheduler=queue, memory_age_s=age if memory else None,
                gpu_nodes=memory.get('gpu_nodes',{}),
                memory_gib={key:number(memory.get(field)) for key,field in (
                    ('working_set','ram_gib'),('private_commit','private_commit_gib'),
                    ('dedicated_gpu','vram_gib'),('shared_gpu','vram_shared_gib'))},
                request={k:number(perf.get(k)) for k in ('current_tok_s','request_mean_tok_s',
                         'first_token_s','prompt_tokens','output_tokens')},
                error=managed.get('reason') if managed.get('state')=='ERROR' else None))
        return dict(adapter='colibri', verified_cli=verified_cli,
                    capabilities=['health','models','scheduler','bound_stream_metrics'],slots=slots)


def project(snapshot, client, config, adapter: EngineAdapter | None = None):
    grants=set(client['allowed_slots'])
    memory=snapshot.get("memory") or {}
    ram=None
    if memory.get('state')=='live':
        total,free=number(memory.get('total_gib')),number(memory.get('free_gib'))
        if total is not None and free is not None and free<=total:
            ram=dict(total_gib=total,available_gib=free,used_gib=round(total-free,2))
    cli=(config.get('desktop') or {}).get('verified_cli')
    cli=cli if isinstance(cli,str) and cli.startswith('colibri ') and len(cli)<=64 else None
    return dict(schema=SCHEMA,manager_id=snapshot['manager_id'],host=snapshot.get('host'),
                sampled_at=time.time(),snapshot_utc=snapshot['generated_at_utc'],ttl_s=30,
                cpu=cpu_source.snapshot() if grants else None,gpu=gpu_source.snapshot() if grants else None,
                ram=ram if grants else None,
                engine=(adapter or ColibriAdapter()).observe(snapshot,grants,cli if grants else None))
