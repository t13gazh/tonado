"""Guards the documentation against drifting away from the code.

Every finding this module reports is a fact that is stated in more than one
place, where only one of them was kept up to date. That is the single most
common defect in this repository's history: a feature lands with a CHANGELOG
entry, and the five other documents that describe the same thing keep saying
something that is no longer true. The pre-commit hook only enforces *that*
CHANGELOG.md was touched, so all of those commits were green.

Two entry points, one implementation:

    python tools/check_docs.py          # report, exit 1 on findings
    python tools/check_docs.py --fix    # rewrite the derived numbers
    pytest tests/test_docs_consistency.py

Only mechanical, exact relationships belong here. Prose is not checked — a
guard that cries wolf gets bypassed, and a bypassed guard is worse than none.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

ARCHITECTURE = Path("docs/fuer-entwickler/ARCHITEKTUR.md")

# The LOC column is rounded to 5, and every edit moves it. Flagging a 3-line
# change would train everyone to ignore this check, so only gross drift counts
# as a finding -- 245 against 375, not 265 against 270. `--fix` keeps the
# column exact anyway.
LOC_TOLERANCE = 0.15
LOC_FLOOR = 20

# Events published without a listener. Each entry is a decision that someone
# wrote down -- either the event is genuinely informational, or the missing
# half is a known gap with somewhere to follow it up. An event that is neither
# is dead code and the check says so.
EVENTS_WITHOUT_SUBSCRIBER = {
    "gyro.calibrated": "informational, kept for the log and a future UI",
    "sleep_timer_expired": (
        "informational; the UI is driven by sleep_timer_updated, and the timer "
        "service stops playback itself"
    ),
    "library_changed": (
        "known gap: pushing it to the browser needs a handler in the web app and "
        "a decision about reloading the list while someone is scrolling it "
        "(BACKLOG.md, 'Bibliothek verwalten')"
    ),
}

# A translation key reached through a variable or a ternary cannot be found by
# reading the source, so the 'key is used but undefined' check would miss it.
# That direction is still worth checking; the reverse (defined but unused) is
# not asserted at all for the same reason.
I18N_DYNAMIC_KEY_PREFIXES = ("battery.label",)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------


def _read(rel: Path | str) -> str:
    return (REPO_ROOT / rel).read_text(encoding="utf-8")


def _loc(rel: str) -> int:
    path = REPO_ROOT / rel
    if not path.exists():
        return -1
    with path.open(encoding="utf-8") as fh:
        return sum(1 for _ in fh)


def _round5(n: int) -> int:
    return 5 * round(n / 5)


class Row:
    """One line of the service table in the architecture document."""

    PATTERN = re.compile(
        r"^\|\s*`?(?P<name>[^`|]+?)`?\s*\|\s*`(?P<file>[^`]+)`\s*\|\s*~(?P<loc>\d+)\s*\|"
    )

    def __init__(self, index: int, line: str, match: re.Match[str]) -> None:
        self.index = index
        self.line = line
        self.name = match.group("name").strip()
        self.file = match.group("file").strip()
        self.loc = int(match.group("loc"))

    @property
    def actual(self) -> int:
        return _loc(self.file)

    def with_loc(self, loc: int) -> str:
        return self.line.replace(f"| ~{self.loc} |", f"| ~{loc} |", 1)


def _service_rows(text: str) -> list[Row]:
    rows = []
    for i, line in enumerate(text.splitlines()):
        match = Row.PATTERN.match(line)
        if match and match.group("file").endswith(".py"):
            rows.append(Row(i, line, match))
    return rows


def _event_names(attr: str) -> dict[str, list[str]]:
    """Map event name -> source locations, for `.publish(...)` or `.subscribe(...)`.

    Parsed rather than grepped: half of these calls span several lines.
    """
    found: dict[str, list[str]] = defaultdict(list)
    wanted = {"publish"} if attr == "publish" else {"subscribe", "unsubscribe"}
    for path in sorted((REPO_ROOT / "core").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
                continue
            if node.func.attr not in wanted or not node.args:
                continue
            first = node.args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                rel = path.relative_to(REPO_ROOT).as_posix()
                found[first.value].append(f"{rel}:{node.lineno}")
    return found


def _heading_slug(heading: str) -> str:
    slug = heading.strip().lower()
    slug = re.sub(r"[`*_\[\]():.,/„“\"'!?–—>&;]", "", slug)
    return slug.replace(" ", "-")


def _anchors(path: Path) -> set[str]:
    out = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^#{1,6}\s+(.*)", line)
        if match:
            out.add(_heading_slug(match.group(1)))
    return out


def _markdown_files() -> list[Path]:
    skip = ("node_modules", "web/build", ".venv", ".git")
    return [
        p
        for p in sorted(REPO_ROOT.rglob("*.md"))
        if not any(part in p.relative_to(REPO_ROOT).as_posix() for part in skip)
    ]


def _i18n_keys(rel: str) -> set[str]:
    return set(re.findall(r"^\t'([^']+)':", _read(rel), re.M))


# --------------------------------------------------------------------------
# checks
# --------------------------------------------------------------------------


def check_every_service_has_a_row() -> list[str]:
    """A new service must appear in the architecture table.

    The battery service shipped without a row and the table went on claiming a
    service count that no longer matched it.
    """
    rows = _service_rows(_read(ARCHITECTURE))
    listed = {row.file for row in rows}
    problems = []
    for path in sorted((REPO_ROOT / "core" / "services").glob("*.py")):
        if path.name == "__init__.py":
            continue
        rel = path.relative_to(REPO_ROOT).as_posix()
        if rel not in listed:
            problems.append(
                f"{ARCHITECTURE}: no table row for {rel} — add one with its purpose"
            )
    for row in rows:
        if row.actual < 0:
            problems.append(
                f"{ARCHITECTURE}: table row '{row.name}' points at {row.file}, "
                "which does not exist"
            )
    return problems


def check_service_count_sentence() -> list[str]:
    text = _read(ARCHITECTURE)
    rows = _service_rows(text)
    match = re.search(r"Tonado hat aktuell \*?\*?(\d+)\*?\*? Python-Services/Layer", text)
    if not match:
        return [f"{ARCHITECTURE}: sentence stating the service count is missing"]
    stated = int(match.group(1))
    if stated != len(rows):
        return [
            f"{ARCHITECTURE}: says {stated} services, the table has {len(rows)} rows "
            "— run `python tools/check_docs.py --fix`"
        ]
    return []


def check_table_is_sorted() -> list[str]:
    rows = _service_rows(_read(ARCHITECTURE))
    values = [row.loc for row in rows]
    if values != sorted(values):
        culprits = [
            f"{rows[i].name} (~{rows[i].loc}) before {rows[i + 1].name} (~{rows[i + 1].loc})"
            for i in range(len(rows) - 1)
            if rows[i].loc > rows[i + 1].loc
        ]
        return [
            f"{ARCHITECTURE}: the service table is no longer sorted by its LOC column "
            f"— {'; '.join(culprits)} — run `python tools/check_docs.py --fix`"
        ]
    return []


def check_loc_numbers() -> list[str]:
    problems = []
    for row in _service_rows(_read(ARCHITECTURE)):
        actual = row.actual
        if actual < 0:
            continue  # reported by check_every_service_has_a_row
        allowed = max(LOC_FLOOR, actual * LOC_TOLERANCE)
        if abs(row.loc - actual) > allowed:
            problems.append(
                f"{ARCHITECTURE}: '{row.name}' is listed with ~{row.loc} lines, "
                f"{row.file} has {actual} — run `python tools/check_docs.py --fix`"
            )
    return problems


def check_event_wiring() -> list[str]:
    """Every published event needs a listener, every listener needs a publisher.

    `idle_shutdown` was published for months while nothing acted on it, so the
    box never switched itself off. Tests passed throughout: each side was
    correct on its own.
    """
    published = _event_names("publish")
    subscribed = _event_names("subscribe")
    problems = []
    for event in sorted(set(published) - set(subscribed)):
        if event in EVENTS_WITHOUT_SUBSCRIBER:
            continue
        problems.append(
            f"event '{event}' is published ({', '.join(published[event])}) but nothing "
            "subscribes to it — wire up a handler, or record the reason in "
            "EVENTS_WITHOUT_SUBSCRIBER in tools/check_docs.py"
        )
    for event in sorted(set(subscribed) - set(published)):
        problems.append(
            f"event '{event}' is subscribed to ({', '.join(subscribed[event])}) but "
            "nothing publishes it — the handler is dead code"
        )
    for event, reason in sorted(EVENTS_WITHOUT_SUBSCRIBER.items()):
        if event not in published:
            problems.append(
                f"EVENTS_WITHOUT_SUBSCRIBER lists '{event}' ({reason}), but nothing "
                "publishes it any more — drop the entry"
            )
        elif event in subscribed:
            problems.append(
                f"EVENTS_WITHOUT_SUBSCRIBER lists '{event}' as having no listener, "
                f"but {', '.join(subscribed[event])} subscribes — drop the entry"
            )
    return problems


def check_internal_links() -> list[str]:
    problems = []
    for path in _markdown_files():
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(REPO_ROOT).as_posix()
        for match in re.finditer(r"\[[^\]]*\]\(([^)\s]+)\)", text):
            target = match.group(1)
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            if target.startswith("#"):
                if _heading_slug(target[1:]) not in _anchors(path):
                    problems.append(f"{rel}: link '{target}' points at a missing heading")
                continue
            file_part, _, fragment = target.partition("#")
            resolved = (path.parent / file_part).resolve()
            if not resolved.exists():
                problems.append(f"{rel}: link '{target}' points at a missing file")
            elif fragment and resolved.suffix == ".md":
                if _heading_slug(fragment) not in _anchors(resolved):
                    problems.append(f"{rel}: link '{target}' points at a missing heading")
    return problems


def check_i18n() -> list[str]:
    german = _i18n_keys("web/src/lib/i18n/de.ts")
    english = _i18n_keys("web/src/lib/i18n/en.ts")
    problems = []
    for key in sorted(german - english):
        problems.append(f"i18n: '{key}' exists in de.ts but not in en.ts")
    for key in sorted(english - german):
        problems.append(f"i18n: '{key}' exists in en.ts but not in de.ts")

    used: dict[str, str] = {}
    for path in sorted((REPO_ROOT / "web" / "src").rglob("*")):
        if path.suffix not in {".svelte", ".ts"} or "i18n" in path.parts:
            continue
        rel = path.relative_to(REPO_ROOT).as_posix()
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.lstrip()
            if stripped.startswith(("//", "*", "/*")):
                continue  # a doc comment showing example usage is not a call
            for key in re.findall(r"\bt\(\s*'([a-zA-Z0-9_.]+)'", line):
                used.setdefault(key, rel)
    for key, where in sorted(used.items()):
        if key.startswith(I18N_DYNAMIC_KEY_PREFIXES):
            continue
        if key not in german:
            problems.append(f"i18n: {where} uses '{key}', which de.ts does not define")
        if key not in english:
            problems.append(f"i18n: {where} uses '{key}', which en.ts does not define")
    return problems


def check_frontend_config_keys() -> list[str]:
    """Settings the app writes must be allowed by the public config whitelist.

    `PUT /api/config` only accepts whitelisted keys; internal callers go
    straight to ConfigService and are deliberately not listed there. So this
    checks one direction only: a key the web app writes but the API refuses
    would fail silently in the browser, with the switch flipping back.
    """
    # Keys may be dotted or flat: `sleep_fade_duration` has no prefix, and a
    # pattern that demanded one would skip it without a word.
    key_pattern = r"([a-z_]+(?:\.[a-z_]+)*)"
    whitelist = set(
        re.findall(rf'"{key_pattern}"\s*:', _read("core/schemas/config_whitelist.py"))
    )
    if not whitelist:
        return ["core/schemas/config_whitelist.py: no config keys found — has it moved?"]

    problems = []
    for path in sorted((REPO_ROOT / "web" / "src").rglob("*")):
        if path.suffix not in {".svelte", ".ts"}:
            continue
        rel = path.relative_to(REPO_ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        written = set(re.findall(rf"(?:config|configApi)\.set\(\s*'{key_pattern}'", text))
        written |= set(re.findall(rf"saveSetting\(\s*'{key_pattern}'", text))
        for key in sorted(written - whitelist):
            problems.append(
                f"{rel}: writes config key '{key}', which PUT /api/config rejects "
                "— add it to core/schemas/config_whitelist.py with its range"
            )
    return problems


HARDWARE_DOC = Path("docs/fuer-bastler/hardware.md")


# Which row of the table in hardware.md carries which group of
# OCCUPIED_GPIOS. A group the code adds without a row is a finding, so this
# mapping has to be extended along with the code.
GPIO_GROUP_ROWS = {
    "hifiberry_i2s": "HifiBerry MiniAmp",
    "spi_rfid": "RC522",
    "i2c": "I2C",
    "onoff_shim": "OnOff SHIM",
    "uart": "Serielle Konsole",
    "eeprom": "HAT-EEPROM",
    "status_led": "Status-LED",
}


def _gpio_sets() -> tuple[dict[str, set[int]], set[int]]:
    """Read OCCUPIED_GPIOS and ALL_USER_GPIOS out of the detection module.

    Parsed rather than imported: this tool stays on the standard library, and
    importing core pulls in the whole application.
    """
    tree = ast.parse(_read("core/hardware/detect.py"))
    found: dict[str, object] = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        for target in targets:
            if isinstance(target, ast.Name) and target.id in {
                "OCCUPIED_GPIOS",
                "ALL_USER_GPIOS",
            }:
                if node.value is not None:
                    found[target.id] = ast.literal_eval(node.value)
    return (
        {k: set(v) for k, v in found.get("OCCUPIED_GPIOS", {}).items()},
        set(found.get("ALL_USER_GPIOS", set())),
    )


def check_documented_gpios() -> list[str]:
    """The builder's pin table must match the GPIOs the code reserves.

    A wrong number here costs a builder real hardware. The status LED was
    added to the code, the image and the installer, and the complete overview
    in this document never heard of it; GPIO 20 was reserved for the amplifier
    and documented nowhere.
    """
    groups, all_user = _gpio_sets()
    if not groups or not all_user:
        return ["core/hardware/detect.py: could not read the GPIO sets — have they moved?"]

    text = _read(HARDWARE_DOC)
    heading = "### Belegte GPIOs"
    if heading not in text:
        return [f"{HARDWARE_DOC}: section '{heading}' is missing"]
    section = text.split(heading, 1)[1].split("\n## ", 1)[0]

    problems = []
    # Row by row, not "the number appears somewhere in the section": with the
    # reserved and the free pins both listed, every plausible number is on the
    # page, and a loose search would pass whatever the code said.
    for group, pins in sorted(groups.items()):
        label = GPIO_GROUP_ROWS.get(group)
        if label is None:
            problems.append(
                f"core/hardware/detect.py reserves GPIOs under '{group}', which has no row in "
                f"{HARDWARE_DOC} — add one and name it in GPIO_GROUP_ROWS"
            )
            continue
        row = next((ln for ln in section.splitlines() if label in ln), None)
        if row is None:
            problems.append(f"{HARDWARE_DOC}: no row for '{label}' under '{heading}'")
            continue
        listed = {int(n) for n in re.findall(r"\b(\d{1,2})\b", row.split("|")[-2])}
        if listed != pins:
            problems.append(
                f"{HARDWARE_DOC}: the '{label}' row lists GPIO {sorted(listed)}, the code "
                f"reserves {sorted(pins)}"
            )

    occupied = set().union(*groups.values())
    expected_free = sorted(all_user - occupied)
    free_line = next(
        (line for line in section.splitlines() if "Für Tasten bleiben" in line), ""
    )
    if not free_line:
        problems.append(f"{HARDWARE_DOC}: the line naming the free GPIOs is missing")
    else:
        listed = [int(n) for n in re.findall(r"\b(\d{1,2})\b", free_line)]
        if listed != expected_free:
            problems.append(
                f"{HARDWARE_DOC}: says GPIO {listed} are free for buttons, the code leaves "
                f"{expected_free}"
            )
    return problems


def check_update_branch() -> list[str]:
    """The branch boxes update from is named once in code and must match everywhere.

    `UPDATE_BRANCH` (app) and `REF` (root helper) are compared by a unit test
    too; this adds the docs: every `git pull ... origin <branch>` a document
    tells someone to type must name that same branch, and the release
    process document must exist and name it.
    """
    code = _read("core/services/system_service.py")
    found = re.search(r'^UPDATE_BRANCH\s*=\s*"([^"]+)"', code, re.M)
    if not found:
        return ["core/services/system_service.py: UPDATE_BRANCH constant not found"]
    branch = found.group(1)
    problems = []
    helper = re.search(r'^REF="([^"]+)"', _read("system/update-system.sh"), re.M)
    if not helper or helper.group(1) != branch:
        problems.append(f"system/update-system.sh: REF must be '{branch}' (UPDATE_BRANCH)")
    process = REPO_ROOT / "docs/fuer-entwickler/release-prozess.md"
    if not process.exists():
        problems.append("docs/fuer-entwickler/release-prozess.md is missing")
    elif f"`{branch}`" not in process.read_text(encoding="utf-8"):
        problems.append(f"docs/fuer-entwickler/release-prozess.md never names `{branch}`")
    for path in _markdown_files():
        rel = path.relative_to(REPO_ROOT).as_posix()
        if rel in ("CHANGELOG.md", "UAT-LOG.md") or rel.startswith("docs/archive"):
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            pulled = re.search(r"git pull\b.*\borigin\s+(\w+)", line)
            if pulled and pulled.group(1) != branch:
                problems.append(
                    f"{rel}: '{line.strip()}' pulls '{pulled.group(1)}', "
                    f"boxes update from '{branch}'"
                )
    return problems


CHECKS = (
    check_every_service_has_a_row,
    check_service_count_sentence,
    check_table_is_sorted,
    check_loc_numbers,
    check_event_wiring,
    check_internal_links,
    check_i18n,
    check_frontend_config_keys,
    check_documented_gpios,
    check_update_branch,
)


def run_all() -> list[str]:
    problems: list[str] = []
    for check in CHECKS:
        problems.extend(check())
    return problems


# --------------------------------------------------------------------------
# --fix: rewrite the numbers that are derived from the code
# --------------------------------------------------------------------------


def fix_architecture_table() -> list[str]:
    """Recompute the LOC column, the sort order and the service count.

    These three are derived values. Keeping them by hand is what produced
    '503 tests' and 'playlists are not included' in the first place.
    """
    path = REPO_ROOT / ARCHITECTURE
    raw = path.read_text(encoding="utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    lines = text.split("\n")
    rows = _service_rows(text)
    if not rows:
        return []

    changed = []
    rewritten = []
    for row in rows:
        actual = row.actual
        if actual < 0:
            rewritten.append((row.loc, row.line))
            continue
        target = _round5(actual)
        if target != row.loc:
            changed.append(f"{row.name}: ~{row.loc} -> ~{target}")
        rewritten.append((target, row.with_loc(target)))

    order_before = [loc for loc, _ in rewritten]
    rewritten.sort(key=lambda item: item[0])
    if [loc for loc, _ in rewritten] != order_before:
        changed.append("service table sorted by LOC")

    start, end = rows[0].index, rows[-1].index
    lines[start : end + 1] = [line for _, line in rewritten]
    text = "\n".join(lines)

    match = re.search(r"Tonado hat aktuell (\d+) Python-Services/Layer", text)
    if match and int(match.group(1)) != len(rows):
        changed.append(f"service count: {match.group(1)} -> {len(rows)}")
        text = text.replace(
            f"Tonado hat aktuell {match.group(1)} Python-Services/Layer",
            f"Tonado hat aktuell {len(rows)} Python-Services/Layer",
            1,
        )

    if changed:
        path.write_text(text.replace("\n", "\r\n") if crlf else text, encoding="utf-8")
    return changed


def main() -> int:
    # Windows consoles default to cp1252 and would mangle the dashes and
    # umlauts in these messages.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fix",
        action="store_true",
        help="rewrite the derived numbers in the architecture document",
    )
    args = parser.parse_args()

    if args.fix:
        for change in fix_architecture_table():
            print(f"  fixed: {change}")

    problems = run_all()
    if not problems:
        print("Doku und Code stimmen überein.")
        return 0
    print(f"{len(problems)} Befund(e):", file=sys.stderr)
    for problem in problems:
        print(f"  - {problem}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
