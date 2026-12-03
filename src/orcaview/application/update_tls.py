"""Use the target desktop's trusted certificates for HTTPS requests."""

from functools import lru_cache
import os
from pathlib import Path
import ssl
import subprocess
import sys


@lru_cache(maxsize=1)
def _apple_roots():
    keychain = "/System/Library/Keychains/SystemRootCertificates.keychain"
    try:
        return subprocess.check_output(["/usr/bin/security", "find-certificate", "-a", "-p", keychain],
                                       stderr=subprocess.DEVNULL, timeout=5).decode("ascii")
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return ""


def tls_context() -> ssl.SSLContext:
    # Relocatable Python builds can retain the build machine's OpenSSL paths.
    # Supplement the default trust store instead of replacing its certificates.
    context = ssl.create_default_context()
    if os.environ.get("SSL_CERT_FILE") or os.environ.get("SSL_CERT_DIR"):
        return context
    if sys.platform == "darwin":
        roots = _apple_roots()
        if roots:
            context.load_verify_locations(cadata=roots)
        candidates = ("/etc/ssl/cert.pem",)
    elif sys.platform.startswith("linux"):
        candidates = ("/etc/ssl/certs/ca-certificates.crt",
                      "/etc/pki/tls/certs/ca-bundle.crt",
                      "/etc/ssl/ca-bundle.pem", "/etc/ssl/cert.pem")
    else:
        candidates = ()
    for bundle in candidates:
        if Path(bundle).is_file():
            context.load_verify_locations(cafile=bundle)
            break
    return context
