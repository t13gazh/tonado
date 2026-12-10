"""The setup wizard finds the box by loading an image from another host."""

from pathlib import Path

from core.main import _CSP_SETUP


def _img_src(policy: str) -> list[str]:
    return next(d.split() for d in policy.split(";") if d.strip().startswith("img-src"))


def test_backend_setup_csp_allows_probe_images() -> None:
    assert "http:" in _img_src(_CSP_SETUP)


def test_every_nginx_csp_allows_probe_images() -> None:
    # The script install and the flashable image each write their own nginx config.
    root = Path(__file__).parent.parent
    lines = [
        line
        for folder in ("system", "scripts")
        for script in (root / folder).rglob("*.sh")
        for line in script.read_text(encoding="utf-8").splitlines()
        if "add_header Content-Security-Policy" in line
    ]
    assert len(lines) >= 2
    for line in lines:
        assert "http:" in _img_src(line.split('"')[1])
