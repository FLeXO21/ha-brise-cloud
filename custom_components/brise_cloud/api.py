"""BRISE cloud protocol with a single, reusable authenticated account session.

The wire format is based on the user's successful Android 2.28.5 TLS capture.
Credentials are deliberately not logged: the vendor sends them in HTTPS query
parameters. Multiple device wrappers MUST share one BriseClient per account.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any
from urllib.parse import quote, urlsplit

import aiohttp
from yarl import URL

from .const import DEFAULT_APP_ID, C200_IID, C200_VID, MODE_COMMANDS
from .filter_life import filter_reset_parameters

# BRISE Android 2.28.5 AdvancedSettingActivity.initData() and Q().
C200_SETTING_COMMANDS = {"beep": "F17201", "led": "F17501"}


class BriseError(Exception):
    """Error with no secrets in its message."""


class BriseAuthError(BriseError):
    """The account/session was refused by BRISE."""


def validate_base_url(url: str) -> str:
    url = url.strip().rstrip("/")
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https" or not parsed.hostname
        or parsed.username is not None or parsed.password is not None
        or parsed.query or parsed.fragment or parsed.path not in ("", "/")
        or not (parsed.hostname == "aethersi.com" or parsed.hostname.endswith(".aethersi.com"))
    ):
        raise ValueError("Ongeldige BRISE HTTPS-server")
    return url


def android_query_parameters(params: dict[str, Any]) -> str:
    """Keep Android Uri.Builder encoding and insertion order."""
    safe = "_-!.~'()*"
    return "&".join(
        f"{quote(str(key), safe=safe)}={quote('null' if value is None else str(value), safe=safe)}"
        for key, value in params.items()
    )


class BriseClient:
    """Own one BRISE login token, one UUID and one request sequence per account."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        *,
        base_url: str,
        account_id: str,
        password: str,
        device_key: str = "",
        device_id: str = "",
        app_id: str = DEFAULT_APP_ID,
        oauth_type: str | None = None,
        oauth_token: str = "",
        vpc: str = "BRS",
        force_login: bool = True,
        client_token: str = "",
        language: str = "en",
        time_zone: str = "UTC",
    ) -> None:
        self._session = session
        self.base_url = validate_base_url(base_url)
        self.account_id = account_id
        self.password = password
        self.device_key = device_key
        self.device_id = device_id
        self.command_device_id: str | None = None
        self.app_id = app_id
        self.oauth_type = oauth_type
        self.oauth_token = oauth_token
        self.vpc = vpc
        self.force_login = force_login
        self.client_token = client_token
        self.language = language
        self.time_zone = time_zone
        self.access_token: str | None = None
        self._login_lock = asyncio.Lock()
        self._task_id = 0

    async def _request(self, method: str, path: str, params: dict[str, Any]) -> dict:
        encoded = android_query_parameters(params)
        url = URL(self.base_url + path + ("?" + encoded if encoded else ""), encoded=True)
        post = method.upper() == "POST"
        # Android allows more time for commands with server-side processing.
        handled_command = path == "/spu2/ws/app/machine/command" and params.get("handle") == "1"
        timeout = 60 if handled_command else 20
        headers = {
            "User-Agent": "Dalvik/2.1.0 (Linux; U; Android)",
            "Accept-Encoding": "gzip",
            "Connection": "Keep-Alive",
        }
        if post:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        try:
            async with self._session.request(
                method, url, allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=timeout),
                skip_auto_headers={"Accept"}, headers=headers,
                **({"data": b""} if post else {}),
            ) as rsp:
                if rsp.status in (301, 302, 303, 307, 308):
                    raise BriseError("BRISE-cloud probeert om te leiden")
                if rsp.status in (401, 403):
                    raise BriseAuthError(f"BRISE-toegang geweigerd (HTTP {rsp.status})")
                if rsp.status != 200:
                    raw_error = await rsp.content.read(4097)
                    detail = ""
                    if len(raw_error) <= 4096:
                        try:
                            obj = json.loads(raw_error)
                            code = str(obj.get("status", "")) if isinstance(obj, dict) else ""
                            if code and len(code) <= 32 and all(c.isalnum() or c in "._-" for c in code):
                                detail = f" (BRISE-status {code})"
                        except (ValueError, UnicodeError):
                            pass
                    raise BriseError(f"BRISE-server geeft HTTP {rsp.status}{detail}")
                body = await rsp.content.read(256 * 1024 + 1)
                if len(body) > 256 * 1024:
                    raise BriseError("BRISE-serverantwoord is te groot")
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise BriseError("Kan BRISE-cloud niet bereiken") from None
        try:
            result = json.loads(body)
        except (UnicodeError, ValueError) as err:
            raise BriseError("Ongeldig BRISE-serverantwoord") from err
        if not isinstance(result, dict):
            raise BriseError("Onbekende BRISE-serverstructuur")
        status = result.get("status")
        if status is not None and str(status) != "000.000":
            if str(status) in ("100.002", "100.005"):
                raise BriseAuthError(f"BRISE-sessie ongeldig ({status})")
            raise BriseError(f"BRISE weigert aanvraag (status {str(status)[:32]})")
        return result

    async def login(self, *, rejected_token: str | None = None, force: bool = False) -> None:
        """Authenticate only once, even when three devices poll concurrently.

        If a request rejects a token, re-login only if the rejected token is
        still active; another coroutine may have refreshed it already.
        """
        async with self._login_lock:
            if self.access_token is not None and not force:
                if rejected_token is None or self.access_token != rejected_token:
                    return
            params = {
                "accountId": self.account_id,
                "password": self.password,
                "forceLogin": "1" if self.force_login else "0",
                "vpc": self.vpc,
                "timeZone": self.time_zone,
                "language": self.language,
                "version": "1",
                "email": "",
                "appOs": "android",
                "deviceToken": self.client_token,
            }
            if self.oauth_type is not None:
                params["appId"] = self.app_id
                params["oauthType"] = self.oauth_type
                if self.oauth_token:
                    params["token"] = self.oauth_token
            result = await self._request("POST", "/spu2/ws/app/auth/login", params)
            token = result.get("accessToken")
            if not isinstance(token, str) or not token:
                raise BriseAuthError("Loginantwoord bevat geen accessToken")
            self.access_token = token

    async def _authenticated_request(
        self, method: str, path: str, parameters: dict[str, Any],
        *, token_at: int | None = None,
    ) -> dict:
        await self.login()

        def with_token(token: str) -> dict[str, Any]:
            items = list(parameters.items())
            items.insert(len(items) if token_at is None else token_at, ("accessToken", token))
            return dict(items)

        used = self.access_token
        assert used is not None
        try:
            return await self._request(method, path, with_token(used))
        except BriseAuthError:
            await self.login(rejected_token=used)
            refreshed = self.access_token
            assert refreshed is not None
            return await self._request(method, path, with_token(refreshed))

    async def get_devices(self) -> list[dict[str, str]]:
        response = await self._authenticated_request(
            "GET", "/spu2/ws/app/device/get_list", {"includeSubDomains": "1"}
        )
        data = response.get("data")
        if not isinstance(data, list):
            raise BriseError("Apparaatlijst heeft onbekend formaat")
        devices = []
        for item in data:
            if not isinstance(item, dict):
                continue
            record_id = str(item.get("id") or "").strip()
            device_key = str(item.get("deviceKey") or "").strip()
            if not record_id or not device_key:
                continue
            devices.append({
                "id": record_id,
                "deviceId": str(item.get("deviceId") or ""),
                "deviceKey": device_key,
                "modelName": str(item.get("modelName") or ""),
                "nickName": str(item.get("nickName") or ""),
                "productClass": str(item.get("productClass") or ""),
            })
        return devices

    def _next_task_id(self) -> int:
        self._task_id = (self._task_id + 1) % 256
        return self._task_id

    async def get_detail_status(self, device_key: str | None = None) -> dict:
        key = device_key if device_key is not None else self.device_key
        task_id = self._next_task_id()
        return await self._authenticated_request(
            "GET", "/spu2/ws/app/device/get_detail_status",
            {
                "healthData": "1", "deviceKey": key, "cmdRep": "1",
                "deviceInfo": "1", "taskID": str(task_id),
            }, token_at=2,
        )

    async def set_mode(
        self, mode: str, *, reported_vid: str | None = None,
        command_device_id: str | None = None,
    ) -> dict:
        if mode not in MODE_COMMANDS:
            raise ValueError("Onbekende C200-modus")
        if reported_vid != C200_VID:
            raise BriseError("C200-protocol niet bevestigd door apparaatstatus (VID)")
        device_id = command_device_id if command_device_id is not None else self.command_device_id
        return await self._send_c200_command(MODE_COMMANDS[mode], device_id)

    async def get_filter_status(self, command_device_id: str) -> dict:
        """Read the filter details returned by the server-side command handler."""
        return await self._send_c200_command(
            "F00002F092", command_device_id, handle_response=True,
        )

    async def set_setting(self, command_device_id: str, setting: str, enabled: bool) -> None:
        """Set one C200 setting and require the device's success ACK."""
        command = C200_SETTING_COMMANDS[setting] + ("01" if enabled else "00")
        response = await self._send_c200_command(command, command_device_id)
        reply = response.get("cmdRep")
        if (
            response.get("status") != "000.000"
            or not isinstance(reply, dict)
            or str(reply.get("VID")) != C200_VID
            or str(reply.get("IID")) != C200_IID
        ):
            raise BriseError("C200 heeft de wijziging niet bevestigd")
        cw = reply.get("CW")
        try:
            frame = bytes.fromhex(cw) if isinstance(cw, str) else b""
        except ValueError:
            frame = b""
        if frame[1:] != bytes.fromhex("F1010100"):
            raise BriseError("C200 heeft de wijziging niet bevestigd")

    async def reset_filter(self, command_device_id: str, *, pre_filter: bool) -> None:
        """Use current filter metadata for the Android integrated reset endpoint."""
        status = await self.get_filter_status(command_device_id)
        parameters = filter_reset_parameters(status, pre_filter=pre_filter)
        if parameters is None:
            raise BriseError("Geïnstalleerd filtertype of filterlevensduur ontbreekt")
        endpoint = "reset_pre_filter_life" if pre_filter else "reset_main_filter_life"
        response = await self._authenticated_request(
            "POST", f"/spu2/ws/app/machine/{endpoint}",
            {"deviceId": command_device_id, **parameters}, token_at=0,
        )
        if response.get("status") != "000.000" or response.get("result") is None:
            raise BriseError("BRISE heeft de filterreset niet bevestigd")

    async def _send_c200_command(
        self, command: str, device_id: str | None, *, handle_response: bool = False,
    ) -> dict:
        if not device_id:
            raise BriseError("Echte BRISE deviceId ontbreekt; status opnieuw ophalen")
        sequence = self._next_task_id()
        cmd = json.dumps(
            {"VID": C200_VID, "IID": C200_IID, "CW": f"{sequence:02X}{command}"},
            separators=(",", ":"), ensure_ascii=True,
        )
        parameters = {"waitRsp": "1", "cmd": cmd, "deviceId": device_id}
        if handle_response:
            parameters["handle"] = "1"
        return await self._authenticated_request(
            "POST", "/spu2/ws/app/machine/command", parameters, token_at=2,
        )


class BriseDeviceClient:
    """A device-scoped wrapper that never owns or resets an account token."""

    def __init__(self, account: BriseClient, record_id: str, device_key: str):
        self.account = account
        self.device_id = record_id
        self.device_key = device_key
        self.command_device_id: str | None = None

    async def get_detail_status(self) -> dict:
        status = await self.account.get_detail_status(self.device_key)
        info = status.get("deviceInfo")
        if isinstance(info, dict):
            record = str(info.get("id") or "").strip()
            key = str(info.get("deviceKey") or "").strip()
            command_id = str(info.get("deviceId") or "").strip()
            if record and key and command_id:
                if record != self.device_id or key != self.device_key:
                    self.command_device_id = None
                    raise BriseError("Apparaat-ID in cloudstatus komt niet overeen met gekoppelde C200")
                self.command_device_id = command_id
        return status

    async def set_mode(self, mode: str, *, reported_vid: str | None = None) -> dict:
        return await self.account.set_mode(
            mode, reported_vid=reported_vid, command_device_id=self.command_device_id
        )

    async def get_filter_status(self) -> dict:
        if not self.command_device_id:
            raise BriseError("Geen bevestigde BRISE deviceId voor filterstatus")
        return await self.account.get_filter_status(self.command_device_id)

    async def set_setting(self, setting: str, enabled: bool) -> None:
        if not self.command_device_id:
            raise BriseError("Geen bevestigde BRISE deviceId voor instelling")
        await self.account.set_setting(self.command_device_id, setting, enabled)

    async def reset_filter(self, *, pre_filter: bool) -> None:
        if not self.command_device_id:
            raise BriseError("Geen bevestigde BRISE deviceId voor filterreset")
        await self.account.reset_filter(self.command_device_id, pre_filter=pre_filter)
