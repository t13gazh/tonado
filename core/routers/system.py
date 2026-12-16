"""System management API routes (expert area)."""

import json
import logging
import shutil
from pathlib import Path
from typing import Callable

from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile, File
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from core.dependencies import (
    get_auth_service,
    get_backup_service,
    get_battery_service,
    get_button_service,
    get_card_service,
    get_config_service,
    get_gyro_service,
    get_hardware_detector,
    get_player,
    get_system_service,
    get_token,
    get_wifi_service,
    require_tier,
)
from core.services.auth_service import AuthService, AuthTier
from core.services.backup_service import BackupService
from core.services.battery_service import BatteryService
from core.services.button_service import ButtonService
from core.services.card_service import CardService
from core.services.config_service import ConfigService
from core.services.gyro_service import GyroService
from core.services.hardware_detector import HardwareDetector
from core.services.player_service import PlayerService
from core.services.system_service import SystemService
from core.services.wifi_service import WifiService
from core.utils.subprocess import async_run

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/system", tags=["system"])


_NO_STORE_HEADERS = {
    "Cache-Control": "no-store, no-cache, must-revalidate",
    "Pragma": "no-cache",
    "Expires": "0",
}


class _NoStoreRoute(APIRoute):
    """Custom APIRoute that stamps no-store headers onto every response.

    F7 (security audit): /api/system/update/* and the hardware/status
    endpoints must not be cached. A PWA service worker or an HTTP proxy
    serving a stale "no update available" response is a downgrade-attack
    vector for security updates. Stale hardware-status responses let the
    UI show a false "ok" banner after a component has failed.

    A plain ``Depends()`` would only stamp the response on the happy
    path — FastAPI's ExceptionMiddleware builds a *new* JSONResponse for
    HTTPException (403/404/…) and would drop the header. Wrapping the
    route handler at the APIRoute level catches both success and error
    paths without altering each handler.
    """

    def get_route_handler(self) -> Callable:
        original = super().get_route_handler()

        async def handler(request: Request) -> Response:
            try:
                response: Response = await original(request)
            except HTTPException as exc:
                # Rebuild the canonical error response but stamp headers
                # (starlette's ExceptionMiddleware would strip ours).
                payload = {"detail": exc.detail}
                response = JSONResponse(
                    status_code=exc.status_code,
                    content=payload,
                    headers=exc.headers or {},
                )
                for k, v in _NO_STORE_HEADERS.items():
                    response.headers[k] = v
                return response
            for k, v in _NO_STORE_HEADERS.items():
                response.headers[k] = v
            return response

        return handler


# Sub-router whose routes stamp Cache-Control: no-store onto every
# response (happy path + HTTPException paths). Registered on `router`
# at the bottom of this module so main.py's `include_router(system.router)`
# picks it up transparently. Endpoints added here inherit the
# ``/api/system`` prefix via `router.include_router(_no_store_router)`.
_no_store_router = APIRouter(route_class=_NoStoreRoute)


def _caller_has_parent(request: Request, auth: AuthService | None) -> bool:
    """Return True when the caller would pass a PARENT require_tier check.

    Used to decide whether to return LAN-identifying metadata on otherwise
    public diagnostic endpoints. Returns True during the pre-setup bootstrap
    phase so the wizard can introspect the box.
    """
    if auth is None:
        return True
    return auth.check_access(get_token(request), AuthTier.PARENT)


async def _wifi_status_dict(wifi: WifiService) -> dict:
    """Get WiFi status via WifiService (handles nmcli/wpa_cli/mock fallback)."""
    status = await wifi.status()
    ip = status.ip_address
    if not ip:
        # Fallback: hostname -I works on all Pi setups
        rc, stdout, _ = await async_run(["hostname", "-I"], timeout=5)
        if rc == 0 and stdout.strip():
            ip = stdout.strip().split()[0]
    return {"connected": status.connected, "ssid": status.ssid, "ip": ip}


# --- System info ---

@_no_store_router.get("/info")
async def system_info(
    request: Request,
    svc: SystemService = Depends(get_system_service),
    auth: AuthService = Depends(get_auth_service),
) -> dict:
    info = await svc.get_info()
    d = info.to_dict()
    if not _caller_has_parent(request, auth):
        # M5: anonymous callers (e.g. waitForServer after reboot) must not
        # see LAN-identifying metadata. The wizard remains functional — it
        # either runs during bootstrap (auth is None) or with a PARENT token.
        d["hostname"] = ""
        d["ip_address"] = ""
    return d


# --- Health status (hardware resilience) ---

@_no_store_router.get("/health")
async def system_health(
    request: Request,
    player: PlayerService = Depends(get_player),
    card: CardService = Depends(get_card_service),
    gyro: GyroService = Depends(get_gyro_service),
    buttons: ButtonService = Depends(get_button_service),
    wifi: WifiService = Depends(get_wifi_service),
    auth: AuthService = Depends(get_auth_service),
    battery: BatteryService = Depends(get_battery_service),
) -> dict:
    """Return health status of all hardware components for UI degraded-state banners."""
    health: dict = {}

    # MPD / Player
    mpd_health = player.health()
    health["mpd"] = mpd_health

    # RFID reader
    health["rfid"] = card.health()

    # Gyro sensor
    health["gyro"] = gyro.health()

    # Audio output — delegate to MPD outputs if available
    if mpd_health["status"] == "connected":
        try:
            outputs = await player.list_outputs()
            if outputs:
                names = ", ".join(o["name"] for o in outputs if o["enabled"])
                health["audio"] = {"status": "ok", "detail": names or "Kein aktiver Ausgang"}
            else:
                health["audio"] = {"status": "no_output", "detail": "Keine Ausgänge konfiguriert"}
        except Exception:
            health["audio"] = {"status": "no_output", "detail": "Audio-Status unbekannt"}
    else:
        # MPD offline — check ALSA hardware directly
        try:
            cards_path = Path("/proc/asound/cards")
            if cards_path.exists():
                content = cards_path.read_text()
                if content.strip() and "no soundcards" not in content.lower():
                    health["audio"] = {"status": "ok", "detail": "Audio-Hardware verfügbar (Musikserver offline)"}
                else:
                    health["audio"] = {"status": "no_output", "detail": "Keine Audio-Hardware gefunden"}
            else:
                health["audio"] = {"status": "unknown", "detail": "Audio-Status unbekannt"}
        except Exception:
            health["audio"] = {"status": "unknown", "detail": "Audio-Status unbekannt"}

    # GPIO Buttons
    health["buttons"] = buttons.health()

    # Battery board (optional)
    health["battery"] = battery.health()

    # Storage
    try:
        usage = shutil.disk_usage("/")
        free_mb = usage.free // (1024 * 1024)
        if free_mb < 50:
            status = "critical"
        elif free_mb < 200:
            status = "low"
        else:
            status = "ok"
        health["storage"] = {
            "status": status,
            "free_mb": free_mb,
            "detail": f"{free_mb} MB frei",
        }
    except OSError:
        health["storage"] = {"status": "ok", "free_mb": 0, "detail": "Nicht verfügbar"}

    # Network — SSID/IP are LAN-identifying, only share with PARENT-tier callers.
    wifi_info = await _wifi_status_dict(wifi)
    if wifi_info["connected"]:
        if _caller_has_parent(request, auth):
            detail = (
                f"{wifi_info['ssid']} ({wifi_info['ip']})"
                if wifi_info["ip"] else wifi_info["ssid"]
            )
        else:
            detail = "Verbunden"
        health["network"] = {"status": "connected", "detail": detail}
    else:
        health["network"] = {"status": "disconnected", "detail": "Nicht verbunden"}

    return health


# --- Hardware status ---

@router.get("/hardware")
async def hardware_status(
    request: Request,
    detector: HardwareDetector = Depends(get_hardware_detector),
    wifi: WifiService = Depends(get_wifi_service),
    auth: AuthService = Depends(get_auth_service),
) -> dict:
    """Return cached hardware profile including WiFi status.

    M5 follow-up: anonymous callers do not receive LAN-identifying fields
    (SSID, IP). The wizard runs pre-setup (auth is None → bootstrap
    passthrough) or with a PARENT token, so it still gets the full view.
    """
    data = detector.profile.to_dict()
    wifi_info = await _wifi_status_dict(wifi)
    if not _caller_has_parent(request, auth):
        wifi_info = {
            "connected": wifi_info.get("connected", False),
            "ssid": "",
            "ip": "",
        }
    data["wifi"] = wifi_info
    return data


@router.post("/hardware/redetect")
async def hardware_redetect(
    request: Request,
    detector: HardwareDetector = Depends(get_hardware_detector),
    auth: AuthService = Depends(get_auth_service),
) -> dict:
    """Re-run hardware detection (expert only)."""
    require_tier(request, AuthTier.EXPERT, auth)
    try:
        profile = await detector.redetect(skip_rfid=True)
        return profile.to_dict()
    except Exception:
        logger.exception("Hardware re-detection failed")
        raise HTTPException(500, "Hardware-Neuerkennung fehlgeschlagen")


# --- Power ---

@router.post("/restart")
async def restart_service(
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    svc: SystemService = Depends(get_system_service),
) -> dict:
    require_tier(request, AuthTier.EXPERT, auth)
    try:
        await svc.restart()
    except RuntimeError:
        logger.exception("System restart failed")
        raise HTTPException(500, "Neustart fehlgeschlagen")
    return {"status": "ok"}


@router.post("/shutdown")
async def shutdown(
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    svc: SystemService = Depends(get_system_service),
) -> dict:
    require_tier(request, AuthTier.EXPERT, auth)
    try:
        await svc.shutdown()
    except RuntimeError:
        logger.exception("System shutdown failed")
        raise HTTPException(500, "Ausschalten fehlgeschlagen")
    return {"status": "ok"}


@router.post("/reboot")
async def reboot(
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    svc: SystemService = Depends(get_system_service),
) -> dict:
    require_tier(request, AuthTier.EXPERT, auth)
    try:
        await svc.reboot()
    except RuntimeError:
        logger.exception("System reboot failed")
        raise HTTPException(500, "Reboot fehlgeschlagen")
    return {"status": "ok"}


# --- Gyro Calibration ---

@router.get("/gyro/raw")
async def gyro_raw(gyro: GyroService = Depends(get_gyro_service)) -> dict:
    """Read current accelerometer values (bias-corrected)."""
    accel = await gyro.read_raw()
    mapped = await gyro.read_mapped()
    return {
        "raw": {"x": round(accel.x, 3), "y": round(accel.y, 3), "z": round(accel.z, 3)},
        "mapped": {"x": round(mapped.x, 3), "y": round(mapped.y, 3), "z": round(mapped.z, 3)},
        "calibrated": gyro.calibrated,
        "axis_map": gyro.axis_map.to_dict(),
        "gesture": gyro.last_gesture,
    }


@router.post("/gyro/calibrate/start")
async def gyro_calibrate_start(
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    gyro: GyroService = Depends(get_gyro_service),
) -> dict:
    require_tier(request, AuthTier.PARENT, auth)
    await gyro.calibrate_start()
    return {"status": "ok"}


@router.post("/gyro/calibrate/rest")
async def gyro_calibrate_rest(
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    gyro: GyroService = Depends(get_gyro_service),
) -> dict:
    require_tier(request, AuthTier.PARENT, auth)
    try:
        result = await gyro.calibrate_collect_rest()
        return {"status": "ok", **result}
    except Exception:
        logger.exception("Gyro calibrate rest failed")
        raise HTTPException(400, "Kalibrierung (Ruhelage) fehlgeschlagen")


@router.post("/gyro/calibrate/tilt")
async def gyro_calibrate_tilt(
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    gyro: GyroService = Depends(get_gyro_service),
) -> dict:
    require_tier(request, AuthTier.PARENT, auth)
    try:
        result = await gyro.calibrate_collect_tilt()
        return {"status": "ok", **result}
    except Exception:
        logger.exception("Gyro calibrate tilt failed")
        raise HTTPException(400, "Kalibrierung (Kippen) fehlgeschlagen")


@router.post("/gyro/calibrate/save")
async def gyro_calibrate_save(
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    gyro: GyroService = Depends(get_gyro_service),
) -> dict:
    require_tier(request, AuthTier.PARENT, auth)
    try:
        result = await gyro.calibrate_save()
        return {"status": "ok", **result}
    except Exception:
        logger.exception("Gyro calibrate save failed")
        raise HTTPException(400, "Kalibrierung konnte nicht gespeichert werden")


@router.post("/gyro/flip-forward")
async def gyro_flip_forward(
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    gyro: GyroService = Depends(get_gyro_service),
) -> dict:
    require_tier(request, AuthTier.PARENT, auth)
    axis_map = await gyro.flip_forward()
    return {"status": "ok", "axis_map": axis_map}


@router.post("/gyro/calibrate/cancel")
async def gyro_calibrate_cancel(
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    gyro: GyroService = Depends(get_gyro_service),
) -> dict:
    require_tier(request, AuthTier.PARENT, auth)
    await gyro.calibrate_cancel()
    return {"status": "ok"}


# --- Updates ---

@_no_store_router.get("/update/check")
async def check_update(
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    svc: SystemService = Depends(get_system_service),
) -> dict:
    # Gated: each call does a git fetch. Public access = DoS vector.
    # F1: rate-limited via middleware bucket "update_check" (6/min/IP).
    # F7: no-store stamped by _NoStoreRoute so PWA/Proxies can't serve a
    # stale "no update available" response (downgrade-attack vector).
    require_tier(request, AuthTier.PARENT, auth)
    return await svc.check_update()


@_no_store_router.post("/update/apply")
async def apply_update(
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    svc: SystemService = Depends(get_system_service),
) -> dict:
    require_tier(request, AuthTier.EXPERT, auth)
    return await svc.apply_update()


# --- OverlayFS (experimental) ---
#
# Audit H4: enabling OverlayFS on the reference install will eat every
# future config/media write (upper layer is tmpfs, reboot throws it
# away). Hidden behind an explicit config opt-in until the config/media
# paths are bind-mounted out of the overlay.

async def _require_overlay_opt_in(config_svc) -> None:
    flag = await config_svc.get("system.overlayfs_experimental")
    if flag is not True:
        raise HTTPException(
            409,
            "OverlayFS ist experimentell und deaktiviert. "
            "Setze system.overlayfs_experimental=true in der Konfiguration, "
            "bevor du es aktivierst — sonst gehen alle Konfigurations- "
            "und Upload-Änderungen nach einem Neustart verloren.",
        )


@router.post("/overlay/enable")
async def enable_overlay(
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    svc: SystemService = Depends(get_system_service),
    config_svc: ConfigService = Depends(get_config_service),
) -> dict:
    require_tier(request, AuthTier.EXPERT, auth)
    await _require_overlay_opt_in(config_svc)
    success = await svc.enable_overlay()
    return {"status": "ok" if success else "error"}


@router.post("/overlay/disable")
async def disable_overlay(
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    svc: SystemService = Depends(get_system_service),
) -> dict:
    require_tier(request, AuthTier.EXPERT, auth)
    success = await svc.disable_overlay()
    return {"status": "ok" if success else "error"}


# --- Backup/Restore ---

@router.get("/backup")
async def export_backup(
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    svc: BackupService = Depends(get_backup_service),
) -> JSONResponse:
    require_tier(request, AuthTier.PARENT, auth)
    data = await svc.export_backup()
    return JSONResponse(
        content=data,
        headers={
            "Content-Disposition": "attachment; filename=tonado-backup.json",
        },
    )


_BACKUP_MAX_BYTES = 10 * 1024 * 1024  # 10 MB — real backups are tens of KB


@router.post("/restore")
async def import_backup(
    request: Request,
    file: UploadFile = File(...),
    auth: AuthService = Depends(get_auth_service),
    svc: BackupService = Depends(get_backup_service),
) -> dict:
    require_tier(request, AuthTier.EXPERT, auth)
    if not file.filename or not file.filename.endswith(".json"):
        raise HTTPException(400, "Es werden nur Sicherungsdateien angenommen (Endung .json).")

    # Read at most max+1 so we can detect oversize without buffering a
    # hostile 500 MB upload into RAM on a low-end Pi.
    try:
        content = await file.read(_BACKUP_MAX_BYTES + 1)
    except Exception:
        raise HTTPException(400, "Die Sicherungsdatei konnte nicht gelesen werden.")

    if len(content) > _BACKUP_MAX_BYTES:
        raise HTTPException(
            413,
            f"Backup zu groß (max. {_BACKUP_MAX_BYTES // (1024 * 1024)} MB)",
        )

    try:
        data = json.loads(content)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(400, "Das ist keine gültige Sicherungsdatei.")

    if "version" not in data:
        raise HTTPException(400, "Diese Datei stammt nicht von Tonado.")

    try:
        counts = await svc.import_backup(data)
    except ValueError as e:
        # The validator names the offending field ("playlists[0].items[2]: ...").
        # That belongs in the log, not on a parent's screen.
        logger.warning("Backup rejected: %s", e)
        raise HTTPException(
            400,
            "Diese Sicherung ist beschädigt und kann nicht eingespielt werden. "
            "Bitte nimm eine andere Datei.",
        )
    return {"status": "ok", "imported": counts}


# Mount the no-store sub-router last so its routes live under the same
# /api/system prefix as every other route in this file.
router.include_router(_no_store_router)
