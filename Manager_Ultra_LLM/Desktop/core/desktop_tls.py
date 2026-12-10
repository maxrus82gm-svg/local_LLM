"""Profile-local TLS. No machine certificate store, shell input or global trust changes."""
import base64
import hashlib
import os
from pathlib import Path
import secrets
import ssl
import subprocess

from setup_preflight import local_path, checked_stat, Rejected

# Windows PowerShell 5.1 / .NET Framework 4.8. Ephemeral CNG key, no PFX or
# registry installation. The pipe carries base64 DER only to the private worker.
_ISSUE = r"""
$ErrorActionPreference='Stop'
$ip=[Net.IPAddress]::Parse([Console]::ReadLine())
$key=[Security.Cryptography.ECDsaCng]::new(256)
try {
  $req=[Security.Cryptography.X509Certificates.CertificateRequest]::new(
      'CN=Neuropolis Manager',$key,[Security.Cryptography.HashAlgorithmName]::SHA256)
  $san=[Security.Cryptography.X509Certificates.SubjectAlternativeNameBuilder]::new()
  $san.AddIpAddress($ip)
  $req.CertificateExtensions.Add($san.Build())
  $req.CertificateExtensions.Add([Security.Cryptography.X509Certificates.X509BasicConstraintsExtension]::new($false,$false,0,$true))
  $req.CertificateExtensions.Add([Security.Cryptography.X509Certificates.X509KeyUsageExtension]::new('DigitalSignature',$true))
  $oids=[Security.Cryptography.OidCollection]::new()
  $null=$oids.Add([Security.Cryptography.Oid]::new('1.3.6.1.5.5.7.3.1'))
  $req.CertificateExtensions.Add([Security.Cryptography.X509Certificates.X509EnhancedKeyUsageExtension]::new($oids,$false))
  $now=[DateTimeOffset]::UtcNow
  $cert=$req.CreateSelfSigned($now.AddMinutes(-5),$now.AddDays(365))
  [Console]::WriteLine([Convert]::ToBase64String($cert.RawData))
  [Console]::WriteLine([Convert]::ToBase64String($key.Key.Export([Security.Cryptography.CngKeyBlobFormat]::Pkcs8PrivateBlob)))
} finally { $key.Dispose() }
"""


def issue(profile, host):
    shell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    proc = subprocess.run([shell, '-NoProfile', '-NonInteractive', '-EncodedCommand',
                           base64.b64encode(_ISSUE.encode('utf-16le')).decode()],
                          input=(host + '\n').encode('ascii'), capture_output=True,
                          timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
    if proc.returncode:
        raise Rejected('certificate_creation_failed')
    cert, key = [base64.b64decode(x, validate=True) for x in proc.stdout.splitlines()]
    stem = 'tls-' + secrets.token_hex(12)
    cert_path = profile.write(stem + '.pem', ssl.DER_cert_to_PEM_cert(cert).encode())
    key_path = profile.write(stem + '.key', b'-----BEGIN PRIVATE KEY-----\n' +
                             base64.encodebytes(key) + b'-----END PRIVATE KEY-----\n')
    return str(cert_path), str(key_path)


def leaf(path):
    path = local_path(path)
    if checked_stat(path, False).st_size > 1024 * 1024:
        raise Rejected('invalid_tls')
    data = path.read_text('ascii').split('-----END CERTIFICATE-----', 1)
    if len(data) != 2:
        raise Rejected('invalid_tls')
    der = ssl.PEM_cert_to_DER_cert(data[0].strip() + '\n-----END CERTIFICATE-----')
    return ssl.DER_cert_to_PEM_cert(der)


def verify(config):
    """Do the actual handshake in memory, including SAN, dates and key match."""
    try:
        pem = leaf(config['cert_file'])
        key = local_path(config['key_file'])
        checked_stat(key, False)
        server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        server.load_cert_chain(config['cert_file'], key, password=lambda: b'')
        client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        client.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
        client.load_verify_locations(cadata=pem)
        a, b = ssl.MemoryBIO(), ssl.MemoryBIO()
        peer = client.wrap_bio(a, b, server_hostname=config['bind_host'])
        local = server.wrap_bio(b, a, server_side=True)
        for _ in range(12):
            for side in (peer, local):
                try:
                    side.do_handshake()
                except ssl.SSLWantReadError:
                    pass
            if peer.version() and local.version():
                return dict(expires=peer.getpeercert()['notAfter'],
                            fingerprint=hashlib.sha256(peer.getpeercert(True)).hexdigest())
    except (ValueError, KeyError, OSError):
        pass
    raise Rejected('invalid_tls')
