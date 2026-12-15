import re
from datetime import datetime
from pathlib import Path

from mcp_server.tools.wiki import parse_page_file


REPO_ROOT = Path(__file__).resolve().parents[2]
WIKI_DIR = REPO_ROOT / "wiki"
PAGES_DIR = WIKI_DIR / "pages"
WIKILINK_RE = re.compile(r"\[\[[^\]]+\]\]")

ALLOWED_TYPES = {"debug", "investigation", "code-review", "implementation"}
ALLOWED_STATUSES = {"draft", "stable", "deprecated"}


def _pages() -> list[tuple[Path, dict]]:
    pages = []
    for path in sorted(PAGES_DIR.glob("*.md")):
        page = parse_page_file(path)
        assert page is not None, f"Wiki page {path.name} has unreadable or invalid frontmatter"
        pages.append((path, page))
    return pages


def _mnt_349_pages() -> list[tuple[Path, dict]]:
    return [(path, page) for path, page in _pages() if "MNT-349" in (page["meta"].get("tickets") or [])]


def test_wiki__mnt_349_page_exists_and_follows_okf_v2():
    matches = _mnt_349_pages()

    assert len(matches) == 1, f"expected exactly one MNT-349 wiki page, found {len(matches)}"
    path, page = matches[0]
    meta = page["meta"]
    body = page["body"]
    text = path.read_text(encoding="utf-8")

    for field in (
        "title",
        "generated",
        "description",
        "type",
        "status",
        "session_id",
        "services",
        "branch",
        "tags",
        "related",
    ):
        assert field in meta, f"{path.name} frontmatter is missing {field}"
        assert meta[field] not in (None, "", [], "-"), f"{path.name} frontmatter {field} is empty"

    assert isinstance(meta["title"], str)
    assert isinstance(meta["description"], str)
    assert isinstance(meta["session_id"], str)
    assert isinstance(meta["branch"], str)
    assert isinstance(meta["services"], list)
    assert isinstance(meta["tags"], list)
    assert isinstance(meta["related"], list)
    assert meta["type"] in ALLOWED_TYPES
    assert meta["status"] in ALLOWED_STATUSES

    generated = meta["generated"]
    assert isinstance(generated, dict)
    assert generated.get("by")
    generated_at = generated.get("at")
    assert generated_at is not None
    if isinstance(generated_at, str):
        datetime.fromisoformat(generated_at.replace("Z", "+00:00"))
    else:
        assert isinstance(generated_at, datetime)

    assert any(line.strip() == f"# {meta['title']}" for line in body.splitlines())
    assert f"pages/{path.name}" in (WIKI_DIR / "INDEX.md").read_text(encoding="utf-8")
    assert not WIKILINK_RE.search(text), f"{path.name} uses [[wikilink]] syntax"
