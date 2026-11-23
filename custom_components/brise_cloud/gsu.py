"""Discover BRISE SPU HTTPS endpoint using the protocol in Android BRISE 2.28.5.

APK evidence:
- AndroidManifest.xml meta-data com.asi.APP_KEY references R.string.app_key.
- com.axn.android.common.e.V: /gsu/app/server/rsu/v3/<type>/<login>?appKey=...
  and /gsu/app/server/v3?appKey=...
- com.axn.android.common.q$f: account-specific reply data.fqdn, data.httpsPort
- com.axn.android.common.q$b: site list data.suggestedRsu.fqdn/httpsPort

No passwords or session tokens go to GSU. Response handling is conservative:
never send BRISE credentials to an unknown/discovered non-Aether server.
"""
from __future__ import annotations

import asyncio
import json
from urllib.parse import quote, urlsplit

import aiohttp

GSU_ORIGIN = "https://gsu.aethersi.com"
# This is a public app identifier embedded in the distributed Android APK.
APP_KEY = "67vsR89I7715m4n2C47RJaFQF4696kea"
GSU_RESPONSE_LIMIT = 128 * 1024


class BriseDiscoveryError(Exception):
    """Discovery error with no account ID or passwords in the message."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _spu_url(node: object) -> str:
    """Safely read a GSU site object; no blind redirects or HTTP logins."""
    if not isinstance(node, dict):
        raise BriseDiscoveryError("gsu_invalid_reply")
    host = node.get("fqdn")
    if not isinstance(host, str) or not host.strip():
        raise BriseDiscoveryError("gsu_invalid_reply")
    host = host.strip().rstrip("/")
    # The Android app receives a hostname; reject unexpected URL/path syntax.
    if host.startswith("https://"):
        parts = urlsplit(host)
        if parts.username or parts.password or parts.query or parts.fragment or parts.path not in ("", "/"):
            raise BriseDiscoveryError("gsu_untrusted_host")
        host = parts.hostname or ""
    if any(x in host for x in ("/", "\\", "@", "?", "#", ":", " ")):
        raise BriseDiscoveryError("gsu_untrusted_host")
    # Explicitly restrict the authenticated login target to the vendor's domain.
    # Do not transfer the password to arbitrary hostnames returned by GSU.
    if not (host.lower() == "aethersi.com" or host.lower().endswith(".aethersi.com")):
        raise BriseDiscoveryError("gsu_untrusted_host")
    raw_port = node.get("httpsPort", 443)
    try:
        port = int(raw_port)
    except (ValueError, TypeError):
        raise BriseDiscoveryError("gsu_no_https") from None
    if not 1 <= port <= 65535:
        raise BriseDiscoveryError("gsu_no_https")
    return f"https://{host.lower()}{'' if port == 443 else ':' + str(port)}"


def parse_gsu_reply(payload: object, *, site_list: bool) -> str:
    """Parse the two JSON formats found in the APK."""
    if not isinstance(payload, dict):
        raise BriseDiscoveryError("gsu_invalid_reply")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise BriseDiscoveryError("gsu_invalid_reply")
    if site_list:
        suggested = data.get("suggestedRsu")
        if isinstance(suggested, dict):
            data = suggested
        else:
            # No heuristic selection among multiple regions: avoid credentials
            # being sent to an incorrect site. Only a unique site is safe.
            servers = data.get("rsu", [])
            if not isinstance(servers, list) or len(servers) != 1:
                raise BriseDiscoveryError("gsu_no_suggestion")
            data = servers[0]
    return _spu_url(data)


async def _gsu_get(session: aiohttp.ClientSession, url: str) -> dict:
    try:
        async with session.get(
            url,
            allow_redirects=False,
            timeout=aiohttp.ClientTimeout(total=15),
            headers={"Accept": "application/json"},
        ) as response:
            if response.status != 200:
                raise BriseDiscoveryError("gsu_unavailable")
            body = await response.content.read(GSU_RESPONSE_LIMIT + 1)
            if len(body) > GSU_RESPONSE_LIMIT:
                raise BriseDiscoveryError("gsu_invalid_reply")
    except (aiohttp.ClientError, asyncio.TimeoutError) as err:
        raise BriseDiscoveryError("gsu_unavailable") from err
    try:
        value = json.loads(body)
    except (ValueError, UnicodeError) as err:
        raise BriseDiscoveryError("gsu_invalid_reply") from err
    if not isinstance(value, dict):
        raise BriseDiscoveryError("gsu_invalid_reply")
    return value


async def discover_spu_info(session: aiohttp.ClientSession, account_id: str) -> tuple[str, str]:
    """Return SPU URL and whether discovery is account-specific or fallback."""
    """Get the account-specific site, otherwise GSU's suggested site.

    authType=0 is the candidate for ordinary login inferred from the Android
    login flow. The live account endpoint has not been verified; the site-list
    request is a fallback, not a guarantee that it is the account's actual site.
    """
    login_name = quote(account_id.strip(), safe="")
    if not login_name:
        raise BriseDiscoveryError("gsu_invalid_reply")
    site_url = f"{GSU_ORIGIN}/gsu/app/server/rsu/v3/0/{login_name}?appKey={APP_KEY}"
    try:
        return parse_gsu_reply(await _gsu_get(session, site_url), site_list=False), "account"
    except BriseDiscoveryError as err:
        if err.code == "gsu_untrusted_host":
            raise
        # The APK has another endpoint to discover the suggested regional site.
        # This fallback does not include the username.
    list_url = f"{GSU_ORIGIN}/gsu/app/server/v3?appKey={APP_KEY}"
    return parse_gsu_reply(await _gsu_get(session, list_url), site_list=True), "fallback"


async def discover_spu(session: aiohttp.ClientSession, account_id: str) -> str:
    """Compatibility wrapper returning just the SPU address."""
    address, _source = await discover_spu_info(session, account_id)
    return address
