"""Exercise the existing Client reader, with a separate limited grant in the test profile."""
import json
from pathlib import Path
import ssl
import sys
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'Client_Ultra_LLM'))
import live_client

root = Path(sys.argv[1]) / 'manager-core-v1'
cfg = json.loads((root / 'manager.json').read_text('utf8'))
token = sys.stdin.readline().strip()
assert token != (root / 'viewer.key').read_text('ascii')
endpoint = 'https://127.0.0.1:' + str(cfg['listen_port'])
(root / 'qa-client.key').write_text(token, 'ascii')
file = root / 'qa-client.json'
file.write_text(json.dumps({'managers': [dict(manager_id=cfg['manager_id'], client_id='qa-reader',
    endpoint=endpoint, ca_cert=cfg['cert_file'], token_file='qa-client.key')]}), 'utf8')
profile, = live_client.load_profiles(file)
result = live_client.fetch_one(profile)
assert result['status'] == 'online', result['error']
data = result['data']
assert data['display_name'] == sys.argv[2] and data['viewer_id'] == 'qa-reader'
assert data['memory']['state'] == 'live' and data['memory']['total_gib'] > 0
assert len(data['slots']) == 2 and any(m['metadata_detected'] for m in data['models'])
context = ssl.create_default_context(cafile=cfg['cert_file'])
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context))
for method, route, key, expected in [('GET', '/v1/snapshot', 'x'*48, 401), ('POST', '/v1/chat', token, 403)]:
    try:
        opener.open(urllib.request.Request(endpoint+route, method=method,
                    headers={'Authorization': 'Bearer '+key}), timeout=6)
    except urllib.error.HTTPError as error:
        assert error.code == expected, error.code
    else:
        raise AssertionError('unexpected access')
print(json.dumps(dict(client='online', slots=len(data['slots']), folders=len(data['models']),
                      ram_gib=data['memory']['total_gib'], wrong_token=401, chat_denied=403)))
