"""Integration tests for API routers — auth middleware, path traversal, input validation.

Uses a real FastAPI app with in-memory services (no mocking of app internals).
"""

import asyncio
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from fastapi import FastAPI

from core.database import DatabaseManager
from core.hardware.gpio_buttons import MockGpioButtonListener, MockGpioButtonScanner
from core.hardware.rfid import MockRfidReader
from core.playback_dispatcher import PlaybackDispatcher
from core.routers import auth, buttons, cards, config, library, player, playlists, setup, streams, system
from core.services.auth_service import AuthService, AuthTier
from core.services.backup_service import BackupService
from core.services.button_service import ButtonService
from core.services.captive_portal import CaptivePortalService
from core.services.card_service import CardService
from core.services.connectivity_monitor import ConnectivityMonitor
from core.services.config_service import ConfigService
from core.services.event_bus import EventBus
from core.services.battery_service import BatteryService
from core.services.gyro_service import GyroService
from core.services.hardware_detector import HardwareDetector
from core.services.library_service import LibraryService
from core.services.player_service import PlayerService
from core.services.playlist_service import PlaylistService
from core.services.setup_wizard import SetupWizard
from core.services.stream_service import StreamService
from core.services.system_service import SystemService
from core.services.timer_service import TimerService
from core.services.wifi_service import WifiService
from tests.mock_mpd import MockMPDClient


@pytest_asyncio.fixture
async def client(tmp_path: Path):
    """Create a real FastAPI app with all routers and in-memory services."""
    app = FastAPI()

    # Database
    db_mgr = DatabaseManager(tmp_path / "test.db")
    await db_mgr.start()
    db = db_mgr.connection

    # Services
    event_bus = EventBus()
    config_svc = ConfigService(db, event_bus)
    await config_svc.start()

    auth_svc = AuthService(config_svc)
    await auth_svc.start()

    player_svc = PlayerService(event_bus=event_bus)
    player_svc._client = MockMPDClient()
    await player_svc.start()

    card_svc = CardService(MockRfidReader(), event_bus, db, config_svc)
    await card_svc.start()

    library_svc = LibraryService(tmp_path / "media")
    await library_svc.start()

    stream_svc = StreamService(db, podcast_dir=tmp_path / "podcasts")
    await stream_svc.start()

    playlist_svc = PlaylistService(db, media_dir=tmp_path / "media")
    await playlist_svc.start()

    gyro_svc = GyroService(sensor=None, event_bus=event_bus)
    timer_svc = TimerService(event_bus, player_svc, config_svc)
    system_svc = SystemService()
    backup_svc = BackupService(db, config_svc)
    wifi_svc = WifiService()
    hw_detector = HardwareDetector()
    setup_wizard = SetupWizard(config_svc, wifi_svc, auth_service=auth_svc)
    await setup_wizard.start()
    captive_portal = CaptivePortalService(config_service=config_svc)
    connectivity_monitor = ConnectivityMonitor(
        wifi=wifi_svc,
        portal=captive_portal,
        config=config_svc,
        event_bus=event_bus,
        mock=True,
    )
    button_svc = ButtonService(
        MockGpioButtonScanner(), MockGpioButtonListener(), event_bus, config_svc
    )
    await button_svc.start()

    dispatcher = PlaybackDispatcher(
        event_bus=event_bus,
        player=player_svc,
        card_service=card_svc,
        stream_service=stream_svc,
        playlist_service=playlist_svc,
        timer_service=timer_svc,
    )

    # Wire app.state
    app.state.player_service = player_svc
    app.state.card_service = card_svc
    app.state.config_service = config_svc
    app.state.library_service = library_svc
    app.state.stream_service = stream_svc
    app.state.playlist_service = playlist_svc
    app.state.auth_service = auth_svc
    app.state.timer_service = timer_svc
    app.state.system_service = system_svc
    app.state.backup_service = backup_svc
    app.state.wifi_service = wifi_svc
    app.state.hardware_detector = hw_detector
    app.state.gyro_service = gyro_svc
    app.state.battery_service = BatteryService(config_svc, player=None, system=None, enabled=False)
    app.state.setup_wizard = setup_wizard
    app.state.captive_portal = captive_portal
    app.state.connectivity_monitor = connectivity_monitor
    app.state.button_service = button_svc
    app.state.playback_dispatcher = dispatcher
    app.state.db_manager = db_mgr
    app.state.event_bus = event_bus

    # Include routers
    app.include_router(auth.router)
    app.include_router(cards.router)
    app.include_router(config.router)
    app.include_router(library.router)
    app.include_router(streams.router)
    app.include_router(playlists.router)
    app.include_router(system.router)
    app.include_router(player.router)
    app.include_router(setup.router)
    app.include_router(buttons.router)

    transport = ASGITransport(app=app, client=("127.0.0.1", 0))
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c, auth_svc

    await card_svc.stop()
    await player_svc.stop()
    await db_mgr.stop()


async def _get_token(auth_svc: AuthService, tier: AuthTier, pin: str = "1234") -> str:
    """Helper to set PIN and get a JWT token."""
    await auth_svc.set_pin(tier, pin)
    result = await auth_svc.login(pin)
    return result["token"]


# --- Auth middleware tests ---


@pytest.mark.asyncio
async def test_public_endpoints_no_auth(client):
    c, _ = client
    # Read endpoints should work without auth
    for path in ["/api/cards/", "/api/config/", "/api/streams/radio", "/api/streams/podcasts",
                 "/api/playlists/", "/api/library/folders"]:
        resp = await c.get(path)
        assert resp.status_code == 200, f"GET {path} should be public, got {resp.status_code}"


@pytest.mark.asyncio
async def test_write_endpoints_require_auth(client):
    c, auth_svc = client
    # Set a PIN so auth is enforced
    await auth_svc.set_pin(AuthTier.PARENT, "1234")

    # POST/PUT/DELETE without token → 403
    endpoints = [
        ("POST", "/api/cards/", {"card_id": "x", "name": "x", "content_type": "folder", "content_path": "x"}),
        ("PUT", "/api/config/", {"key": "test", "value": "x"}),
        ("DELETE", "/api/cards/nonexistent"),
        ("POST", "/api/streams/radio", {"name": "x", "url": "http://x.com"}),
        ("DELETE", "/api/streams/radio/999"),
        ("POST", "/api/playlists/", {"name": "test"}),
    ]
    for method, path, *body in endpoints:
        kwargs = {"json": body[0]} if body else {}
        resp = await c.request(method, path, **kwargs)
        assert resp.status_code == 403, f"{method} {path} without auth should be 403, got {resp.status_code}"


@pytest.mark.asyncio
async def test_write_with_valid_token(client):
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}

    # Config set should work with valid parent token (whitelisted key + valid value)
    resp = await c.put("/api/config/", json={"key": "player.max_volume", "value": 80}, headers=headers)
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_lowering_max_volume_lowers_startup_volume(client):
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}
    await c.put("/api/config/", json={"key": "player.max_volume", "value": 100}, headers=headers)
    await c.put("/api/config/", json={"key": "player.startup_volume", "value": 70}, headers=headers)

    await c.put("/api/config/", json={"key": "player.max_volume", "value": 40}, headers=headers)
    assert (await c.get("/api/config/player.startup_volume")).json()["value"] == 40

    # A start volume below the limit stays untouched.
    await c.put("/api/config/", json={"key": "player.startup_volume", "value": 20}, headers=headers)
    await c.put("/api/config/", json={"key": "player.max_volume", "value": 60}, headers=headers)
    assert (await c.get("/api/config/player.startup_volume")).json()["value"] == 20


@pytest.mark.asyncio
async def test_expert_endpoints_reject_parent_token(client):
    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    await auth_svc.set_pin(AuthTier.EXPERT, "9999")
    result = await auth_svc.login("1234")  # Parent token
    headers = {"Authorization": f"Bearer {result['token']}"}

    # System restart requires EXPERT
    resp = await c.post("/api/system/restart", headers=headers)
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_no_pin_set_allows_access(client):
    c, _ = client
    # No PINs set → all write endpoints accessible
    resp = await c.put("/api/config/", json={"key": "player.max_volume", "value": 80})
    assert resp.status_code == 200


# --- Path traversal ---


@pytest.mark.asyncio
async def test_library_path_traversal(client):
    c, _ = client
    # Attempt path traversal on library endpoints
    for path in ["/api/library/folders/../../etc/passwd",
                 "/api/library/folders/..%2F..%2Fetc%2Fpasswd",
                 "/api/library/folders/%2e%2e/secret"]:
        resp = await c.get(path)
        # Should not return 200 with file content — 404 or cleaned path
        assert resp.status_code in (404, 422), f"Path traversal on {path} should fail"


@pytest.mark.asyncio
async def test_play_folder_rejects_traversal(client):
    c, _ = client
    for bad_path in ["../etc/passwd", "/etc/passwd", "foo/../../bar", "evil\x00", ""]:
        resp = await c.post("/api/player/play-folder", json={"path": bad_path, "start_index": 0})
        assert resp.status_code in (400, 422), f"play-folder accepted traversal: {bad_path!r}"


@pytest.mark.asyncio
async def test_play_folder_accepts_valid(client, tmp_path: Path):
    c, _ = client
    media_root = tmp_path / "media"
    media_root.mkdir(exist_ok=True)
    (media_root / "Hoerbuch").mkdir()
    resp = await c.post("/api/player/play-folder", json={"path": "Hoerbuch", "start_index": 0})
    assert resp.status_code == 200


# --- Input validation ---


@pytest.mark.asyncio
async def test_card_create_validation(client):
    c, _ = client
    # Missing required fields
    resp = await c.post("/api/cards/", json={})
    assert resp.status_code == 422  # Pydantic validation error


@pytest.mark.asyncio
async def test_login_rate_limiting(client):
    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")

    # 5 failed attempts
    for _ in range(5):
        resp = await c.post("/api/auth/login", json={"pin": "wrong"})
        assert resp.status_code == 401

    # 6th attempt should be rate limited
    resp = await c.post("/api/auth/login", json={"pin": "wrong"})
    assert resp.status_code == 429


@pytest.mark.asyncio
async def test_rate_limit_uses_real_ip_behind_trusted_proxy(client):
    """X-Real-IP must be honoured so nginx doesn't globalise the bucket."""
    from core.routers import auth as auth_router

    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    auth_router._login_attempts.clear()

    # Attacker at 5.5.5.5 locks themselves out
    for _ in range(5):
        resp = await c.post(
            "/api/auth/login",
            json={"pin": "wrong"},
            headers={"X-Real-IP": "5.5.5.5"},
        )
        assert resp.status_code == 401
    resp = await c.post(
        "/api/auth/login",
        json={"pin": "wrong"},
        headers={"X-Real-IP": "5.5.5.5"},
    )
    assert resp.status_code == 429

    # A different IP must still be able to log in
    resp = await c.post(
        "/api/auth/login",
        json={"pin": "1234"},
        headers={"X-Real-IP": "6.6.6.6"},
    )
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_rate_limit_ignores_forwarded_from_untrusted_peer():
    """Only X-Real-IP counts; a client-supplied X-Forwarded-For never does.

    Our nginx sets X-Real-IP and forwards any client X-Forwarded-For
    untouched, so honouring the latter let a caller mint a new identity per
    request and walk around the PIN lockout.
    """
    from core.utils.client_ip import extract_client_ip
    from starlette.datastructures import Headers

    class _Req:
        def __init__(self, peer: str, headers: dict[str, str]) -> None:
            self.client = type("C", (), {"host": peer})()
            self.headers = Headers(headers)

    # Untrusted peer — headers ignored entirely
    ip = extract_client_ip(_Req("8.8.8.8", {"x-real-ip": "1.2.3.4"}))
    assert ip == "8.8.8.8"
    # Trusted loopback — X-Real-IP is the one header we set ourselves
    ip = extract_client_ip(_Req("127.0.0.1", {"x-real-ip": "7.7.7.7"}))
    assert ip == "7.7.7.7"
    # Forged X-Forwarded-For must not win, not even from loopback: the
    # caller stays pinned to what nginx reported.
    ip = extract_client_ip(
        _Req("127.0.0.1", {"x-forwarded-for": "1.2.3.4", "x-real-ip": "7.7.7.7"})
    )
    assert ip == "7.7.7.7"
    # ...and without X-Real-IP it falls back to the peer, never to the header.
    ip = extract_client_ip(_Req("127.0.0.1", {"x-forwarded-for": "1.2.3.4"}))
    assert ip == "127.0.0.1"


@pytest.mark.asyncio
async def test_login_pin_min_length(client):
    c, _ = client
    resp = await c.post("/api/auth/login", json={"pin": "12"})
    assert resp.status_code == 422  # Pydantic min_length=4


@pytest.mark.asyncio
async def test_backup_import_invalid_json(client):
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.EXPERT, "9999")
    headers = {"Authorization": f"Bearer {token}"}

    # Upload non-JSON file
    resp = await c.post("/api/system/restore", headers=headers,
                        files={"file": ("backup.json", b"not json", "application/json")})
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_backup_import_malformed_schema(client):
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.EXPERT, "9999")
    headers = {"Authorization": f"Bearer {token}"}

    import json
    bad_backup = json.dumps({"version": "1", "cards": [{"card_id": "x"}]}).encode()
    resp = await c.post("/api/system/restore", headers=headers,
                        files={"file": ("backup.json", bad_backup, "application/json")})
    assert resp.status_code == 400
    # The parent gets a sentence they can act on; the field-level reason goes
    # to the log instead (see restore_backup in core/routers/system.py).
    detail = resp.json()["detail"]
    assert "beschädigt" in detail
    assert "playlists[" not in detail


# --- Auth-Matrix ---
#
# Each entry is (method, path, required_tier, body_kwargs). Endpoints
# that require a body-validated payload include a minimally-valid one so
# we exercise the tier check (422 validation would otherwise mask 403).
_PROTECTED: list[tuple[str, str, AuthTier, dict]] = [
    # Auth / timer
    ("POST", "/api/auth/sleep-timer", AuthTier.PARENT, {"json": {"minutes": 10}}),
    ("DELETE", "/api/auth/sleep-timer", AuthTier.PARENT, {}),
    ("POST", "/api/auth/sleep-timer/extend", AuthTier.PARENT, {"json": {"minutes": 5}}),

    # Cards
    ("DELETE", "/api/cards/does-not-exist", AuthTier.PARENT, {}),

    # Config
    ("PUT", "/api/config/", AuthTier.PARENT, {"json": {"key": "x.y", "value": "v"}}),

    # Library
    ("DELETE", "/api/library/folders/nope", AuthTier.PARENT, {}),
    ("PUT", "/api/library/folders/nope", AuthTier.PARENT, {"json": {"new_name": "x"}}),

    # Player outputs
    ("POST", "/api/player/outputs/1", AuthTier.PARENT, {"json": {"enabled": True}}),

    # Playlists
    ("POST", "/api/playlists/", AuthTier.PARENT, {"json": {"name": "test"}}),
    ("PUT", "/api/playlists/1", AuthTier.PARENT, {"json": {"name": "renamed"}}),

    # Streams
    ("POST", "/api/streams/radio", AuthTier.PARENT, {"json": {"name": "x", "url": "http://x.com"}}),

    # Buttons
    ("POST", "/api/buttons/scan/start", AuthTier.PARENT, {}),
    ("POST", "/api/buttons/scan/stop", AuthTier.PARENT, {}),
    ("POST", "/api/buttons/test/stop", AuthTier.PARENT, {}),

    # System — expert
    ("POST", "/api/system/restart", AuthTier.EXPERT, {}),
    ("POST", "/api/system/shutdown", AuthTier.EXPERT, {}),
    ("POST", "/api/system/reboot", AuthTier.EXPERT, {}),

    # System update
    ("GET", "/api/system/update/check", AuthTier.PARENT, {}),

    # Setup reset / portal
    ("POST", "/api/setup/reset", AuthTier.EXPERT, {}),
]


@pytest.mark.parametrize("method,path,required,body", _PROTECTED)
@pytest.mark.asyncio
async def test_protected_without_token_denied(client, method, path, required, body):
    """H7 auth-matrix: every protected endpoint returns 403 once a PIN is set and no token is sent."""
    c, auth_svc = client
    # Ensure both tiers have PINs so check_access actually enforces the seal
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    await auth_svc.set_pin(AuthTier.EXPERT, "9999")
    resp = await c.request(method, path, **body)
    assert resp.status_code == 403, (
        f"{method} {path} should deny without token, got {resp.status_code}"
    )


@pytest.mark.parametrize("method,path,required,body", _PROTECTED)
@pytest.mark.asyncio
async def test_protected_with_expert_token_accepted(client, method, path, required, body):
    """An expert token must be accepted for any PARENT or EXPERT route (not 403)."""
    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.EXPERT, "9999")
    result = await auth_svc.login("9999")
    headers = {"Authorization": f"Bearer {result['token']}"}
    resp = await c.request(method, path, headers=headers, **body)
    # Don't care if the handler 404s/400s for a missing resource — only that
    # it did NOT reject us with 403.
    assert resp.status_code != 403, (
        f"{method} {path} rejected expert token: {resp.status_code}"
    )


@pytest.mark.parametrize(
    "method,path,required,body",
    [t for t in _PROTECTED if t[2] == AuthTier.EXPERT],
)
@pytest.mark.asyncio
async def test_expert_routes_reject_parent_token(client, method, path, required, body):
    """Parent token must NOT unlock expert-only endpoints."""
    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    await auth_svc.set_pin(AuthTier.EXPERT, "9999")
    result = await auth_svc.login("1234")
    headers = {"Authorization": f"Bearer {result['token']}"}
    resp = await c.request(method, path, headers=headers, **body)
    assert resp.status_code == 403, (
        f"{method} {path} accepted parent token for expert-only route"
    )


@pytest.mark.asyncio
async def test_setup_complete_requires_parent_pin(client):
    """K1 router integration: /api/setup/complete must return 400 if no PIN is set."""
    c, _ = client
    resp = await c.post("/api/setup/complete")
    assert resp.status_code == 400
    assert "Eltern-PIN" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_setup_complete_succeeds_with_parent_pin(client):
    """K1 router integration: /api/setup/complete succeeds when a PIN is set."""
    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    resp = await c.post("/api/setup/complete")
    assert resp.status_code == 200
    assert resp.json()["success"] is True


@pytest.mark.asyncio
async def test_setup_complete_online_via_complete_arms_monitor(client, monkeypatch):
    """Direct POST /complete (mode online) still arms the monitor and leaves
    the offline flags untouched — the /complete path remains usable directly
    even though production online completion now runs via /confirm-complete."""
    from unittest.mock import AsyncMock

    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")

    app = c._transport.app
    monitor = app.state.connectivity_monitor
    config = app.state.config_service
    start_spy = AsyncMock()
    monkeypatch.setattr(monitor, "start", start_spy)

    resp = await c.post("/api/setup/complete", json={"mode": "online"})
    assert resp.status_code == 200
    # Monitor armed (was not running on the mock client).
    start_spy.assert_awaited()
    # Offline flags untouched.
    assert await config.get("wifi.offline_mode") in (None, False)


@pytest.mark.asyncio
async def test_confirm_complete_online_finalizes_everything(
    client, tmp_path, monkeypatch
):
    """The production online path: /confirm-complete is the SINGLE completion
    authority. After it, the wizard is COMPLETED, auth setup-complete is set,
    the monitor is armed, the AP teardown ran, and a pending audio reboot
    fired LAST. The frontend never calls /complete in this flow."""
    from unittest.mock import AsyncMock, MagicMock
    from core.services import wifi_service as ws_mod

    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")

    app = c._transport.app
    wizard = app.state.setup_wizard
    monitor = app.state.connectivity_monitor
    config = app.state.config_service

    marker = tmp_path / "marker" / ".setup-complete"
    monkeypatch.setattr(ws_mod.WifiService, "SETUP_COMPLETE_MARKER", marker)
    ws_mod.clear_confirm_tokens()

    # A pending audio overlay reboot must be consumed + fired last.
    await config.set("audio.reboot_pending", True)
    monitor_start = AsyncMock()
    reboot_spy = AsyncMock()
    setup_complete_spy = MagicMock()
    monkeypatch.setattr(monitor, "start", monitor_start)
    monkeypatch.setattr(app.state.system_service, "reboot", reboot_spy)
    monkeypatch.setattr(auth_svc, "set_setup_complete", setup_complete_spy)

    # Probe issues a token.
    resp = await c.post(
        "/api/setup/test-wifi", json={"ssid": "HomeWiFi", "password": "pw"}
    )
    token = resp.json()["token"]

    resp = await c.post("/api/setup/confirm-complete", json={"token": token})
    assert resp.status_code == 200

    # Wizard COMPLETED + auth notified.
    assert wizard.is_complete is True
    setup_complete_spy.assert_called_with(True)
    # AP teardown wrote the marker.
    assert marker.exists()
    # Monitor armed (auto_fallback_enabled defaults True for online).
    monitor_start.assert_awaited()
    # Pending audio reboot consumed + fired.
    reboot_spy.assert_awaited()
    assert await config.get("audio.reboot_pending") is False


@pytest.mark.asyncio
async def test_confirm_complete_without_pin_finalizes_nothing(
    client, tmp_path, monkeypatch
):
    """HIGH-2 server gate: if the parent PIN is unset, /confirm-complete must
    finalize NOTHING — no marker, no teardown, no completion state — and
    return a 4xx so the setup AP stays up for the parent to set a PIN."""
    from unittest.mock import AsyncMock
    from core.services import wifi_service as ws_mod

    c, _ = client  # NB: deliberately no PIN set.

    app = c._transport.app
    wizard = app.state.setup_wizard
    wifi = app.state.wifi_service

    marker = tmp_path / "marker" / ".setup-complete"
    monkeypatch.setattr(ws_mod.WifiService, "SETUP_COMPLETE_MARKER", marker)
    ws_mod.clear_confirm_tokens()

    teardown_spy = AsyncMock()
    monkeypatch.setattr(wifi, "finalize_setup_ap_teardown", teardown_spy)

    resp = await c.post(
        "/api/setup/test-wifi", json={"ssid": "HomeWiFi", "password": "pw"}
    )
    token = resp.json()["token"]

    resp = await c.post("/api/setup/confirm-complete", json={"token": token})
    assert resp.status_code == 400
    # Nothing finalized.
    assert wizard.is_complete is False
    assert not marker.exists()
    teardown_spy.assert_not_awaited()


@pytest.mark.asyncio
async def test_confirm_complete_skips_monitor_when_fallback_disabled(
    client, tmp_path, monkeypatch
):
    """The monitor is armed only when wifi.auto_fallback_enabled is truthy."""
    from unittest.mock import AsyncMock
    from core.services import wifi_service as ws_mod

    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")

    app = c._transport.app
    config = app.state.config_service
    monitor = app.state.connectivity_monitor
    await config.set("wifi.auto_fallback_enabled", False)

    marker = tmp_path / "marker" / ".setup-complete"
    monkeypatch.setattr(ws_mod.WifiService, "SETUP_COMPLETE_MARKER", marker)
    ws_mod.clear_confirm_tokens()

    monitor_start = AsyncMock()
    monkeypatch.setattr(monitor, "start", monitor_start)

    resp = await c.post(
        "/api/setup/test-wifi", json={"ssid": "x", "password": "y"}
    )
    token = resp.json()["token"]
    resp = await c.post("/api/setup/confirm-complete", json={"token": token})
    assert resp.status_code == 200
    monitor_start.assert_not_awaited()


@pytest.mark.asyncio
async def test_confirm_complete_retry_after_marker_is_success_no_double_reboot(
    client, tmp_path, monkeypatch
):
    """no-cors retry safety: a second confirm-complete after the marker exists
    reports success (200) and does NOT reboot again."""
    from unittest.mock import AsyncMock
    from core.services import wifi_service as ws_mod

    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")

    app = c._transport.app
    config = app.state.config_service
    marker = tmp_path / "marker" / ".setup-complete"
    monkeypatch.setattr(ws_mod.WifiService, "SETUP_COMPLETE_MARKER", marker)
    ws_mod.clear_confirm_tokens()

    await config.set("audio.reboot_pending", True)
    monkeypatch.setattr(app.state.connectivity_monitor, "start", AsyncMock())
    reboot_spy = AsyncMock()
    monkeypatch.setattr(app.state.system_service, "reboot", reboot_spy)

    resp = await c.post(
        "/api/setup/test-wifi", json={"ssid": "x", "password": "y"}
    )
    token = resp.json()["token"]
    resp = await c.post("/api/setup/confirm-complete", json={"token": token})
    assert resp.status_code == 200
    assert reboot_spy.await_count == 1

    # Second call: marker now exists → success, and no second reboot
    # (audio.reboot_pending was consumed by the first run).
    resp = await c.post("/api/setup/confirm-complete", json={"token": token})
    assert resp.status_code == 200
    assert resp.json()["already_complete"] is True
    assert reboot_spy.await_count == 1


@pytest.mark.asyncio
async def test_confirm_complete_retry_finishes_tail_after_teardown_failure(
    client, tmp_path, monkeypatch
):
    """M-5: a finalize that dies AFTER the marker must stay recoverable.

    The marker is written mid-sequence on purpose, so a failing AP teardown
    leaves a box that already counts as 'complete' while the monitor is
    unarmed and a pending audio reboot has not fired. The retry used to hit
    a 409 dead end (and had no token left either). It must now report
    success and run the outstanding tail.
    """
    from unittest.mock import AsyncMock
    from core.services import wifi_service as ws_mod

    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")

    app = c._transport.app
    config = app.state.config_service
    wifi = app.state.wifi_service
    marker = tmp_path / "marker" / ".setup-complete"
    monkeypatch.setattr(ws_mod.WifiService, "SETUP_COMPLETE_MARKER", marker)
    ws_mod.clear_confirm_tokens()

    await config.set("audio.reboot_pending", True)
    monitor_start = AsyncMock()
    reboot_spy = AsyncMock()
    monkeypatch.setattr(app.state.connectivity_monitor, "start", monitor_start)
    monkeypatch.setattr(app.state.system_service, "reboot", reboot_spy)

    # Teardown as it behaves on a real Pi with a stuck AP unit: marker is
    # written (and the confirm tokens are dropped), then systemctl fails.
    async def failing_teardown() -> None:
        wifi._write_setup_complete_marker()
        ws_mod.clear_confirm_tokens()
        raise RuntimeError("AP-Teardown unvollständig: systemctl stop (rc=1)")

    monkeypatch.setattr(wifi, "finalize_setup_ap_teardown", failing_teardown)

    resp = await c.post(
        "/api/setup/test-wifi", json={"ssid": "HomeWiFi", "password": "pw"}
    )
    token = resp.json()["token"]

    resp = await c.post("/api/setup/confirm-complete", json={"token": token})
    assert resp.status_code == 500
    assert marker.exists()
    monitor_start.assert_not_awaited()
    reboot_spy.assert_not_awaited()

    # Retry without a token (the first run cleared them) → success + tail.
    monkeypatch.setattr(wifi, "finalize_setup_ap_teardown", AsyncMock())
    resp = await c.post("/api/setup/confirm-complete")
    assert resp.status_code == 200
    monitor_start.assert_awaited()
    reboot_spy.assert_awaited_once()
    assert await config.get("audio.reboot_pending") is False


@pytest.mark.asyncio
async def test_confirm_complete_retry_on_healthy_box_is_a_noop(
    client, tmp_path, monkeypatch
):
    """M-5 must not weaken the guard: on a box whose finalize fully ran, the
    endpoint stays a pure no-op — no teardown, no monitor, no reboot."""
    from unittest.mock import AsyncMock
    from core.services import wifi_service as ws_mod

    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")

    app = c._transport.app
    marker = tmp_path / "marker" / ".setup-complete"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("done\n", encoding="utf-8")
    monkeypatch.setattr(ws_mod.WifiService, "SETUP_COMPLETE_MARKER", marker)
    ws_mod.clear_confirm_tokens()

    teardown_spy = AsyncMock()
    monitor_start = AsyncMock()
    reboot_spy = AsyncMock()
    monkeypatch.setattr(app.state.wifi_service, "finalize_setup_ap_teardown", teardown_spy)
    monkeypatch.setattr(app.state.connectivity_monitor, "start", monitor_start)
    monkeypatch.setattr(app.state.system_service, "reboot", reboot_spy)
    # Monitor already armed + nothing pending = nothing left to do.
    monkeypatch.setattr(
        type(app.state.connectivity_monitor), "is_running", property(lambda self: True)
    )

    resp = await c.post("/api/setup/confirm-complete")
    assert resp.status_code == 200
    teardown_spy.assert_not_awaited()
    monitor_start.assert_not_awaited()
    reboot_spy.assert_not_awaited()


@pytest.mark.asyncio
async def test_setup_complete_default_mode_is_online(client, monkeypatch):
    """An empty body defaults to online mode (back-compat)."""
    from unittest.mock import AsyncMock

    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    app = c._transport.app
    monkeypatch.setattr(app.state.connectivity_monitor, "start", AsyncMock())

    resp = await c.post("/api/setup/complete")
    assert resp.status_code == 200
    assert await app.state.config_service.get("wifi.offline_mode") in (None, False)


@pytest.mark.asyncio
async def test_setup_complete_offline_swaps_ap_and_skips_monitor(client, monkeypatch):
    """Offline completion sets the offline flags, calls finalize_offline_setup
    + portal.start(owner='offline'), and does NOT arm the monitor."""
    from unittest.mock import AsyncMock

    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")

    app = c._transport.app
    config = app.state.config_service
    wifi = app.state.wifi_service
    portal = app.state.captive_portal
    monitor = app.state.connectivity_monitor

    finalize_spy = AsyncMock()
    portal_start_spy = AsyncMock(return_value=True)
    monitor_start_spy = AsyncMock()
    monkeypatch.setattr(wifi, "finalize_offline_setup", finalize_spy)
    monkeypatch.setattr(portal, "start", portal_start_spy)
    monkeypatch.setattr(monitor, "start", monitor_start_spy)

    resp = await c.post("/api/setup/complete", json={"mode": "offline"})
    assert resp.status_code == 200

    # Offline flags persisted.
    assert await config.get("wifi.offline_mode") is True
    assert await config.get("wifi.auto_fallback_enabled") is False
    # AP swap performed: marker/teardown + permanent secured AP.
    finalize_spy.assert_awaited()
    portal_start_spy.assert_awaited()
    assert portal_start_spy.await_args.kwargs.get("owner") == "offline"
    # Monitor NOT armed the home-wifi way.
    monitor_start_spy.assert_not_awaited()


@pytest.mark.asyncio
async def test_setup_complete_offline_ap_start_failure_500(client, monkeypatch):
    """If the secured AP fails to start, completion surfaces a 500."""
    from unittest.mock import AsyncMock

    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    app = c._transport.app
    monkeypatch.setattr(app.state.wifi_service, "finalize_offline_setup", AsyncMock())
    monkeypatch.setattr(
        app.state.captive_portal, "start", AsyncMock(return_value=False)
    )

    resp = await c.post("/api/setup/complete", json={"mode": "offline"})
    assert resp.status_code == 500


@pytest.mark.asyncio
async def test_setup_complete_offline_retry_redrives_swap(client, monkeypatch):
    """FIX B: after an offline AP-swap failure (completion recorded but no
    live portal), a retried POST /complete must re-drive the swap instead of
    403-ing. is_complete is already True, offline_mode set, portal inactive."""
    from unittest.mock import AsyncMock

    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")

    app = c._transport.app
    config = app.state.config_service
    wifi = app.state.wifi_service
    portal = app.state.captive_portal
    monitor = app.state.connectivity_monitor

    finalize_spy = AsyncMock()
    monitor_start_spy = AsyncMock()
    monkeypatch.setattr(wifi, "finalize_offline_setup", finalize_spy)
    monkeypatch.setattr(monitor, "start", monitor_start_spy)

    # First attempt: secured AP fails to start → 500, completion recorded.
    monkeypatch.setattr(portal, "start", AsyncMock(return_value=False))
    resp = await c.post("/api/setup/complete", json={"mode": "offline"})
    assert resp.status_code == 500
    assert app.state.setup_wizard.is_complete is True
    assert await config.get("wifi.offline_mode") is True
    assert portal.active is False

    # Retry: must NOT 403. Re-drives the swap; this time the AP starts.
    retry_start = AsyncMock(return_value=True)
    monkeypatch.setattr(portal, "start", retry_start)
    resp = await c.post("/api/setup/complete", json={"mode": "offline"})
    assert resp.status_code == 200
    retry_start.assert_awaited()
    assert retry_start.await_args.kwargs.get("owner") == "offline"
    # Monitor still never armed on the offline path.
    monitor_start_spy.assert_not_awaited()


@pytest.mark.asyncio
async def test_setup_complete_already_complete_online_still_403(client, monkeypatch):
    """FIX B must not weaken the healthy guard: a completed ONLINE box
    (no offline_mode) still 403s a re-run of /complete."""
    from unittest.mock import AsyncMock

    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    app = c._transport.app
    monkeypatch.setattr(app.state.connectivity_monitor, "start", AsyncMock())

    resp = await c.post("/api/setup/complete", json={"mode": "online"})
    assert resp.status_code == 200
    # Re-run: online box is fully complete → 403.
    resp = await c.post("/api/setup/complete", json={"mode": "online"})
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_setup_complete_reboots_when_audio_pending(client, monkeypatch):
    """A pending audio overlay reboot is triggered LAST, in both modes."""
    from unittest.mock import AsyncMock

    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    app = c._transport.app
    config = app.state.config_service
    await config.set("audio.reboot_pending", True)

    monkeypatch.setattr(app.state.connectivity_monitor, "start", AsyncMock())
    reboot_spy = AsyncMock()
    monkeypatch.setattr(app.state.system_service, "reboot", reboot_spy)

    resp = await c.post("/api/setup/complete", json={"mode": "online"})
    assert resp.status_code == 200
    reboot_spy.assert_awaited()
    # Pending flag cleared so a later boot doesn't loop-reboot.
    assert await config.get("audio.reboot_pending") is False


@pytest.mark.asyncio
async def test_wifi_scan_returns_contract_shape(client):
    """GET /api/setup/wifi/scan returns {networks, source, scanned_at}."""
    c, _ = client
    resp = await c.get("/api/setup/wifi/scan")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body.keys()) == {"networks", "source", "scanned_at"}
    # Mock client → wifi service is in mock mode.
    assert body["source"] == "mock"
    assert isinstance(body["networks"], list)
    assert all("ssid" in n and "signal" in n for n in body["networks"])


@pytest.mark.asyncio
async def test_recovery_wifi_suggestion(client):
    """GET /api/setup/recovery-wifi returns a pre-filled SSID + password."""
    c, _ = client
    resp = await c.get("/api/setup/recovery-wifi")
    assert resp.status_code == 200
    body = resp.json()
    # Default SSID is "Tonado"; password is generated and >= 10 chars.
    assert body["ssid"] == "Tonado"
    assert len(body["password"]) >= 10


@pytest.mark.asyncio
async def test_recovery_wifi_save_persists_to_config(client):
    """POST /api/setup/recovery-wifi stores creds under the captive-portal keys."""
    c, _ = client
    resp = await c.post(
        "/api/setup/recovery-wifi",
        json={"ssid": "Familie Müller", "password": "geheim12345"},
    )
    assert resp.status_code == 200
    assert resp.json()["success"] is True

    # Verify the exact config keys the CaptivePortalService reads.
    ssid = await c.get("/api/setup/recovery-wifi")
    assert ssid.json()["ssid"] == "Familie Müller"
    assert ssid.json()["password"] == "geheim12345"


@pytest.mark.asyncio
async def test_recovery_wifi_save_uses_correct_config_keys(client):
    """Persisted values must land under captive_portal.ap_ssid/.ap_password."""
    from core.services.captive_portal import CONFIG_KEY_PASSWORD, CONFIG_KEY_SSID

    c, _ = client
    await c.post(
        "/api/setup/recovery-wifi",
        json={"ssid": "Wohnzimmer", "password": "starkespasswort"},
    )
    cfg = await c.get("/api/config/")
    data = cfg.json()
    assert data[CONFIG_KEY_SSID] == "Wohnzimmer"
    assert data[CONFIG_KEY_PASSWORD] == "starkespasswort"


@pytest.mark.asyncio
async def test_recovery_wifi_rejects_short_password(client):
    """Passwords shorter than 10 chars must be rejected with a German message."""
    c, _ = client
    resp = await c.post(
        "/api/setup/recovery-wifi",
        json={"ssid": "Tonado", "password": "kurz"},
    )
    assert resp.status_code == 400
    assert "mindestens" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_recovery_wifi_rejects_empty_ssid(client):
    """An empty SSID must be rejected."""
    c, _ = client
    resp = await c.post(
        "/api/setup/recovery-wifi",
        json={"ssid": "   ", "password": "langgenug123"},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_recovery_wifi_rejects_too_long_ssid(client):
    """SSIDs longer than 32 chars must be rejected."""
    c, _ = client
    resp = await c.post(
        "/api/setup/recovery-wifi",
        json={"ssid": "X" * 33, "password": "langgenug123"},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_recovery_wifi_blocked_after_complete(client):
    """Once setup is complete, the recovery-wifi endpoints are 403."""
    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    await c.post("/api/setup/complete")
    resp = await c.post(
        "/api/setup/recovery-wifi",
        json={"ssid": "Tonado", "password": "langgenug123"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_config_sensitive_keys_blocked(client):
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}

    # Cannot read auth secrets
    resp = await c.get("/api/config/auth.jwt_secret", headers=headers)
    assert resp.status_code == 403

    # Cannot write auth secrets
    resp = await c.put("/api/config/", json={"key": "auth.jwt_secret", "value": "hack"}, headers=headers)
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_config_whitelist_rejects_unknown_key(client):
    """M1: only whitelisted keys are writeable via the public API."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await c.put(
        "/api/config/",
        json={"key": "player.mpd_host", "value": "evil.example.com"},
        headers=headers,
    )
    assert resp.status_code == 400
    # The rejection reaches the parent verbatim (the app shows a 400's detail),
    # so it must not carry the validator's wording or the key name.
    detail = resp.json()["detail"]
    assert "not writeable" not in detail.lower()
    assert "player.mpd_host" not in detail


@pytest.mark.asyncio
async def test_config_whitelist_rejects_wrong_type(client):
    """M1: whitelisted keys still validate types and ranges."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}

    # max_volume expects int 10-100
    for bad in ["loud", True, 5, 200, 50.5]:
        resp = await c.put(
            "/api/config/",
            json={"key": "player.max_volume", "value": bad},
            headers=headers,
        )
        assert resp.status_code == 400, f"{bad!r} should be rejected"


@pytest.mark.asyncio
async def test_config_whitelist_accepts_enum(client):
    """M1: enum keys accept known values and reject others."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await c.put(
        "/api/config/",
        json={"key": "gyro.sensitivity", "value": "normal"},
        headers=headers,
    )
    assert resp.status_code == 200

    resp = await c.put(
        "/api/config/",
        json={"key": "gyro.sensitivity", "value": "extreme"},
        headers=headers,
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_system_info_masks_lan_metadata_when_sealed(client):
    """M5: after setup completion, anonymous /system/info must drop hostname/IP."""
    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    auth_svc.set_setup_complete(True)

    resp = await c.get("/api/system/info")
    assert resp.status_code == 200
    body = resp.json()
    # Non-sensitive fields still present
    assert "tonado_version" in body
    # LAN-identifying fields wiped
    assert body["hostname"] == ""
    assert body["ip_address"] == ""


@pytest.mark.asyncio
async def test_system_info_full_for_parent(client):
    """M5: PARENT tokens see the full /system/info response."""
    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    auth_svc.set_setup_complete(True)
    result = await auth_svc.login("1234")
    headers = {"Authorization": f"Bearer {result['token']}"}

    resp = await c.get("/api/system/info", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    # hostname/ip come from platform.node / runtime; they may be empty on a
    # test host, so only assert that the keys are present and untouched by
    # the masking branch.
    assert "hostname" in body
    assert "ip_address" in body


@pytest.mark.asyncio
async def test_system_info_bootstrap_returns_full(client):
    """M5: before setup completion, anonymous callers still see full info
    so the wizard's waitForServer/HardwareStep can work."""
    c, _ = client
    # No PIN set → bootstrap phase
    resp = await c.get("/api/system/info")
    assert resp.status_code == 200
    body = resp.json()
    assert "hostname" in body
    assert "ip_address" in body


@pytest.mark.asyncio
async def test_backup_restore_rejects_oversize_upload(client):
    """M6: reject a backup file that's obviously too big before parsing it."""
    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.EXPERT, "9999")
    result = await auth_svc.login("9999")
    headers = {"Authorization": f"Bearer {result['token']}"}

    # 11 MB of bytes — above the 10 MB cap
    payload = b"{" + b"x" * (11 * 1024 * 1024) + b"}"
    files = {"file": ("backup.json", payload, "application/json")}
    resp = await c.post("/api/system/restore", headers=headers, files=files)
    assert resp.status_code == 413
    assert "max" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_system_health_generic_network_detail_when_sealed(client):
    """M5: sealed & anonymous callers must not see SSID/IP in health.network.detail."""
    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    auth_svc.set_setup_complete(True)

    resp = await c.get("/api/system/health")
    assert resp.status_code == 200
    net = resp.json().get("network", {})
    # Whatever the mock wifi reports, the anonymous-caller detail must be
    # either the generic "Verbunden" or the generic "Nicht verbunden".
    assert net.get("detail") in {"Verbunden", "Nicht verbunden"}


@pytest.mark.asyncio
async def test_playlist_rename_happy_path(client):
    """Playlist rename: PUT /api/playlists/{id} returns updated summary."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}

    # Create
    resp = await c.post("/api/playlists/", json={"name": "Alt"}, headers=headers)
    assert resp.status_code == 201
    pid = resp.json()["id"]

    # Rename
    resp = await c.put(f"/api/playlists/{pid}", json={"name": "Neu"}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["name"] == "Neu"

    # Verify persisted
    resp = await c.get(f"/api/playlists/{pid}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "Neu"


@pytest.mark.asyncio
async def test_playlist_rename_empty_name_rejected(client):
    """Playlist rename: empty name → 422 (pydantic min_length)."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await c.post("/api/playlists/", json={"name": "Alt"}, headers=headers)
    pid = resp.json()["id"]

    resp = await c.put(f"/api/playlists/{pid}", json={"name": ""}, headers=headers)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_playlist_rename_whitespace_only_rejected(client):
    """Playlist rename: whitespace-only name → 400 after strip."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await c.post("/api/playlists/", json={"name": "Alt"}, headers=headers)
    pid = resp.json()["id"]

    resp = await c.put(f"/api/playlists/{pid}", json={"name": "   "}, headers=headers)
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_playlist_rename_nonexistent_returns_404(client):
    """Playlist rename: missing ID → 404."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await c.put("/api/playlists/99999", json={"name": "x"}, headers=headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_create_playlist_duplicate_case_insensitive(client):
    """F1: POST with a case-variant of an existing name → 409 with kid-friendly message."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await c.post("/api/playlists/", json={"name": "Favoriten"}, headers=headers)
    assert resp.status_code == 201

    resp = await c.post("/api/playlists/", json={"name": "favoriten"}, headers=headers)
    assert resp.status_code == 409
    assert resp.json()["detail"] == "Diese Playlist gibt es schon"


@pytest.mark.asyncio
async def test_rename_playlist_duplicate_case_insensitive(client):
    """F1: PUT renaming onto an existing name (other case) → 409."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await c.post("/api/playlists/", json={"name": "Alpha"}, headers=headers)
    assert resp.status_code == 201
    resp = await c.post("/api/playlists/", json={"name": "Beta"}, headers=headers)
    assert resp.status_code == 201
    beta_id = resp.json()["id"]

    resp = await c.put(f"/api/playlists/{beta_id}", json={"name": "ALPHA"}, headers=headers)
    assert resp.status_code == 409
    assert resp.json()["detail"] == "Diese Playlist gibt es schon"


# --- Folder rename (atomic reference update) -------------------------------


def _seed_folder(media_root: Path, name: str, tracks: int = 2) -> None:
    folder = media_root / name
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(tracks):
        (folder / f"track{i+1:02d}.mp3").write_bytes(b"\x00" * 64)


@pytest.mark.asyncio
async def test_rename_folder_happy(client, tmp_path: Path):
    """PUT /folders/{name} renames dir and returns new MediaFolder."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}
    media_root = tmp_path / "media"
    _seed_folder(media_root, "Hoerspiele", tracks=2)

    resp = await c.put(
        "/api/library/folders/Hoerspiele",
        json={"new_name": "Maerchen"},
        headers=headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "Maerchen"
    assert body["path"] == "Maerchen"

    assert (media_root / "Maerchen").is_dir()
    assert not (media_root / "Hoerspiele").exists()


@pytest.mark.asyncio
async def test_rename_folder_unknown(client, tmp_path: Path):
    """Nonexistent folder → 404."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await c.put(
        "/api/library/folders/nothing",
        json={"new_name": "whatever"},
        headers=headers,
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_rename_folder_duplicate(client, tmp_path: Path):
    """Existing target name → 409."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}
    media_root = tmp_path / "media"
    _seed_folder(media_root, "Alpha", tracks=1)
    _seed_folder(media_root, "Beta", tracks=1)

    resp = await c.put(
        "/api/library/folders/Alpha",
        json={"new_name": "Beta"},
        headers=headers,
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_rename_folder_invalid_name(client, tmp_path: Path):
    """Slash/backslash/empty/.. → 400."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}
    media_root = tmp_path / "media"
    _seed_folder(media_root, "Alpha", tracks=1)

    for bad in ["a/b", "a\\b", ".."]:
        resp = await c.put(
            "/api/library/folders/Alpha",
            json={"new_name": bad},
            headers=headers,
        )
        assert resp.status_code == 400, f"accepted bad name {bad!r}"
        # The rejection reaches the parent verbatim, so it must be written for
        # them -- not the validator's own English wording.
        detail = resp.json()["detail"]
        assert "Folder name" not in detail, f"developer wording shown: {detail!r}"

    # Empty/whitespace-only — pydantic rejects empty (422); whitespace trims to
    # empty which raises InvalidFolderName → 400.
    resp = await c.put(
        "/api/library/folders/Alpha",
        json={"new_name": ""},
        headers=headers,
    )
    assert resp.status_code == 422
    resp = await c.put(
        "/api/library/folders/Alpha",
        json={"new_name": "   "},
        headers=headers,
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_rename_folder_updates_card_reference(client, tmp_path: Path):
    """cards.content_path pointing at the old name is rewritten."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}
    media_root = tmp_path / "media"
    _seed_folder(media_root, "Hoerspiele", tracks=2)

    # Create a card that points at the folder
    resp = await c.post(
        "/api/cards/",
        json={
            "card_id": "card-folder",
            "name": "Hoerspiele",
            "content_type": "folder",
            "content_path": "Hoerspiele",
        },
        headers=headers,
    )
    assert resp.status_code in (200, 201)

    # And a second card pointing at a track inside the folder
    resp = await c.post(
        "/api/cards/",
        json={
            "card_id": "card-track",
            "name": "Track",
            "content_type": "folder",
            "content_path": "Hoerspiele/track01.mp3",
        },
        headers=headers,
    )
    assert resp.status_code in (200, 201)

    # Rename
    resp = await c.put(
        "/api/library/folders/Hoerspiele",
        json={"new_name": "Maerchen"},
        headers=headers,
    )
    assert resp.status_code == 200

    # Verify both card paths were rewritten
    resp = await c.get("/api/cards/")
    assert resp.status_code == 200
    cards_by_id = {c_["card_id"]: c_ for c_ in resp.json()}
    assert cards_by_id["card-folder"]["content_path"] == "Maerchen"
    assert cards_by_id["card-track"]["content_path"] == "Maerchen/track01.mp3"


@pytest.mark.asyncio
async def test_rename_folder_updates_playlist_items(client, tmp_path: Path):
    """playlist_items.content_path pointing into the folder is rewritten."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}
    media_root = tmp_path / "media"
    _seed_folder(media_root, "Hoerspiele", tracks=2)

    # Create playlist + items
    resp = await c.post("/api/playlists/", json={"name": "Mix"}, headers=headers)
    assert resp.status_code == 201
    pid = resp.json()["id"]

    resp = await c.post(
        f"/api/playlists/{pid}/items",
        json={"content_type": "folder", "content_path": "Hoerspiele"},
        headers=headers,
    )
    assert resp.status_code in (200, 201)
    resp = await c.post(
        f"/api/playlists/{pid}/items",
        json={"content_type": "folder", "content_path": "Hoerspiele/track01.mp3"},
        headers=headers,
    )
    assert resp.status_code in (200, 201)

    # Rename
    resp = await c.put(
        "/api/library/folders/Hoerspiele",
        json={"new_name": "Maerchen"},
        headers=headers,
    )
    assert resp.status_code == 200

    # Verify playlist items rewritten
    resp = await c.get(f"/api/playlists/{pid}")
    assert resp.status_code == 200
    paths = [it["content_path"] for it in resp.json()["items"]]
    assert "Maerchen" in paths
    assert "Maerchen/track01.mp3" in paths


@pytest.mark.asyncio
async def test_rename_folder_updates_mixed_case_references(client, tmp_path: Path):
    """DB entries with inconsistent casing are still picked up via COLLATE NOCASE."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}
    media_root = tmp_path / "media"
    _seed_folder(media_root, "Hoerspiele", tracks=2)

    # Seed cards with mixed casing — simulates inconsistent historical data.
    # The folder on disk is "Hoerspiele"; these DB entries use lowercase.
    resp = await c.post(
        "/api/cards/",
        json={
            "card_id": "card-lower",
            "name": "Lower",
            "content_type": "folder",
            "content_path": "hoerspiele",
        },
        headers=headers,
    )
    assert resp.status_code in (200, 201)
    resp = await c.post(
        "/api/cards/",
        json={
            "card_id": "card-lower-track",
            "name": "LowerTrack",
            "content_type": "folder",
            "content_path": "hoerspiele/track01.mp3",
        },
        headers=headers,
    )
    assert resp.status_code in (200, 201)

    # Rename (case-preserving new name)
    resp = await c.put(
        "/api/library/folders/Hoerspiele",
        json={"new_name": "Maerchen"},
        headers=headers,
    )
    assert resp.status_code == 200

    resp = await c.get("/api/cards/")
    assert resp.status_code == 200
    cards_by_id = {c_["card_id"]: c_ for c_ in resp.json()}
    # Both mixed-case entries must be rewritten to the new (canonical) name.
    assert cards_by_id["card-lower"]["content_path"] == "Maerchen"
    assert cards_by_id["card-lower-track"]["content_path"] == "Maerchen/track01.mp3"


@pytest.mark.asyncio
async def test_rename_folder_updates_backslash_references(client, tmp_path: Path):
    """DB entries carrying Windows-style backslashes (e.g. from legacy backup
    imports) are migrated by the rename and normalised to forward slashes."""
    import aiosqlite

    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}
    media_root = tmp_path / "media"
    _seed_folder(media_root, "Hoerspiele", tracks=2)

    # Inject a card directly so we can force a backslash path (the API
    # normalises, but a restored backup from a legacy system could carry
    # such values).
    db: aiosqlite.Connection = c._transport.app.state.db_manager.connection
    await db.execute(
        "INSERT INTO cards (card_id, name, content_type, content_path) "
        "VALUES (?, ?, ?, ?)",
        ("card-bs", "Backslash", "folder", "Hoerspiele\\track01.mp3"),
    )
    await db.commit()

    resp = await c.put(
        "/api/library/folders/Hoerspiele",
        json={"new_name": "Maerchen"},
        headers=headers,
    )
    assert resp.status_code == 200

    resp = await c.get("/api/cards/")
    assert resp.status_code == 200
    cards_by_id = {c_["card_id"]: c_ for c_ in resp.json()}
    # Migrated AND normalised to POSIX separator.
    assert cards_by_id["card-bs"]["content_path"] == "Maerchen/track01.mp3"


@pytest.mark.asyncio
async def test_rename_folder_rollback_on_sql_failure(client, tmp_path: Path, monkeypatch):
    """When the DB update raises, the filesystem rename must be rolled back."""
    from core.routers import library as lib_router

    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}
    media_root = tmp_path / "media"
    _seed_folder(media_root, "Hoerspiele", tracks=1)

    async def boom(*_args, **_kwargs):
        raise RuntimeError("simulated sql failure")

    monkeypatch.setattr(lib_router, "_update_path_references", boom)

    resp = await c.put(
        "/api/library/folders/Hoerspiele",
        json={"new_name": "Maerchen"},
        headers=headers,
    )
    assert resp.status_code == 500
    # Filesystem must still show the old folder (rollback).
    assert (media_root / "Hoerspiele").is_dir()
    assert not (media_root / "Maerchen").exists()


@pytest.mark.asyncio
async def test_rename_folder_blocked_while_folder_playing(client, tmp_path: Path):
    """Rename is refused while the dispatcher's logical source is this folder.

    Uses the playback dispatcher's ``current_source`` (semantic) rather than
    matching the MPD file URI — the latter is a coincidence, the former is
    the actual source of truth.
    """
    from core.schemas.common import ContentType

    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}
    media_root = tmp_path / "media"
    _seed_folder(media_root, "Hoerspiele", tracks=1)

    dispatcher = c._transport.app.state.playback_dispatcher
    dispatcher.set_source(ContentType.FOLDER, "Hoerspiele")

    try:
        resp = await c.put(
            "/api/library/folders/Hoerspiele",
            json={"new_name": "Maerchen"},
            headers=headers,
        )
        assert resp.status_code == 409
        assert "abgespielt" in resp.json()["detail"].lower()
        # Dir untouched
        assert (media_root / "Hoerspiele").is_dir()
        assert not (media_root / "Maerchen").exists()
    finally:
        dispatcher.clear_source()


@pytest.mark.asyncio
async def test_rename_folder_allowed_while_stream_playing(client, tmp_path: Path):
    """A stream source must not block a folder rename."""
    from core.schemas.common import ContentType

    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}
    media_root = tmp_path / "media"
    _seed_folder(media_root, "Hoerspiele", tracks=1)

    dispatcher = c._transport.app.state.playback_dispatcher
    # Stream happens to contain the folder name in its URL — must not block.
    dispatcher.set_source(ContentType.STREAM, "http://example.com/Hoerspiele/live.mp3")

    try:
        resp = await c.put(
            "/api/library/folders/Hoerspiele",
            json={"new_name": "Maerchen"},
            headers=headers,
        )
        assert resp.status_code == 200
        assert (media_root / "Maerchen").is_dir()
        assert not (media_root / "Hoerspiele").exists()
    finally:
        dispatcher.clear_source()


@pytest.mark.asyncio
async def test_rename_folder_allowed_while_other_folder_playing(client, tmp_path: Path):
    """A folder source pointing elsewhere must not block an unrelated rename."""
    from core.schemas.common import ContentType

    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}
    media_root = tmp_path / "media"
    _seed_folder(media_root, "Hoerspiele", tracks=1)
    _seed_folder(media_root, "Musik", tracks=1)

    dispatcher = c._transport.app.state.playback_dispatcher
    dispatcher.set_source(ContentType.FOLDER, "Musik")

    try:
        resp = await c.put(
            "/api/library/folders/Hoerspiele",
            json={"new_name": "Maerchen"},
            headers=headers,
        )
        assert resp.status_code == 200
        assert (media_root / "Maerchen").is_dir()
        assert not (media_root / "Hoerspiele").exists()
        assert (media_root / "Musik").is_dir()
    finally:
        dispatcher.clear_source()


# --- Post-review regression tests (K-1, K-3, M6 proper OOM check) ---

@pytest.mark.asyncio
async def test_system_hardware_masks_ssid_when_sealed(client):
    """K-1: /system/hardware must also drop LAN-identifying wifi fields."""
    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    auth_svc.set_setup_complete(True)

    resp = await c.get("/api/system/hardware")
    assert resp.status_code == 200
    wifi = resp.json().get("wifi", {})
    # Whatever the mock reports, SSID/IP must be wiped for anonymous callers
    assert wifi.get("ssid") == ""
    assert wifi.get("ip") == ""


@pytest.mark.asyncio
async def test_system_hardware_full_wifi_for_parent(client):
    """K-1: PARENT token still gets the full wifi payload."""
    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    auth_svc.set_setup_complete(True)
    result = await auth_svc.login("1234")
    headers = {"Authorization": f"Bearer {result['token']}"}

    resp = await c.get("/api/system/hardware", headers=headers)
    assert resp.status_code == 200
    wifi = resp.json().get("wifi", {})
    # Keys present — values depend on the mock
    assert "ssid" in wifi
    assert "ip" in wifi


@pytest.mark.asyncio
async def test_config_delete_rejects_non_whitelisted_keys(client):
    """K-3: DELETE must respect the same whitelist as PUT."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}

    # Non-whitelisted backend key — parent token must NOT be able to delete it
    resp = await c.delete("/api/config/audio.device", headers=headers)
    assert resp.status_code == 400
    # Same reasoning as the PUT case: the detail is shown to the parent.
    detail = resp.json()["detail"]
    assert "not writeable" not in detail.lower()
    assert "audio.device" not in detail


@pytest.mark.asyncio
async def test_config_delete_allows_whitelisted_keys(client):
    """K-3: legitimate config deletes still work."""
    c, auth_svc = client
    # Seed a whitelisted key so DELETE has something to find
    app_config = c._transport.app.state.config_service  # type: ignore[attr-defined]
    await app_config.set("player.max_volume", 80)

    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}
    resp = await c.delete("/api/config/player.max_volume", headers=headers)
    assert resp.status_code == 200


def test_sanitize_filename_strips_backslashes_and_nulls() -> None:
    """W-4: both upload endpoints must use the same sanitiser."""
    from core.routers.library import _sanitize_filename

    # Windows-style path on a Linux runtime
    assert _sanitize_filename(r"C:\Users\attacker\evil.mp3") == "evil.mp3"
    # Null byte injection
    assert _sanitize_filename("clean\x00suffix.mp3") == "cleansuffix.mp3"
    # Forward-slash parent traversal
    assert _sanitize_filename("../../etc/passwd") == "passwd"
    # Harmless name passes through
    assert _sanitize_filename("Track 01.mp3") == "Track 01.mp3"


# --- F7: no-store Cache-Control on update + status endpoints ---


def _assert_no_store(resp) -> None:
    cc = resp.headers.get("cache-control", "").lower()
    assert "no-store" in cc, f"Cache-Control missing no-store: {cc!r}"
    assert "no-cache" in cc, f"Cache-Control missing no-cache: {cc!r}"
    assert "must-revalidate" in cc, f"Cache-Control missing must-revalidate: {cc!r}"


@pytest.mark.asyncio
async def test_update_check_has_no_store_header(client):
    """F7: /api/system/update/check must forbid proxy/PWA caching — a stale
    'no update available' response is a downgrade-attack vector."""
    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}

    resp = await c.get("/api/system/update/check", headers=headers)
    # Handler might 500 if git isn't available in the test environment, but
    # the dependency has already set the header by then — that's the point.
    _assert_no_store(resp)


@pytest.mark.asyncio
async def test_update_apply_has_no_store_header(client):
    """F7: POST /api/system/update/apply — header set even on 403 (no expert
    auth in this path). The `_NoStoreRoute(APIRoute)` wrapper stamps the
    Cache-Control header on the outgoing response even in the
    HTTPException path, because FastAPI's ExceptionMiddleware would
    otherwise build a generic JSONResponse without our headers."""
    c, auth_svc = client
    # Set both PINs so tier check actually rejects; we get 403, but the
    # _NoStoreRoute wrapper still stamps Cache-Control on the 403 response.
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    await auth_svc.set_pin(AuthTier.EXPERT, "9999")
    result = await auth_svc.login("1234")  # PARENT token — not enough
    headers = {"Authorization": f"Bearer {result['token']}"}

    resp = await c.post("/api/system/update/apply", headers=headers)
    assert resp.status_code == 403
    _assert_no_store(resp)


@pytest.mark.asyncio
async def test_system_info_has_no_store_header(client):
    """F7 follow-up: hardware/status endpoints return LAN-sensitive and
    transient data (IP, hostname, storage free) — never cache."""
    c, _ = client
    resp = await c.get("/api/system/info")
    assert resp.status_code == 200
    _assert_no_store(resp)


@pytest.mark.asyncio
async def test_system_health_has_no_store_header(client):
    """F7 follow-up: stale health data could hide a failing audio output
    or a depleted SD card — must not be served from caches."""
    c, _ = client
    resp = await c.get("/api/system/health")
    assert resp.status_code == 200
    _assert_no_store(resp)


# --- F2: confirm-complete token guard ---


@pytest.mark.asyncio
async def test_confirm_complete_without_token_rejected(client, tmp_path, monkeypatch):
    """/confirm-complete must reject requests that don't carry a token."""
    from core.services import wifi_service as ws_mod

    c, _ = client
    # Point the module-level marker at a tmp path that does NOT yet exist,
    # so the 409 guard doesn't trip before the token guard runs.
    marker = tmp_path / "marker" / ".setup-complete"
    monkeypatch.setattr(ws_mod.WifiService, "SETUP_COMPLETE_MARKER", marker)
    ws_mod.clear_confirm_tokens()

    resp = await c.post("/api/setup/confirm-complete", json={})
    assert resp.status_code == 403
    assert "Token" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_confirm_complete_with_fresh_token_accepted(
    client, tmp_path, monkeypatch
):
    """A fresh token from /test-wifi must let /confirm-complete finalize."""
    from unittest.mock import AsyncMock
    from core.services import wifi_service as ws_mod

    c, auth_svc = client
    # PIN gate: online completion now requires a parent PIN (HIGH-2).
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    marker = tmp_path / "marker" / ".setup-complete"
    monkeypatch.setattr(ws_mod.WifiService, "SETUP_COMPLETE_MARKER", marker)
    monkeypatch.setattr(
        c._transport.app.state.connectivity_monitor, "start", AsyncMock()
    )
    ws_mod.clear_confirm_tokens()

    # Probe in mock mode issues a real token.
    resp = await c.post(
        "/api/setup/test-wifi",
        json={"ssid": "HomeWiFi", "password": "pw"},
    )
    assert resp.status_code == 200
    token = resp.json()["token"]
    assert isinstance(token, str) and token

    # Echo the token back — /confirm-complete accepts + finalizes.
    resp = await c.post(
        "/api/setup/confirm-complete",
        json={"token": token},
    )
    assert resp.status_code == 200
    assert marker.exists()

    # no-cors retry safety: a second call with the marker present reports
    # success, not a 500 / error-loop. The marker guard short-circuits before
    # the token machinery and only re-drives outstanding tail work.
    resp = await c.post(
        "/api/setup/confirm-complete",
        json={"token": token},
    )
    assert resp.status_code == 200
    assert resp.json()["already_complete"] is True


@pytest.mark.asyncio
async def test_confirm_complete_token_in_query_param(client, tmp_path, monkeypatch):
    """Token passed via ?token= query string is equally accepted."""
    from unittest.mock import AsyncMock
    from core.services import wifi_service as ws_mod

    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    marker = tmp_path / "marker" / ".setup-complete"
    monkeypatch.setattr(ws_mod.WifiService, "SETUP_COMPLETE_MARKER", marker)
    monkeypatch.setattr(
        c._transport.app.state.connectivity_monitor, "start", AsyncMock()
    )
    ws_mod.clear_confirm_tokens()

    resp = await c.post(
        "/api/setup/test-wifi",
        json={"ssid": "x", "password": "y"},
    )
    token = resp.json()["token"]

    resp = await c.post(f"/api/setup/confirm-complete?token={token}")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_confirm_complete_bad_token_rejected(client, tmp_path, monkeypatch):
    """Unknown/expired tokens produce 403, not 500."""
    from core.services import wifi_service as ws_mod

    c, _ = client
    marker = tmp_path / "marker" / ".setup-complete"
    monkeypatch.setattr(ws_mod.WifiService, "SETUP_COMPLETE_MARKER", marker)
    ws_mod.clear_confirm_tokens()

    resp = await c.post(
        "/api/setup/confirm-complete",
        json={"token": "not-a-real-token"},
    )
    assert resp.status_code == 403


# --- F4: /wifi/connect no longer tears down the AP ---


@pytest.mark.asyncio
async def test_wifi_connect_routes_to_probe(client, tmp_path, monkeypatch):
    """Legacy /wifi/connect must go through probe_home_wifi, not a real
    nmcli-connect. Verified by observing the returned `token` key — the
    old `setup_wifi` path never exposed one."""
    from core.services import wifi_service as ws_mod

    c, _ = client
    marker = tmp_path / "marker" / ".setup-complete"
    monkeypatch.setattr(ws_mod.WifiService, "SETUP_COMPLETE_MARKER", marker)
    ws_mod.clear_confirm_tokens()

    resp = await c.post(
        "/api/setup/wifi/connect",
        json={"ssid": "HomeWiFi", "password": "pw"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert isinstance(body.get("token"), str)


# --- F12: reset accessible without auth during onboarding ---


@pytest.mark.asyncio
async def test_reset_without_auth_allowed_before_expert_pin(client):
    """Before EXPERT has a PIN, /reset is an escape hatch with no auth."""
    c, _ = client
    resp = await c.post("/api/setup/reset")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_reset_accepts_hardware_mode_and_rejects_unknown(client):
    c, _ = client
    resp = await c.post("/api/setup/reset", json={"mode": "hardware"})
    assert resp.status_code == 200
    assert (await c.get("/api/setup/status")).json()["mode"] == "hardware"
    assert (await c.post("/api/setup/reset", json={"mode": "bogus"})).status_code == 422


@pytest.mark.asyncio
async def test_reset_requires_expert_once_pin_set(client):
    """Once EXPERT has a PIN, /reset is expert-locked again."""
    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.EXPERT, "9999")
    resp = await c.post("/api/setup/reset")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_reset_denied_on_completed_box_without_expert_pin(client):
    """A finished box must not be resettable by an unauthenticated LAN caller.

    The expert PIN is optional, so gating reset on "is an expert PIN set?"
    left every box whose owner skipped it wide open: reset marks setup
    incomplete again, which re-opens /recovery-wifi and hands out the
    recovery AP password in cleartext.
    """
    c, auth_svc = client
    auth_svc.set_setup_complete(True)
    resp = await c.post("/api/setup/reset")
    assert resp.status_code == 403


# --- Cancel-probe endpoint ---


@pytest.mark.asyncio
async def test_cancel_probe_returns_ok(client, tmp_path, monkeypatch):
    """/cancel-probe is idempotent and doesn't require auth or a token."""
    from core.services import wifi_service as ws_mod

    c, _ = client
    marker = tmp_path / "marker" / ".setup-complete"
    monkeypatch.setattr(ws_mod.WifiService, "SETUP_COMPLETE_MARKER", marker)

    resp = await c.post("/api/setup/cancel-probe")
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}


# --- Home-WiFi switch (single radio: AP stops, background task, poll result) ---


async def _wait_switch_done(wifi) -> None:
    task = wifi._switch_task
    assert task is not None
    await task


@pytest.mark.asyncio
async def test_wifi_switch_requires_pin_and_leaves_ap_untouched(
    client, tmp_path, monkeypatch
):
    from core.services import wifi_service as ws_mod

    c, _auth = client
    monkeypatch.setattr(
        ws_mod.WifiService, "SETUP_COMPLETE_MARKER", tmp_path / ".setup-complete"
    )
    wifi = c._transport.app.state.wifi_service
    resp = await c.post(
        "/api/setup/wifi/switch", json={"ssid": "HomeWiFi", "password": "password1"}
    )
    assert resp.status_code == 400
    assert wifi.switch_result()["state"] == "idle"


@pytest.mark.asyncio
async def test_wifi_switch_rejects_invalid_psk_length(client):
    c, _auth = client
    resp = await c.post(
        "/api/setup/wifi/switch", json={"ssid": "HomeWiFi", "password": "short"}
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_wifi_switch_success_finalizes_setup(client, tmp_path, monkeypatch):
    from unittest.mock import AsyncMock
    from core.services import wifi_service as ws_mod

    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    marker = tmp_path / "marker" / ".setup-complete"
    monkeypatch.setattr(ws_mod.WifiService, "SETUP_COMPLETE_MARKER", marker)
    app = c._transport.app
    monkeypatch.setattr(app.state.connectivity_monitor, "start", AsyncMock())
    wifi = app.state.wifi_service
    speak = AsyncMock()
    monkeypatch.setattr("core.services.address_announcer.announce_address", speak)

    resp = await c.post(
        "/api/setup/wifi/switch", json={"ssid": "HomeWiFi", "password": "password1"}
    )
    assert resp.status_code == 202
    await _wait_switch_done(wifi)

    # No way back to the setup network: the box finalizes and speaks its address.
    result = (await c.get("/api/setup/wifi/switch-result")).json()
    assert result["state"] == "ok" and result["ip"]
    speak.assert_awaited_once_with(result["ip"], app.state.player_service.pause)
    assert marker.exists()
    assert app.state.setup_wizard.is_complete is True


@pytest.mark.asyncio
async def test_wifi_switch_failure_restores_ap_and_reports_error(
    client, tmp_path, monkeypatch
):
    from unittest.mock import AsyncMock
    from core.services import wifi_service as ws_mod

    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    marker = tmp_path / "marker" / ".setup-complete"
    monkeypatch.setattr(ws_mod.WifiService, "SETUP_COMPLETE_MARKER", marker)
    wifi = c._transport.app.state.wifi_service
    monkeypatch.setattr(
        wifi,
        "probe_home_wifi",
        AsyncMock(return_value={"ok": False, "error": "Das WLAN-Passwort ist falsch."}),
    )
    restore = AsyncMock()
    monkeypatch.setattr(wifi, "_restore_setup_ap", restore)
    speak = AsyncMock()
    monkeypatch.setattr("core.services.address_announcer.announce_failure", speak)

    resp = await c.post(
        "/api/setup/wifi/switch", json={"ssid": "HomeWiFi", "password": "password1"}
    )
    assert resp.status_code == 202
    await _wait_switch_done(wifi)

    result = (await c.get("/api/setup/wifi/switch-result")).json()
    assert result["state"] == "failed"
    assert result["error"] == "Das WLAN-Passwort ist falsch."
    restore.assert_awaited_once()
    speak.assert_awaited_once()
    assert not marker.exists()


@pytest.mark.asyncio
async def test_wifi_switch_rejects_second_call_while_running(
    client, tmp_path, monkeypatch
):
    import asyncio
    from core.services import wifi_service as ws_mod

    c, auth_svc = client
    monkeypatch.setattr(
        ws_mod.WifiService, "SETUP_COMPLETE_MARKER", tmp_path / ".setup-complete"
    )
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    wifi = c._transport.app.state.wifi_service
    blocker = asyncio.create_task(asyncio.sleep(60))
    monkeypatch.setattr(wifi, "_switch_task", blocker)
    try:
        resp = await c.post(
            "/api/setup/wifi/switch",
            json={"ssid": "HomeWiFi", "password": "password1"},
        )
        assert resp.status_code == 409
    finally:
        blocker.cancel()


@pytest.mark.asyncio
async def test_play_urls_rejects_empty_and_bad_index(client):
    """Empty queue / out-of-range index must be a clean 400, never a 500."""
    c, _ = client
    resp = await c.post("/api/player/play-urls", json={"urls": [], "start_index": 0})
    assert resp.status_code == 400
    assert "Titel" in resp.json()["detail"]

    resp = await c.post(
        "/api/player/play-urls",
        json={"urls": ["http://a.example.com/a.mp3"], "start_index": 5},
    )
    assert resp.status_code == 400

    resp = await c.post(
        "/api/player/play-urls",
        json={"urls": ["http://a.example.com/a.mp3"], "start_index": -1},
    )
    assert resp.status_code == 400

    resp = await c.post("/api/player/play-folder", json={"path": "Hoerbuch", "start_index": -1})
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_playback_routes_stay_open_without_pin(client):
    """Playback is deliberately unauthenticated — the box must work for kids.

    Guards against "fixing" play-urls by adding a tier the UI never sends.
    """
    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    for path, body in (
        ("/api/player/play", None),
        ("/api/player/pause", None),
        ("/api/player/volume", {"volume": 30}),
        ("/api/player/play-urls", {"urls": ["http://a.example.com/a.mp3"], "start_index": 0}),
        ("/api/player/play-url", {"url": "http://a.example.com/live"}),
    ):
        resp = await c.post(path, json=body) if body else await c.post(path)
        assert resp.status_code != 403, f"{path} unexpectedly requires auth"
    # Contrast: configuration of an output does require the parent tier.
    resp = await c.post("/api/player/outputs/0", json={"enabled": True})
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_rename_rollback_keeps_concurrent_card_write(
    client, tmp_path: Path, monkeypatch
):
    """M-11: the rename's rollback must not ride on the shared connection.

    A card scan writing while the rename holds an open transaction used to
    share that transaction, so the scan's ``commit()`` published the
    half-applied path rewrite and the rename's ``rollback()`` came too late.
    """
    from core.routers import library as lib_router
    from core.services.card_service import CardMapping

    c, auth_svc = client
    token = await _get_token(auth_svc, AuthTier.PARENT)
    headers = {"Authorization": f"Bearer {token}"}
    media_root = tmp_path / "media"
    _seed_folder(media_root, "Hoerspiele", tracks=1)

    resp = await c.post(
        "/api/cards/",
        json={
            "card_id": "card-folder",
            "name": "Hoerspiele",
            "content_type": "folder",
            "content_path": "Hoerspiele",
        },
        headers=headers,
    )
    assert resp.status_code in (200, 201)

    card_svc = c._transport.app.state.card_service
    real_update = lib_router._update_path_references
    hold = asyncio.Event()

    async def update_then_hold_then_fail(db, old_name, new_name):
        await real_update(db, old_name, new_name)
        await hold.wait()  # keep the transaction open for the scan below
        raise RuntimeError("simulated sql failure")

    monkeypatch.setattr(lib_router, "_update_path_references", update_then_hold_then_fail)

    rename_task = asyncio.create_task(
        c.put(
            "/api/library/folders/Hoerspiele",
            json={"new_name": "Maerchen"},
            headers=headers,
        )
    )
    await asyncio.sleep(0.1)  # rename is now inside its transaction

    # A figure hits the reader meanwhile and the scan persists its mapping.
    scan_task = asyncio.create_task(
        card_svc.set_mapping(
            CardMapping(
                card_id="card-scanned",
                name="Neue Figur",
                content_type="folder",
                content_path="Hoerspiele",
            )
        )
    )
    await asyncio.sleep(0.1)

    hold.set()
    resp = await rename_task
    assert resp.status_code == 500
    await scan_task

    resp = await c.get("/api/cards/")
    assert resp.status_code == 200
    cards = {row["card_id"]: row for row in resp.json()}
    # The scan's own write survived the rename's rollback ...
    assert "card-scanned" in cards
    # ... and the rename was rolled back completely, not half-committed.
    assert cards["card-folder"]["content_path"] == "Hoerspiele"
    assert (media_root / "Hoerspiele").is_dir()
    assert not (media_root / "Maerchen").exists()


@pytest.mark.asyncio
async def test_first_expert_pin_needs_a_parent_login_after_setup(client):
    """Nobody on the LAN may claim the expert tier of a finished box."""
    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    await c.post("/api/setup/complete")  # finishes the wizard and seals auth

    anonymous = await c.post("/api/auth/pin", json={"tier": "expert", "pin": "9999"})
    assert anonymous.status_code == 403

    token = (await auth_svc.login("1234"))["token"]
    parent = await c.post(
        "/api/auth/pin",
        json={"tier": "expert", "pin": "9999"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert parent.status_code == 200


@pytest.mark.asyncio
async def test_parent_can_use_system_endpoints_without_expert_pin(client):
    """Without an expert PIN the parent login reaches the system endpoints."""
    c, auth_svc = client
    await auth_svc.set_pin(AuthTier.PARENT, "1234")
    auth_svc.set_setup_complete(True)
    token = (await auth_svc.login("1234"))["token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert (await c.post("/api/system/restart", headers=headers)).status_code != 403
    assert (await c.post("/api/system/restart")).status_code == 403


@pytest.mark.asyncio
async def test_reset_with_empty_json_body_still_resets(client):
    """Older clients POST with a JSON header and no body; that must stay a full reset."""
    c, _ = client
    resp = await c.post(
        "/api/setup/reset", content=b"", headers={"Content-Type": "application/json"}
    )
    assert resp.status_code == 200
    assert (await c.get("/api/setup/status")).json()["mode"] == "full"


@pytest.mark.asyncio
async def test_hardware_mode_closes_wifi_and_recovery_endpoints(client):
    c, _ = client
    await c.post("/api/setup/reset", json={"mode": "hardware"})
    assert (await c.get("/api/setup/recovery-wifi")).status_code == 403
    assert (
        await c.post("/api/setup/recovery-wifi", json={"ssid": "x", "password": "y" * 12})
    ).status_code == 403
    assert (
        await c.post("/api/setup/wifi/switch", json={"ssid": "x", "password": "y" * 12})
    ).status_code == 403
    await c.post("/api/setup/reset")
    assert (await c.get("/api/setup/recovery-wifi")).status_code == 200


@pytest.mark.asyncio
async def test_player_state_endpoint_carries_the_volume_limit(client):
    """The app reads this on load; the response schema once dropped fields silently."""
    c, _ = client
    resp = await c.get("/api/player/state")
    assert resp.status_code == 200
    assert "volume_limit" in resp.json()
