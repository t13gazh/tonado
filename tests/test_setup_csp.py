"""The setup wizard finds the box by loading an image from another host."""

from pathlib import Path

from core.main import _CSP_SETUP


def _img_src(policy: str) -> list[str]:
    return next(d.split() for d in policy.split(";") if d.strip().startswith("img-src"))


def test_backend_setup_csp_allows_probe_images() -> None:
    assert "http:" in _img_src(_CSP_SETUP)


def test_nginx_csp_allows_probe_images() -> None:
    script = Path(__file__).parent.parent / "system" / "install.sh"
    line = next(
        l for l in script.read_text(encoding="utf-8").splitlines()
        if "add_header Content-Security-Policy" in l
    )
    assert "http:" in _img_src(line.split('"')[1])
