"""The setup wizard finds the box by loading an image from another host."""

from pathlib import Path

from core.main import _CSP_SETUP


def _img_src(policy: str) -> list[str]:
    return next(d.split() for d in policy.split(";") if d.strip().startswith("img-src"))


def test_backend_setup_csp_allows_probe_images() -> None:
    assert "http:" in _img_src(_CSP_SETUP)


def test_the_nginx_csp_allows_probe_images() -> None:
    """One site file, so one policy — and it has to allow the probe image.

    This used to search every shell script, because the installer and the
    image each wrote their own nginx config. They drifted apart, so there is
    now a single file and the search would find nothing: a guard that looks
    where the thing no longer is passes by being empty. Hence the count.
    """
    root = Path(__file__).parent.parent
    sites = list((root / "system" / "nginx").glob("*.conf"))
    assert len(sites) == 1, f"expected exactly one nginx site, found {sites}"

    lines = [
        line
        for line in sites[0].read_text(encoding="utf-8").splitlines()
        if "add_header Content-Security-Policy" in line
    ]
    assert len(lines) == 1, "the site has no Content-Security-Policy, or several"
    assert "http:" in _img_src(lines[0].split('"')[1])

    # And no shell script writes a policy of its own again.
    strays = [
        script.name
        for folder in ("system", "scripts")
        for script in (root / folder).rglob("*.sh")
        if "add_header Content-Security-Policy" in script.read_text(encoding="utf-8")
    ]
    assert not strays, f"a second nginx policy came back in: {strays}"
