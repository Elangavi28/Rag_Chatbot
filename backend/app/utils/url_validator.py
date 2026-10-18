import re
import socket
import ipaddress
from urllib.parse import urlparse
from fastapi import HTTPException, status


def validate_and_sanitize_url(raw_url: str) -> str:
    """
    Validates a URL for format and security (prevents SSRF attacks against localhost,
    private IPs, link-local, loopback, and cloud metadata services like 169.254.169.254).
    Returns the normalized URL string.
    """
    if not raw_url or not isinstance(raw_url, str):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A non-empty URL string must be provided.",
        )

    clean_url = raw_url.strip()
    # Normalize scheme if omitted
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", clean_url):
        clean_url = "https://" + clean_url

    try:
        parsed = urlparse(clean_url)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Malformed URL: {str(e)}",
        )

    if parsed.scheme.lower() not in ["http", "https"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported URL protocol '{parsed.scheme}'. Only 'http' and 'https' are permitted.",
        )

    hostname = parsed.hostname
    if not hostname:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid URL: Missing hostname.",
        )

    hostname_lower = hostname.lower()

    # Block common local hostnames
    blocked_hosts = {
        "localhost",
        "127.0.0.1",
        "::1",
        "0.0.0.0",
        "metadata.google.internal",
        "169.254.169.254",
        "instance-data",
    }
    if hostname_lower in blocked_hosts or hostname_lower.endswith(".local") or hostname_lower.endswith(".internal"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Access to private or local network resource '{hostname}' is forbidden.",
        )

    # DNS Resolution check to prevent DNS rebinding / SSRF to private IP ranges
    try:
        # Resolve hostname to IP addresses
        ip_addresses = socket.getaddrinfo(hostname, None)
        for family, socktype, proto, canonname, sockaddr in ip_addresses:
            ip_str = sockaddr[0]
            ip_obj = ipaddress.ip_address(ip_str)
            if (
                ip_obj.is_private
                or ip_obj.is_loopback
                or ip_obj.is_link_local
                or ip_obj.is_reserved
                or ip_obj.is_multicast
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"URL resolves to a restricted private or internal IP address ({ip_str}).",
                )
    except socket.gaierror:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not resolve domain name: '{hostname}'. Please ensure the URL is valid and accessible.",
        )

    return clean_url
