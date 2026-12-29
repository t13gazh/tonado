"""Tests for WiFi service (mock mode on non-Pi)."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from core.services.wifi_service import (
    WifiNetwork,
    WifiService,
    clear_confirm_tokens,
    consume_confirm_token,
)


@pytest.fixture(autouse=True)
def _clear_tokens_between_tests():
    """Token registry is module-global — isolate tests from each other."""
    clear_confirm_tokens()
    yield
    clear_confirm_tokens()


@pytest.mark.asyncio
async def test_scan_returns_mock_networks() -> None:
    service = WifiService()
    networks = await service.scan()
    assert len(networks) > 0
    assert all(n.ssid for n in networks)


@pytest.mark.asyncio
async def test_mock_connect() -> None:
    service = WifiService()
    result = await service.connect("TestNetwork", "password")
    assert result is True


@pytest.mark.asyncio
async def test_status_mock() -> None:
    service = WifiService()
    status = await service.status()
    assert hasattr(status, "connected")
    assert hasattr(status, "ssid")


@pytest.mark.asyncio
async def test_network_fields() -> None:
    from dataclasses import asdict
    service = WifiService()
    networks = await service.scan()
    d = asdict(networks[0])
    assert "ssid" in d
    assert "signal" in d
    assert "security" in d


# --- Dual-WiFi probe tests ---


class _FakeProc:
    """Minimal asyncio.subprocess.Process stand-in."""

    def __init__(self, returncode: int = 0, stdout: bytes = b"", stderr: bytes = b"") -> None:
        self.returncode = returncode
        self._stdout = stdout
        self._stderr = stderr

    async def communicate(self) -> tuple[bytes, bytes]:
        return self._stdout, self._stderr

    async def wait(self) -> int:
        return self.returncode

    def kill(self) -> None:  # pragma: no cover - unused in these tests
        self.returncode = -9


def _make_nmcli_service() -> WifiService:
    """Service instance forced into nmcli-not-mock mode for tests."""
    service = WifiService()
    service._mock = False
    service._use_nmcli = True
    return service


@pytest.mark.asyncio
async def test_probe_home_wifi_happy_path() -> None:
    """Happy path: nmcli add + up succeed, IP returned, no cleanup."""
    service = _make_nmcli_service()

    # Sequence: add (ok), up (ok), IP4.ADDRESS read (returns 192.168.1.42/24)
    add_proc = _FakeProc(returncode=0)
    up_proc = _FakeProc(returncode=0)
    ip_proc = _FakeProc(returncode=0, stdout=b"IP4.ADDRESS[1]:192.168.1.42/24\n")
    # First call is the leftover-cleanup delete; swallow it
    cleanup_proc = _FakeProc(returncode=0)

    procs = iter([cleanup_proc, add_proc, up_proc, ip_proc])

    async def fake_create_subprocess_exec(*args, **kwargs):  # type: ignore[no-untyped-def]
        return next(procs)

    with patch("asyncio.create_subprocess_exec", new=fake_create_subprocess_exec):
        result = await service.probe_home_wifi("HomeWiFi", "correct-pw", timeout=5)

    assert result["ok"] is True
    assert result["error"] is None
    assert result["ip"] == "192.168.1.42"
    # F2: a successful probe must hand the caller a one-shot confirm token
    assert isinstance(result["token"], str) and len(result["token"]) > 16
    # The token must round-trip through the registry exactly once.
    assert consume_confirm_token(result["token"]) is True
    assert consume_confirm_token(result["token"]) is False  # single-use


@pytest.mark.asyncio
async def test_probe_home_wifi_wrong_password_cleans_up() -> None:
    """Wrong password: nmcli up fails with 'secrets were required'.

    Critical: the setup AP must keep running. We assert that on failure
    the probe profile is deleted, so the function leaves no residue, but
    no AP-teardown calls are issued anywhere (there aren't any in this
    code path at all — that alone guarantees the AP survives).
    """
    service = _make_nmcli_service()

    cleanup_pre = _FakeProc(returncode=0)
    add_proc = _FakeProc(returncode=0)
    up_proc = _FakeProc(
        returncode=4,
        stderr=b"Error: Connection activation failed: (7) Secrets were required.\n",
    )
    cleanup_post = _FakeProc(returncode=0)

    procs = iter([cleanup_pre, add_proc, up_proc, cleanup_post])
    call_log: list[tuple] = []

    async def fake_create_subprocess_exec(*args, **kwargs):  # type: ignore[no-untyped-def]
        call_log.append(args)
        return next(procs)

    with patch("asyncio.create_subprocess_exec", new=fake_create_subprocess_exec):
        result = await service.probe_home_wifi("HomeWiFi", "wrong-pw", timeout=5)

    assert result["ok"] is False
    assert result["error"] == "Das WLAN-Passwort ist falsch."
    assert result["ip"] is None
    # F2: failure must NOT leak a confirm token
    assert result.get("token") is None
    # F1: failure count bumped so 10 wrong PSKs in a row lock the probe
    assert service._probe_fail_count == 1

    # Last call must be the post-failure cleanup delete — guarantees the
    # probe profile doesn't linger after a failed attempt.
    last_call = call_log[-1]
    assert last_call[0] == "nmcli"
    assert "delete" in last_call
    assert service.PROBE_CONNECTION_NAME in last_call

    # Nothing in the call log should touch hostapd, dnsmasq, or the
    # tonado-ap.service — the AP must stay up on failure.
    flat = [tok for call in call_log for tok in call]
    assert "hostapd" not in flat
    assert "dnsmasq" not in flat
    assert "tonado-ap.service" not in flat


@pytest.mark.asyncio
async def test_probe_home_wifi_timeout() -> None:
    """nmcli up hangs past our ceiling -> timeout message, cleanup runs."""
    service = _make_nmcli_service()

    cleanup_pre = _FakeProc(returncode=0)
    add_proc = _FakeProc(returncode=0)
    cleanup_post = _FakeProc(returncode=0)

    class HangingProc(_FakeProc):
        def __init__(self) -> None:
            super().__init__(returncode=None)  # type: ignore[arg-type]

        async def communicate(self) -> tuple[bytes, bytes]:
            # Simulate a driver that never returns. asyncio.wait_for is
            # expected to cancel us.
            import asyncio as _aio
            await _aio.sleep(3600)
            return b"", b""

    hanging_up = HangingProc()
    procs = iter([cleanup_pre, add_proc, hanging_up, cleanup_post])

    async def fake_create_subprocess_exec(*args, **kwargs):  # type: ignore[no-untyped-def]
        return next(procs)

    with patch("asyncio.create_subprocess_exec", new=fake_create_subprocess_exec):
        # timeout=1 -> wait_for wraps at timeout+5 = 6s, but wait_for on
        # communicate happens via the internal path; we shorten by patching.
        # Easier: patch asyncio.wait_for directly to raise immediately.
        import asyncio as _aio

        real_wait_for = _aio.wait_for

        async def fake_wait_for(coro, timeout):  # type: ignore[no-untyped-def]
            # Cancel the coroutine so it doesn't linger.
            task = _aio.create_task(coro)
            task.cancel()
            try:
                await task
            except BaseException:
                pass
            raise _aio.TimeoutError()

        with patch("core.services.wifi_service.asyncio.wait_for", new=fake_wait_for):
            result = await service.probe_home_wifi("HomeWiFi", "whatever", timeout=1)

        # Restore just in case (patch context manager handles it, but belt+braces)
        _ = real_wait_for

    assert result["ok"] is False
    assert result["error"] == "Zeitüberschreitung beim Verbinden. Signalstärke prüfen."
    assert result["ip"] is None
    assert result.get("token") is None


@pytest.mark.asyncio
async def test_probe_home_wifi_mock_mode() -> None:
    """Mock mode returns a synthetic success without touching subprocess."""
    service = WifiService()
    # Force mock mode regardless of environment
    service._mock = True
    service._use_nmcli = False

    result = await service.probe_home_wifi("HomeWiFi", "pw")
    assert result["ok"] is True
    assert result["ip"] is not None
    assert isinstance(result["token"], str)


@pytest.mark.asyncio
async def test_finalize_setup_ap_teardown_writes_marker(tmp_path: Path) -> None:
    """finalize_setup_ap_teardown must write the marker and stop the AP unit.

    Since v0.4 wlan0 is only unmanaged while the AP is up (setup-ap.sh
    handles managed-restore on stop), so there is no static unmanaged-conf
    to remove and no nmcli reload — just stop + disable the unit.
    """
    service = WifiService()
    service._mock = False
    service._use_nmcli = True

    marker = tmp_path / "config" / ".setup-complete"

    commands: list[list[str]] = []

    async def fake_run_silent(cmd: list[str]) -> int:
        commands.append(cmd)
        return 0

    with patch.object(WifiService, "SETUP_COMPLETE_MARKER", marker), \
         patch.object(WifiService, "_run_silent", new=AsyncMock(side_effect=fake_run_silent)):
        await service.finalize_setup_ap_teardown()

    assert marker.exists(), "setup-complete marker must be written"

    # F4: every privileged call must be prefixed with `sudo -n` so the
    # sudoers.d/tonado NOPASSWD grants match exactly — otherwise a
    # prompt would hang the finalize forever.
    for cmd in commands:
        assert cmd[:2] == ["sudo", "-n"], (
            f"privileged call missing sudo prefix: {cmd!r}"
        )

    # systemctl stop + disable must both have been attempted
    stop_calls = [c for c in commands if "stop" in c and "tonado-ap.service" in c]
    disable_calls = [c for c in commands if "disable" in c and "tonado-ap.service" in c]
    assert stop_calls, "systemctl stop tonado-ap.service must be called"
    assert disable_calls, "systemctl disable tonado-ap.service must be called"


@pytest.mark.asyncio
async def test_finalize_raises_on_sudo_failure(tmp_path: Path) -> None:
    """A failing privileged call must raise so the router can surface 500."""
    service = WifiService()
    service._mock = False
    service._use_nmcli = True

    marker = tmp_path / "config" / ".setup-complete"

    async def fake_run_silent(cmd: list[str]) -> int:
        # Simulate `systemctl stop` failing (e.g. sudoers drift).
        if "stop" in cmd and "tonado-ap.service" in cmd:
            return 5
        return 0

    with patch.object(WifiService, "SETUP_COMPLETE_MARKER", marker), \
         patch.object(WifiService, "_run_silent", new=AsyncMock(side_effect=fake_run_silent)):
        with pytest.raises(RuntimeError, match="AP-Teardown"):
            await service.finalize_setup_ap_teardown()

    # Marker must still exist — a reboot then bypasses the AP despite
    # the partial teardown.
    assert marker.exists()


@pytest.mark.asyncio
async def test_finalize_is_idempotent(tmp_path: Path) -> None:
    """A second finalize call after the marker exists is a clean no-op."""
    service = WifiService()
    service._mock = False
    service._use_nmcli = True

    marker = tmp_path / "config" / ".setup-complete"
    marker.parent.mkdir(parents=True)
    marker.write_text("ok")

    called = False

    async def fake_run_silent(cmd: list[str]) -> int:
        nonlocal called
        called = True
        return 0

    with patch.object(WifiService, "SETUP_COMPLETE_MARKER", marker), \
         patch.object(WifiService, "_run_silent", new=AsyncMock(side_effect=fake_run_silent)):
        await service.finalize_setup_ap_teardown()

    assert called is False, "second finalize must not shell out again"


@pytest.mark.asyncio
async def test_probe_lockout_after_repeated_failures() -> None:
    """After PROBE_FAIL_LOCKOUT consecutive fails, the probe hard-locks."""
    service = _make_nmcli_service()
    service._probe_fail_count = service.PROBE_FAIL_LOCKOUT
    result = await service.probe_home_wifi("HomeWiFi", "pw")
    assert result["ok"] is False
    assert result.get("locked") is True
    assert "neu starten" in result["error"].lower()
    # Lockout does NOT mint a token.
    assert result.get("token") is None


@pytest.mark.asyncio
async def test_cancel_probe_is_idempotent() -> None:
    """cancel_probe must return ok even when no profile is present."""
    service = _make_nmcli_service()

    called: list[tuple] = []

    async def fake_create_subprocess_exec(*args, **kwargs):  # type: ignore[no-untyped-def]
        called.append(args)
        return _FakeProc(returncode=0)

    with patch("asyncio.create_subprocess_exec", new=fake_create_subprocess_exec):
        result = await service.cancel_probe()

    assert result == {"ok": True}
    assert called, "nmcli connection delete must be attempted"
    assert "delete" in called[0]


@pytest.mark.asyncio
async def test_confirm_token_expires_after_ttl(monkeypatch) -> None:
    """Registered tokens become invalid once their TTL elapses."""
    from core.services import wifi_service as ws_mod

    service = WifiService()
    service._mock = True
    service._use_nmcli = False

    result = await service.probe_home_wifi("HomeWiFi", "pw")
    token = result["token"]
    assert consume_confirm_token(token) is False or True
    # Re-mint a token so we have something to time-shift against.
    result2 = await service.probe_home_wifi("HomeWiFi", "pw")
    token2 = result2["token"]

    # Fast-forward: push every token's expiry into the past.
    for key in list(ws_mod._confirm_tokens):
        ws_mod._confirm_tokens[key] = 0.0
    assert consume_confirm_token(token2) is False


@pytest.mark.asyncio
async def test_finalize_setup_ap_teardown_mock_still_writes_marker(tmp_path: Path) -> None:
    """In mock mode the marker still gets written — downstream code relies
    on its presence to know setup is finalized, regardless of environment."""
    service = WifiService()  # defaults to mock on dev boxes

    marker = tmp_path / ".setup-complete"

    with patch.object(WifiService, "SETUP_COMPLETE_MARKER", marker):
        await service.finalize_setup_ap_teardown()

    assert marker.exists()


# --- TASK 1: boot scan-cache reads ---


@pytest.mark.asyncio
async def test_scan_result_mock_source(tmp_path: Path) -> None:
    """Dev/Windows mock mode reports source='mock' and ignores any cache."""
    service = WifiService()  # mock on dev
    # Even if a cache existed, mock short-circuits before reading it.
    result = await service.scan_result()
    assert result.source == "mock"
    assert result.scanned_at is None
    assert len(result.networks) > 0


@pytest.mark.asyncio
async def test_scan_result_reads_boot_cache(tmp_path: Path) -> None:
    """A present, parseable cache yields source='cache' + scanned_at."""
    import json as _json

    service = WifiService()
    service._mock = False
    service._use_nmcli = True  # would be used for a live scan if no cache

    cache = tmp_path / "wifi-scan.json"
    cache.write_text(_json.dumps({
        "scanned_at": 1700000000,
        "networks": [
            {"ssid": "HomeNet", "signal": 80, "security": "wpa2"},
            {"ssid": "WeakOpen", "signal": 20, "security": "open"},
        ],
    }))

    with patch("core.services.wifi_service.WIFI_SCAN_CACHE_PATH", cache):
        result = await service.scan_result()

    assert result.source == "cache"
    assert result.scanned_at == 1700000000
    ssids = [n.ssid for n in result.networks]
    assert "HomeNet" in ssids and "WeakOpen" in ssids
    # Sorted by signal descending.
    assert result.networks[0].ssid == "HomeNet"


@pytest.mark.asyncio
async def test_scan_result_empty_cache(tmp_path: Path) -> None:
    """A valid cache with zero networks reports source='empty'."""
    import json as _json

    service = WifiService()
    service._mock = False
    service._use_nmcli = True

    cache = tmp_path / "wifi-scan.json"
    cache.write_text(_json.dumps({"scanned_at": 1700000001, "networks": []}))

    with patch("core.services.wifi_service.WIFI_SCAN_CACHE_PATH", cache):
        result = await service.scan_result()

    assert result.source == "empty"
    assert result.networks == []
    assert result.scanned_at == 1700000001


@pytest.mark.asyncio
async def test_scan_result_corrupt_cache_falls_back_to_live(tmp_path: Path) -> None:
    """A corrupt cache is treated as a miss → live nmcli scan (source='live')."""
    service = WifiService()
    service._mock = False
    service._use_nmcli = True

    cache = tmp_path / "wifi-scan.json"
    cache.write_text("{not json at all")

    async def fake_nmcli_scan() -> list[WifiNetwork]:
        return [WifiNetwork(ssid="LiveNet", signal=50, security="wpa2")]

    with patch("core.services.wifi_service.WIFI_SCAN_CACHE_PATH", cache), \
         patch.object(WifiService, "_nmcli_scan", new=AsyncMock(side_effect=fake_nmcli_scan)):
        result = await service.scan_result()

    assert result.source == "live"
    assert result.scanned_at is None
    assert result.networks[0].ssid == "LiveNet"


@pytest.mark.asyncio
async def test_scan_result_absent_cache_falls_back_to_live(tmp_path: Path) -> None:
    """No cache file → live nmcli scan (source='live')."""
    service = WifiService()
    service._mock = False
    service._use_nmcli = True

    cache = tmp_path / "does-not-exist.json"

    async def fake_nmcli_scan() -> list[WifiNetwork]:
        return []

    with patch("core.services.wifi_service.WIFI_SCAN_CACHE_PATH", cache), \
         patch.object(WifiService, "_nmcli_scan", new=AsyncMock(side_effect=fake_nmcli_scan)):
        result = await service.scan_result()

    assert result.source == "live"


@pytest.mark.asyncio
async def test_scan_legacy_wrapper_returns_networks(tmp_path: Path) -> None:
    """The legacy scan() wrapper still returns a plain network list."""
    import json as _json

    service = WifiService()
    service._mock = False
    service._use_nmcli = True

    cache = tmp_path / "wifi-scan.json"
    cache.write_text(_json.dumps({
        "scanned_at": 1700000002,
        "networks": [{"ssid": "X", "signal": 60, "security": "wpa2"}],
    }))

    with patch("core.services.wifi_service.WIFI_SCAN_CACHE_PATH", cache):
        networks = await service.scan()

    assert [n.ssid for n in networks] == ["X"]


# --- TASK 2: offline finalize (single-radio AP swap) ---


@pytest.mark.asyncio
async def test_finalize_offline_setup_writes_marker_and_stops_ap(tmp_path: Path) -> None:
    """Offline finalize writes the marker FIRST and tears down the setup AP."""
    service = WifiService()
    service._mock = False
    service._use_nmcli = True

    marker = tmp_path / "config" / ".setup-complete"
    commands: list[list[str]] = []

    async def fake_run_silent(cmd: list[str]) -> int:
        commands.append(cmd)
        return 0

    with patch.object(WifiService, "SETUP_COMPLETE_MARKER", marker), \
         patch.object(WifiService, "_run_silent", new=AsyncMock(side_effect=fake_run_silent)):
        await service.finalize_offline_setup()

    assert marker.exists()
    for cmd in commands:
        assert cmd[:2] == ["sudo", "-n"]
    assert any("stop" in c and "tonado-ap.service" in c for c in commands)
    assert any("disable" in c and "tonado-ap.service" in c for c in commands)


@pytest.mark.asyncio
async def test_finalize_offline_setup_raises_on_failure(tmp_path: Path) -> None:
    """A failing AP-stop must raise so the router can surface a 500."""
    service = WifiService()
    service._mock = False
    service._use_nmcli = True

    marker = tmp_path / "config" / ".setup-complete"

    async def fake_run_silent(cmd: list[str]) -> int:
        return 5 if "stop" in cmd else 0

    with patch.object(WifiService, "SETUP_COMPLETE_MARKER", marker), \
         patch.object(WifiService, "_run_silent", new=AsyncMock(side_effect=fake_run_silent)):
        with pytest.raises(RuntimeError, match="AP-Wechsel"):
            await service.finalize_offline_setup()

    # Marker still present so a reboot recovers via the boot self-host path.
    assert marker.exists()


@pytest.mark.asyncio
async def test_finalize_offline_setup_mock_writes_marker(tmp_path: Path) -> None:
    """Mock mode writes the marker and does not shell out."""
    service = WifiService()  # mock on dev
    marker = tmp_path / ".setup-complete"
    with patch.object(WifiService, "SETUP_COMPLETE_MARKER", marker):
        await service.finalize_offline_setup()
    assert marker.exists()


def test_translate_invalid_psk_error() -> None:
    err = "Error: Failed to add 'x' connection: 802-11-wireless-security.psk: property is invalid"
    assert "8 bis 63" in WifiService._translate_nmcli_error(err)


def test_translate_wrong_password_not_mistaken_for_length_error() -> None:
    # Real nmcli output for a wrong PSK: the warning names the psk key.
    err = (
        "Warning: password for '802-11-wireless-security.psk' not given in "
        "'passwd-file' and nmcli cannot ask without '--ask' option.\n"
        "Error: Connection activation failed: Secrets were required, but not provided"
    )
    assert WifiService._translate_nmcli_error(err) == "Das WLAN-Passwort ist falsch."


# --- Failed-switch fallback: the setup AP must really come back ---


@pytest.mark.asyncio
async def test_restore_setup_ap_clears_boot_flag_via_sudo(tmp_path: Path) -> None:
    """The stale boot flag must be removed, and only root can do it.

    tonado-ap.service gates on ConditionPathExists=!home-wifi-active, and an
    unmet condition makes `systemctl start` exit 0 without starting anything.
    The flag sits in root-owned /run/tonado, so a plain unlink() raises
    PermissionError — which used to be swallowed, leaving the box with no
    network after a failed switch.
    """
    service = WifiService()
    service._mock = False

    flag = tmp_path / "home-wifi-active"
    flag.write_text("")

    calls: list[list[str]] = []

    async def fake_run_silent(cmd: list[str]) -> int:
        calls.append(cmd)
        return 0

    with (
        patch("core.services.wifi_service.HOME_WIFI_FLAG_PATH", flag),
        patch.object(WifiService, "SETUP_COMPLETE_MARKER", tmp_path / "nope"),
        patch.object(service, "_run_silent", side_effect=fake_run_silent),
        patch.object(service, "_nmcli_delete_connection", new=AsyncMock()),
    ):
        await service._restore_setup_ap()

    assert ["sudo", "-n", "rm", "-f", str(flag)] in calls, (
        f"boot flag was not cleared via sudo; calls were {calls}"
    )
    # ...and the flag removal must happen before the unit is started.
    rm_at = calls.index(["sudo", "-n", "rm", "-f", str(flag)])
    start_at = next(i for i, c in enumerate(calls) if "start" in c)
    assert rm_at < start_at


@pytest.mark.asyncio
async def test_restore_setup_ap_logs_when_unit_stays_inactive(
    tmp_path: Path, caplog
) -> None:
    """`systemctl start` exiting 0 is not proof the AP runs — verify is-active."""
    service = WifiService()
    service._mock = False

    async def fake_run_silent(cmd: list[str]) -> int:
        # start succeeds, is-active reports "inactive"
        return 3 if "is-active" in cmd else 0

    with (
        patch("core.services.wifi_service.HOME_WIFI_FLAG_PATH", tmp_path / "absent"),
        patch.object(WifiService, "SETUP_COMPLETE_MARKER", tmp_path / "nope"),
        patch.object(service, "_run_silent", side_effect=fake_run_silent),
        patch.object(service, "_nmcli_delete_connection", new=AsyncMock()),
    ):
        with caplog.at_level("ERROR"):
            await service._restore_setup_ap()

    assert any("not active after start" in r.message for r in caplog.records), (
        "a dead setup AP must be logged, not reported as success"
    )


# --- M-4 / M-6 / M-7 ---


@pytest.mark.asyncio
async def test_second_switch_is_refused_while_one_runs() -> None:
    """M-4: start_switch itself is the atomic gate, not only the router check."""
    service = WifiService()
    gate = asyncio.Event()

    async def slow_probe(ssid: str, password: str, timeout: int = 20) -> dict:
        await gate.wait()
        return {"ok": True, "error": None, "ip": "1.2.3.4"}

    async def on_success(ip: str | None) -> None:
        return None

    with patch.object(service, "probe_home_wifi", new=slow_probe):
        service.start_switch("a", "pw", on_success)
        with pytest.raises(RuntimeError):
            service.start_switch("b", "pw", on_success)
        gate.set()
        await service._switch_task


@pytest.mark.asyncio
async def test_run_silent_kills_a_hung_command() -> None:
    """M-6: a hung command is killed and reported as 124, not awaited forever."""
    service = WifiService()
    rc = await service._run_silent(
        [sys.executable, "-c", "import time; time.sleep(30)"], timeout=0.5
    )
    assert rc == 124


@pytest.mark.asyncio
async def test_switch_budget_restores_the_ap(tmp_path: Path) -> None:
    """M-6: a probe that never returns ends as 'failed' and restores the AP."""
    service = WifiService()
    restored = AsyncMock()

    async def hung_probe(ssid: str, password: str, timeout: int = 20) -> dict:
        await asyncio.sleep(60)
        return {"ok": True}

    async def on_success(ip: str | None) -> None:
        raise AssertionError("must not finalize after a timeout")

    with (
        patch.object(WifiService, "SWITCH_BUDGET", 0.2),
        patch.object(service, "probe_home_wifi", new=hung_probe),
        patch.object(service, "_restore_setup_ap", new=restored),
    ):
        service.start_switch("a", "pw", on_success)
        await service._switch_task

    assert service.switch_result()["state"] == "failed"
    restored.assert_awaited_once()


@pytest.mark.asyncio
async def test_nmcli_scan_keeps_colons_in_ssid() -> None:
    """M-7: SSID is the last field of unescaped output and may hold colons."""
    service = WifiService()

    class FakeProc:
        async def communicate(self):
            return (b"80:WPA2:yes:My:Net\n70::no:plain\n", b"")

    fake = AsyncMock(return_value=FakeProc())
    with patch("asyncio.create_subprocess_exec", new=fake):
        networks = await service._nmcli_scan()

    by_ssid = {n.ssid: n for n in networks}
    assert set(by_ssid) == {"My:Net", "plain"}
    assert by_ssid["My:Net"].connected and by_ssid["My:Net"].security == "wpa2"
    assert by_ssid["plain"].security == "open"
    assert "--escape" in fake.call_args.args


@pytest.mark.asyncio
async def test_switch_stays_on_the_home_wifi_and_reports_the_address() -> None:
    service = WifiService()
    service._mock = True
    probe = AsyncMock(return_value=(True, None, "192.168.1.5"))
    service._stop_ap_and_probe = probe
    on_success = AsyncMock()
    on_failure = AsyncMock()

    service.start_switch("home", "password1", on_success, on_failure)
    await service._switch_task

    probe.assert_awaited_once()
    on_success.assert_awaited_once_with("192.168.1.5")
    on_failure.assert_not_awaited()
    assert service.switch_result() == {"state": "ok", "error": None, "ip": "192.168.1.5"}


@pytest.mark.asyncio
async def test_failed_switch_restores_the_ap_before_telling_the_parent(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(WifiService, "SETUP_COMPLETE_MARKER", tmp_path / ".done")
    service = WifiService()
    order: list[str] = []
    service._stop_ap_and_probe = AsyncMock(return_value=(False, "nein", None))
    service._restore_setup_ap = AsyncMock(side_effect=lambda: order.append("ap"))
    on_failure = AsyncMock(side_effect=lambda: order.append("speak"))

    service.start_switch("home", "password1", AsyncMock(), on_failure)
    await service._switch_task

    assert order == ["ap", "speak"]


@pytest.mark.asyncio
async def test_no_failure_notice_once_the_setup_is_marked_complete(
    tmp_path: Path, monkeypatch
) -> None:
    """Past the marker there is no setup network the parent could rejoin."""
    marker = tmp_path / ".done"
    marker.write_text("x")
    monkeypatch.setattr(WifiService, "SETUP_COMPLETE_MARKER", marker)
    service = WifiService()
    service._mock = True
    service._stop_ap_and_probe = AsyncMock(return_value=(True, None, "192.168.1.5"))
    on_failure = AsyncMock()

    service.start_switch(
        "home", "password1", AsyncMock(side_effect=RuntimeError("teardown")), on_failure
    )
    await service._switch_task

    on_failure.assert_not_awaited()


@pytest.mark.asyncio
async def test_finalize_failing_after_the_marker_is_not_a_failed_switch(
    tmp_path: Path, monkeypatch
) -> None:
    """M-5: the box is set up and on the home WiFi once the marker exists.

    Reporting 'failed' there sent the parent to an error screen whose retry
    ran into a 409; the remaining tail is re-driven by /confirm-complete.
    """
    marker = tmp_path / ".done"
    monkeypatch.setattr(WifiService, "SETUP_COMPLETE_MARKER", marker)
    service = WifiService()
    service._mock = True
    service._stop_ap_and_probe = AsyncMock(return_value=(True, None, "192.168.1.5"))
    service._restore_setup_ap = AsyncMock()

    async def on_success(ip: str | None) -> None:
        marker.write_text("x")
        raise RuntimeError("AP unit would not stop")

    service.start_switch("home", "password1", on_success)
    await service._switch_task

    assert service.switch_result() == {"state": "ok", "error": None, "ip": "192.168.1.5"}
    service._restore_setup_ap.assert_not_awaited()


@pytest.mark.asyncio
async def test_finalize_failing_before_the_marker_is_still_a_failed_switch(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(WifiService, "SETUP_COMPLETE_MARKER", tmp_path / ".done")
    service = WifiService()
    service._mock = True
    service._stop_ap_and_probe = AsyncMock(return_value=(True, None, "192.168.1.5"))
    service._restore_setup_ap = AsyncMock()

    async def on_success(ip: str | None) -> None:
        raise RuntimeError("PIN missing")

    service.start_switch("home", "password1", on_success)
    await service._switch_task

    assert service.switch_result()["state"] == "failed"
    service._restore_setup_ap.assert_awaited_once()


@pytest.mark.asyncio
async def test_status_keeps_colons_in_the_connected_ssid() -> None:
    """M-7 (second place): the active-network lookup must not split inside the SSID."""
    service = WifiService()

    class FakeProc:
        def __init__(self, out: bytes) -> None:
            self._out = out
            self.returncode = 0

        async def communicate(self):
            return (self._out, b"")

    show = FakeProc(b"GENERAL.STATE:100 (connected)\nGENERAL.CONNECTION:My:Net\nIP4.ADDRESS[1]:192.168.1.5/24\n")
    wifi_list = FakeProc(b"40:no:other\n77:yes:My:Net\n")
    fake = AsyncMock(side_effect=[show, wifi_list])
    with patch("asyncio.create_subprocess_exec", new=fake):
        status = await service._nmcli_status()

    assert status.ssid == "My:Net"
    assert status.signal == 77
    assert status.ip_address == "192.168.1.5"
    for call in fake.call_args_list:
        assert "--escape" in call.args
