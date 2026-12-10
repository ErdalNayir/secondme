"""Where the user is right now — the brain uses it for "near me", weather and local questions.

Sources, most precise first:
  gps      the app window / browser (navigator.geolocation) reports the device's position
  windows  Windows Location (Settings > Privacy > Location) read by a background loop on a local install
  ip       the public IP address (city level) when nothing better is available

The latest location is kept in <home>/location.json so it survives a restart.
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import httpx
from loguru import logger

from secondme.application.common.interfaces import ILocationService

UA = {"User-Agent": "SecondMe/0.1 (personal assistant)"}

# Windows Location through .NET (built into Windows PowerShell: no extra package needed).
_WINDOWS_SCRIPT = """
Add-Type -AssemblyName System.Device
$w = New-Object System.Device.Location.GeoCoordinateWatcher([System.Device.Location.GeoPositionAccuracy]::High)
$w.Start()
$end = (Get-Date).AddSeconds(15)
while ($w.Status -ne 'Ready' -and $w.Permission -ne 'Denied' -and (Get-Date) -lt $end) { Start-Sleep -Milliseconds 300 }
$p = $w.Position.Location
if ($w.Permission -ne 'Denied' -and -not $p.IsUnknown) {
  @{ latitude = $p.Latitude; longitude = $p.Longitude; accuracy = $p.HorizontalAccuracy } | ConvertTo-Json -Compress
}
$w.Stop()
"""


class LocationService(ILocationService):
    def __init__(self, home_dir: Path, is_server: bool, refresh_minutes: int = 15,
                 transport: httpx.AsyncBaseTransport | None = None):
        self._file = Path(home_dir) / "location.json"
        self._is_server = is_server  # a shared server has no "this computer": only the window reports
        self._refresh_minutes = refresh_minutes  # background loop interval; 0 = off
        self._transport = transport  # tests inject a mock transport
        self._data = self._load()  # {"device": {...}, "users": {user_id: {...}}}
        self._places: dict[tuple[float, float], dict] = {}  # reverse-geocoding cache

    # ------------------------------------------------------------ reading

    def current(self, user_id: str) -> dict | None:
        """The newest known location of this user (their window's GPS, else this computer's)."""
        reported = self._data["users"].get(user_id)
        device = None if self._is_server else self._data.get("device")
        candidates = [x for x in (reported, device) if x]
        return max(candidates, key=lambda x: x.get("updated_at", "")) if candidates else None

    # ------------------------------------------------------------ updating

    async def report(self, user_id: str, latitude: float, longitude: float, accuracy: float | None = None) -> dict:
        """The window sent the device's position (navigator.geolocation)."""
        location = {"latitude": round(latitude, 6), "longitude": round(longitude, 6),
                    "accuracy_m": round(accuracy) if accuracy is not None else None, "source": "gps"}
        location.update(await self._place(latitude, longitude))
        location["updated_at"] = _now()
        self._data["users"][user_id] = location
        self._save()
        return location

    async def refresh(self) -> dict | None:
        """Read this computer's location now: Windows Location first, the IP address otherwise."""
        if self._is_server:
            return None
        location = await self._windows_location()
        if location:
            location.update(await self._place(location["latitude"], location["longitude"]))
        else:
            location = await self._ip_location()
        if location:
            location["updated_at"] = _now()
            self._data["device"] = location
            self._save()
        return location

    async def run_loop(self) -> None:
        """Background service: keep this computer's location fresh."""
        if self._is_server or self._refresh_minutes <= 0:
            return
        await asyncio.sleep(5)
        while True:
            try:
                await self.refresh()
            except Exception as exc:  # never stop the loop
                logger.warning(f"Location refresh failed: {exc}")
            await asyncio.sleep(self._refresh_minutes * 60)

    # ------------------------------------------------------------ sources

    async def _windows_location(self) -> dict | None:
        if os.name != "nt":
            return None
        try:
            process = await asyncio.create_subprocess_exec(
                "powershell", "-NoProfile", "-NonInteractive", "-Command", _WINDOWS_SCRIPT,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            out, _ = await asyncio.wait_for(process.communicate(), timeout=30)
            data = json.loads(out.decode(errors="ignore").strip() or "null")
        except (OSError, ValueError, asyncio.TimeoutError):
            return None
        if not data or not data.get("latitude"):
            return None  # Location is off in Windows settings, or no fix
        accuracy = data.get("accuracy")
        return {"latitude": round(float(data["latitude"]), 6), "longitude": round(float(data["longitude"]), 6),
                "accuracy_m": round(float(accuracy)) if accuracy and accuracy == accuracy else None, "source": "windows"}

    async def _ip_location(self) -> dict | None:
        async with httpx.AsyncClient(timeout=10, headers=UA, transport=self._transport) as client:
            try:
                r = await client.get("https://ipwho.is/")
                d = r.json()
                if d.get("success"):
                    return {"latitude": d["latitude"], "longitude": d["longitude"], "accuracy_m": None, "source": "ip",
                            "city": d.get("city", ""), "region": d.get("region", ""), "country": d.get("country", ""),
                            "address": ", ".join(x for x in (d.get("city"), d.get("region"), d.get("country")) if x),
                            "timezone": (d.get("timezone") or {}).get("id", "")}
            except (httpx.HTTPError, ValueError, KeyError):
                pass
            try:
                r = await client.get("https://ipapi.co/json/")
                d = r.json()
                if d.get("latitude") is not None:
                    return {"latitude": d["latitude"], "longitude": d["longitude"], "accuracy_m": None, "source": "ip",
                            "city": d.get("city", ""), "region": d.get("region", ""), "country": d.get("country_name", ""),
                            "address": ", ".join(x for x in (d.get("city"), d.get("region"), d.get("country_name")) if x),
                            "timezone": d.get("timezone", "")}
            except (httpx.HTTPError, ValueError, KeyError):
                pass
        return None

    async def _place(self, latitude: float, longitude: float) -> dict:
        """Coordinates -> address, district, city, country (OpenStreetMap Nominatim; cached)."""
        key = (round(latitude, 3), round(longitude, 3))  # ~100 m
        if key in self._places:
            return self._places[key]
        place = {"city": "", "region": "", "country": "", "address": f"{latitude:.5f}, {longitude:.5f}"}
        try:
            async with httpx.AsyncClient(timeout=10, headers=UA, transport=self._transport) as client:
                r = await client.get("https://nominatim.openstreetmap.org/reverse",
                                     params={"format": "jsonv2", "lat": latitude, "lon": longitude, "zoom": 16})
                r.raise_for_status()
                d = r.json()
            a = d.get("address") or {}
            place = {"city": a.get("city") or a.get("town") or a.get("province") or a.get("village") or "",
                     "district": a.get("suburb") or a.get("town") or a.get("city_district") or a.get("county") or "",
                     "region": a.get("state") or a.get("province") or "", "country": a.get("country", ""),
                     "address": d.get("display_name") or place["address"]}
            self._places[key] = place
        except (httpx.HTTPError, ValueError):
            pass  # keep the coordinates: the brain can still use them
        return place

    # ------------------------------------------------------------ storage

    def _load(self) -> dict:
        try:
            data = json.loads(self._file.read_text(encoding="utf-8"))
            return {"device": data.get("device"), "users": dict(data.get("users") or {})}
        except (OSError, ValueError):
            return {"device": None, "users": {}}

    def _save(self) -> None:
        try:
            self._file.write_text(json.dumps(self._data, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError as exc:
            logger.warning(f"Could not save the location: {exc}")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
