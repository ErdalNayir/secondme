"""TLS trust for outgoing HTTPS (model providers, embeddings, connectors, web).

Python's HTTP clients trust only the bundled `certifi` list by default, so servers signed by a
company / private CA (HPE PCAI "AIE Root CA", Active Directory CS, ...) fail even when Windows,
macOS or Linux already trust that CA. SecondMe instead uses:

  system    the operating system's certificate store (truststore) — the default
  custom    a certificate you pin: the server's own certificate or your CA (PEM)
  insecure  no verification (last resort; traffic can be intercepted)
"""

from __future__ import annotations

import hashlib
import socket
import ssl
from functools import lru_cache
from urllib.parse import urlparse

import httpx

TLS_MODES = ("system", "custom", "insecure")


@lru_cache(maxsize=1)
def system_context() -> ssl.SSLContext:
    """The OS trust store (falls back to Python's defaults if truststore is unavailable)."""
    try:
        import truststore

        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:  # pragma: no cover - truststore missing / unsupported platform
        return ssl.create_default_context()


def custom_context(ca_pem: str) -> ssl.SSLContext:
    """Trust exactly these certificates. A pinned server (leaf) certificate works too:
    VERIFY_X509_PARTIAL_CHAIN lets a trusted non-root certificate end the chain."""
    context = ssl.create_default_context(cadata=ca_pem)
    context.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
    return context


def verify_for(tls: dict | None) -> ssl.SSLContext | bool:
    """What to pass as httpx `verify=` for a provider's TLS settings."""
    mode = (tls or {}).get("mode") or "system"
    if mode == "insecure":
        return False
    if mode == "custom" and (tls or {}).get("ca_pem", "").strip():
        return custom_context(tls["ca_pem"])
    return system_context()


def async_client(tls: dict | None = None, timeout: float = 600.0) -> httpx.AsyncClient:
    return httpx.AsyncClient(verify=verify_for(tls), timeout=timeout)


def describe_pem(pem: str) -> dict:
    """Subject, issuer, expiry and SHA-256 fingerprint of the first certificate in a PEM."""
    import warnings

    from cryptography import x509

    with warnings.catch_warnings():  # some private CAs have non-RFC serial numbers
        warnings.simplefilter("ignore")
        cert = x509.load_pem_x509_certificate(pem.encode())
    der = cert.public_bytes(_der_encoding())
    return {"subject": cert.subject.rfc4514_string(), "issuer": cert.issuer.rfc4514_string(),
            "not_after": cert.not_valid_after_utc.isoformat(), "self_signed": cert.subject == cert.issuer,
            "sha256": _fingerprint(der)}


def fetch_certificate(url: str, timeout: float = 10.0) -> dict:
    """Read the certificate a server presents (without trusting it) so a person can check and pin it."""
    parsed = urlparse(url if "://" in url else f"https://{url}")
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Enter the provider's https:// URL")
    host, port = parsed.hostname, parsed.port or 443
    insecure = ssl.create_default_context()
    insecure.check_hostname, insecure.verify_mode = False, ssl.CERT_NONE
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock, \
                insecure.wrap_socket(sock, server_hostname=host) as tls_sock:
            der = tls_sock.getpeercert(binary_form=True)
    except OSError as exc:
        raise ValueError(f"Could not reach {host}:{port} — {exc}") from exc
    pem = ssl.DER_cert_to_PEM_cert(der)
    info = describe_pem(pem)
    info.update({"pem": pem, "host": host, "port": port, "trusted_by_system": _trusted(host, port, timeout),
                 "issuer_ca": None if info["self_signed"] else find_issuer_ca(pem)})
    return info


def find_issuer_ca(leaf_pem: str) -> dict | None:
    """The CA that issued a certificate, if it sits in this computer's certificate stores (Windows:
    Trusted Root + Intermediate). Pinning the CA beats pinning the server certificate: it outlives
    renewals and covers every service that CA signs (e.g. all HPE PCAI endpoints)."""
    if not hasattr(ssl, "enum_certificates"):  # Windows only; elsewhere paste the CA PEM
        return None
    import warnings

    from cryptography import x509

    issuer = x509.load_pem_x509_certificate(leaf_pem.encode()).issuer
    with warnings.catch_warnings():  # some private CAs have non-RFC serial numbers
        warnings.simplefilter("ignore")
        for store in ("ROOT", "CA"):
            for der, encoding, _trust in ssl.enum_certificates(store):
                if encoding != "x509_asn":
                    continue
                try:
                    cert = x509.load_der_x509_certificate(der)
                except ValueError:
                    continue
                if cert.subject == issuer:
                    pem = ssl.DER_cert_to_PEM_cert(der)
                    return {**describe_pem(pem), "pem": pem, "store": "Trusted Root" if store == "ROOT" else "Intermediate"}
    return None


def is_certificate_error(exc: BaseException) -> bool:
    """True when an exception (or anything it wraps) is a TLS verification failure."""
    seen = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        if isinstance(exc, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY_FAILED" in str(exc):
            return True
        exc = exc.__cause__ or exc.__context__
    return False


def _trusted(host: str, port: int, timeout: float) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock, \
                system_context().wrap_socket(sock, server_hostname=host):
            return True
    except (OSError, ssl.SSLError):
        return False


def _der_encoding():
    from cryptography.hazmat.primitives.serialization import Encoding

    return Encoding.DER


def _fingerprint(der: bytes) -> str:
    digest = hashlib.sha256(der).hexdigest().upper()
    return ":".join(digest[i:i + 2] for i in range(0, len(digest), 2))


class CertificateInspector:
    """ICertificateInspector adapter."""

    async def fetch(self, url: str) -> dict:
        import asyncio

        return await asyncio.to_thread(fetch_certificate, url)
