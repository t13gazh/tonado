"""Tests for the auth service."""

from pathlib import Path

import pytest

import asyncio
import contextlib
import hashlib
import threading
import time

from core.services import auth_service as auth_module
from core.services.auth_service import (
    _JWT_EXPIRE_HOURS,
    _PBKDF2_ROUNDS,
    AuthService,
    AuthTier,
)
from core.services.config_service import ConfigService


@pytest.fixture
async def auth_service(config_service: ConfigService) -> AuthService:
    service = AuthService(config_service)
    await service.start()
    return service


@pytest.mark.asyncio
async def test_no_pin_by_default(auth_service: AuthService) -> None:
    assert not await auth_service.is_pin_set(AuthTier.PARENT)
    assert not await auth_service.is_pin_set(AuthTier.EXPERT)


@pytest.mark.asyncio
async def test_set_and_verify_pin(auth_service: AuthService) -> None:
    await auth_service.set_pin(AuthTier.PARENT, "1234")
    assert await auth_service.is_pin_set(AuthTier.PARENT)
    assert await auth_service.verify_pin(AuthTier.PARENT, "1234")
    assert not await auth_service.verify_pin(AuthTier.PARENT, "wrong")


@pytest.mark.asyncio
async def test_remove_pin(auth_service: AuthService) -> None:
    await auth_service.set_pin(AuthTier.PARENT, "1234")
    await auth_service.remove_pin(AuthTier.PARENT)
    assert not await auth_service.is_pin_set(AuthTier.PARENT)
    # No PIN = always passes
    assert await auth_service.verify_pin(AuthTier.PARENT, "anything")


@pytest.mark.asyncio
async def test_login_parent(auth_service: AuthService) -> None:
    await auth_service.set_pin(AuthTier.PARENT, "1234")
    result = await auth_service.login("1234")
    assert result is not None
    assert result["tier"] == "parent"
    assert "token" in result


@pytest.mark.asyncio
async def test_login_expert(auth_service: AuthService) -> None:
    await auth_service.set_pin(AuthTier.EXPERT, "9999")
    result = await auth_service.login("9999")
    assert result is not None
    assert result["tier"] == "expert"


@pytest.mark.asyncio
async def test_login_wrong_pin(auth_service: AuthService) -> None:
    await auth_service.set_pin(AuthTier.PARENT, "1234")
    result = await auth_service.login("0000")
    assert result is None


@pytest.mark.asyncio
async def test_jwt_token_roundtrip(auth_service: AuthService) -> None:
    await auth_service.set_pin(AuthTier.PARENT, "1234")
    result = await auth_service.login("1234")
    assert result is not None

    claims = auth_service.verify_token(result["token"])
    assert claims is not None
    assert claims["tier"] == "parent"


@pytest.mark.asyncio
async def test_check_access_open(auth_service: AuthService) -> None:
    # Open tier always passes
    assert auth_service.check_access(None, AuthTier.OPEN)


@pytest.mark.asyncio
async def test_check_access_parent(auth_service: AuthService) -> None:
    await auth_service.set_pin(AuthTier.PARENT, "1234")
    result = await auth_service.login("1234")
    assert result is not None

    assert auth_service.check_access(result["token"], AuthTier.PARENT)
    assert not auth_service.check_access(None, AuthTier.PARENT)


@pytest.mark.asyncio
async def test_expert_has_parent_access(auth_service: AuthService) -> None:
    await auth_service.set_pin(AuthTier.EXPERT, "9999")
    result = await auth_service.login("9999")
    assert result is not None

    assert auth_service.check_access(result["token"], AuthTier.PARENT)
    assert auth_service.check_access(result["token"], AuthTier.EXPERT)


@pytest.mark.asyncio
async def test_invalid_token(auth_service: AuthService) -> None:
    assert auth_service.verify_token("garbage.token.here") is None
    # check_access with garbage token only fails when a PIN is set
    await auth_service.set_pin(AuthTier.PARENT, "1234")
    assert not auth_service.check_access("garbage", AuthTier.PARENT)


@pytest.mark.asyncio
async def test_pin_min_length(auth_service: AuthService) -> None:
    for bad in ("12", "12345", "abcd", "12 4"):
        with pytest.raises(ValueError, match="genau 4 Ziffern"):
            await auth_service.set_pin(AuthTier.PARENT, bad)


@pytest.mark.asyncio
async def test_check_access_bootstrap_open(auth_service: AuthService) -> None:
    """During initial setup no PIN is set — access must remain open."""
    assert auth_service.check_access(None, AuthTier.PARENT)
    assert auth_service.check_access(None, AuthTier.EXPERT)


@pytest.mark.asyncio
async def test_check_access_sealed_after_setup(auth_service: AuthService) -> None:
    """After setup completion the API must not fall open if a PIN is missing."""
    auth_service.set_setup_complete(True)
    assert not auth_service.check_access(None, AuthTier.PARENT)
    assert not auth_service.check_access(None, AuthTier.EXPERT)
    # Setting the PIN and logging in still works
    await auth_service.set_pin(AuthTier.PARENT, "1234")
    result = await auth_service.login("1234")
    assert result is not None
    assert auth_service.check_access(result["token"], AuthTier.PARENT)


@pytest.mark.asyncio
async def test_start_reads_setup_complete(config_service) -> None:
    """start() must hydrate _setup_complete from config so the seal survives restarts."""
    await config_service.set("setup.step", "completed")
    service = AuthService(config_service)
    await service.start()
    # No PIN set + setup completed → access must be denied
    assert not service.check_access(None, AuthTier.PARENT)


@pytest.mark.asyncio
async def test_jwt_expiry_is_short_lived(auth_service: AuthService) -> None:
    """M3: tokens live hours, not a full day — limits blast radius of a stolen phone."""
    await auth_service.set_pin(AuthTier.PARENT, "1234")
    result = await auth_service.login("1234")
    assert result is not None
    claims = auth_service.verify_token(result["token"])
    assert claims is not None
    assert _JWT_EXPIRE_HOURS <= 8, "token lifetime must stay short"
    # exp is within a few seconds of (now + lifetime)
    expected = int(time.time()) + _JWT_EXPIRE_HOURS * 3600
    assert abs(claims["exp"] - expected) < 5


@pytest.mark.asyncio
async def test_set_pin_rotates_secret_and_invalidates_tokens(auth_service: AuthService) -> None:
    """M3: changing a PIN must revoke any token that was issued before the change."""
    await auth_service.set_pin(AuthTier.PARENT, "1234")
    result = await auth_service.login("1234")
    assert result is not None
    old_token = result["token"]
    # Old token verifies now
    assert auth_service.verify_token(old_token) is not None

    # Parent changes PIN — typical response to a suspected compromise
    await auth_service.set_pin(AuthTier.PARENT, "5678")

    # Old token must no longer verify (secret was rotated)
    assert auth_service.verify_token(old_token) is None
    # New login with the new PIN works and produces a different token
    new_result = await auth_service.login("5678")
    assert new_result is not None
    assert new_result["token"] != old_token
    assert auth_service.verify_token(new_result["token"]) is not None


@pytest.mark.asyncio
async def test_setting_expert_pin_also_rotates_parent_tokens(auth_service: AuthService) -> None:
    """Rotation is global — a PIN change on either tier invalidates all sessions."""
    await auth_service.set_pin(AuthTier.PARENT, "1234")
    parent = await auth_service.login("1234")
    assert parent is not None

    await auth_service.set_pin(AuthTier.EXPERT, "9999")
    assert auth_service.verify_token(parent["token"]) is None


@pytest.mark.asyncio
async def test_remove_pin_rotates_secret(auth_service: AuthService) -> None:
    """W-3: removing a PIN is also a 'change the locks' event → old tokens must die."""
    await auth_service.set_pin(AuthTier.PARENT, "1234")
    login = await auth_service.login("1234")
    assert login is not None
    token = login["token"]
    assert auth_service.verify_token(token) is not None

    await auth_service.remove_pin(AuthTier.PARENT)
    assert auth_service.verify_token(token) is None


# --- M-1: PBKDF2 must not run on the event loop thread ---


def _pbkdf2_cost_seconds() -> float:
    """Wall time of one PBKDF2 derivation on this machine."""
    start = time.perf_counter()
    hashlib.pbkdf2_hmac("sha256", b"1234", b"salt", _PBKDF2_ROUNDS)
    return time.perf_counter() - start


async def _longest_loop_stall(coro) -> tuple[object, float]:
    """Await `coro` while a ticker coroutine measures event loop stalls.

    The ticker yields with sleep(0), so its own gaps are microseconds —
    any large gap means someone held the loop thread.
    """
    longest = 0.0

    async def ticker() -> None:
        nonlocal longest
        last = time.perf_counter()
        while True:
            await asyncio.sleep(0)
            now = time.perf_counter()
            longest = max(longest, now - last)
            last = now

    task = asyncio.create_task(ticker())
    await asyncio.sleep(0)  # let the ticker take its first measurement
    try:
        result = await coro
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
    return result, longest


@pytest.mark.asyncio
async def test_verify_pin_hashes_off_the_loop_thread(
    auth_service: AuthService, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M-1: the PBKDF2 round trip must happen in a worker thread."""
    await auth_service.set_pin(AuthTier.PARENT, "1234")

    loop_thread = threading.get_ident()
    seen: list[int] = []
    original = hashlib.pbkdf2_hmac

    def spy(*args, **kwargs):
        seen.append(threading.get_ident())
        return original(*args, **kwargs)

    monkeypatch.setattr(auth_module.hashlib, "pbkdf2_hmac", spy)
    assert await auth_service.verify_pin(AuthTier.PARENT, "1234")
    assert seen, "verify_pin did not derive a hash at all"
    assert all(ident != loop_thread for ident in seen)


@pytest.mark.asyncio
async def test_set_pin_hashes_off_the_loop_thread(
    auth_service: AuthService, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M-1: hashing on the write path costs the same as on the read path."""
    loop_thread = threading.get_ident()
    seen: list[int] = []
    original = hashlib.pbkdf2_hmac

    def spy(*args, **kwargs):
        seen.append(threading.get_ident())
        return original(*args, **kwargs)

    monkeypatch.setattr(auth_module.hashlib, "pbkdf2_hmac", spy)
    await auth_service.set_pin(AuthTier.PARENT, "1234")
    assert seen, "set_pin did not derive a hash at all"
    assert all(ident != loop_thread for ident in seen)


@pytest.mark.asyncio
async def test_login_does_not_freeze_the_event_loop(auth_service: AuthService) -> None:
    """M-1: playback keeps running while a PIN is being checked.

    A login checks both tiers, i.e. up to two derivations. Blocking the loop
    would stall every other coroutine for that whole time.
    """
    await auth_service.set_pin(AuthTier.EXPERT, "9999")
    await auth_service.set_pin(AuthTier.PARENT, "1234")
    budget = _pbkdf2_cost_seconds() / 2

    result, longest = await _longest_loop_stall(auth_service.login("1234"))
    assert result is not None and result["tier"] == "parent"
    assert longest < budget, (
        f"event loop stalled {longest * 1000:.1f} ms during login "
        f"(budget {budget * 1000:.1f} ms)"
    )


@pytest.mark.asyncio
async def test_set_pin_does_not_freeze_the_event_loop(auth_service: AuthService) -> None:
    """M-1: same for setting/changing a PIN — hashing costs the same there."""
    budget = _pbkdf2_cost_seconds() / 2
    _, longest = await _longest_loop_stall(auth_service.set_pin(AuthTier.PARENT, "1234"))
    assert longest < budget, (
        f"event loop stalled {longest * 1000:.1f} ms during set_pin "
        f"(budget {budget * 1000:.1f} ms)"
    )


@pytest.mark.asyncio
async def test_parent_pin_opens_expert_tier_while_no_expert_pin_exists(
    auth_service: AuthService,
) -> None:
    """The expert PIN is optional: without one, the parent PIN is the key.

    A finished box must neither wave anonymous callers into the expert tier
    nor lock parents out of update, restore and shutdown.
    """
    await auth_service.set_pin(AuthTier.PARENT, "1234")
    auth_service.set_setup_complete(True)
    token = (await auth_service.login("1234"))["token"]

    assert auth_service.check_access(token, AuthTier.EXPERT)
    assert not auth_service.check_access(None, AuthTier.EXPERT)

    # Once an expert PIN exists, the parent token no longer reaches the tier.
    await auth_service.set_pin(AuthTier.EXPERT, "9999")
    parent_token = (await auth_service.login("1234"))["token"]
    assert not auth_service.check_access(parent_token, AuthTier.EXPERT)
    expert_token = (await auth_service.login("9999"))["token"]
    assert auth_service.check_access(expert_token, AuthTier.EXPERT)
