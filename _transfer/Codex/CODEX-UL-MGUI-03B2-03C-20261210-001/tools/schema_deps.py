"""Unpack test-only wheels into scratch. No installation or changes to host Python."""
import hashlib, json, pathlib, sys, urllib.request, zipfile, io
out=pathlib.Path(sys.argv[1])
out.mkdir()
for name,version in [('jsonschema','4.25.1'),('attrs','25.3.0'),('jsonschema-specifications','2025.9.1'),
                     ('referencing','0.36.2'),('rpds-py','0.27.1'),('typing-extensions','4.15.0')]:
    with urllib.request.urlopen(f'https://pypi.org/pypi/{name}/{version}/json',timeout=15) as r:
        release=json.load(r)
    wheel=next(x for x in release['urls'] if x['filename'].endswith(('py3-none-any.whl','cp312-cp312-win_amd64.whl')))
    with urllib.request.urlopen(wheel['url'],timeout=30) as r:
        data=r.read()
    sha=hashlib.sha256(data).hexdigest()
    if sha!=wheel['digests']['sha256']:raise ValueError('digest')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for item in archive.namelist():
            if not (out/item).resolve().is_relative_to(out.resolve()):raise ValueError('unsafe path')
        archive.extractall(out)
    print(wheel['filename'],sha)
