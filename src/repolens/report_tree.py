"""Group a short list of module names or file paths into a text tree.

Markdown and HTML draw the tree. JSON keeps the flat list.
"""

from __future__ import annotations

TREE_LIMIT = 10
_LAST = "└── "
_MID = "├── "
_PAD_LAST = "    "
_PAD_MID = "│   "


class _Node:
    def __init__(self) -> None:
        self.kids: dict[str, _Node] = {}


def path_tree(names: list[str]) -> str | None:
    """Unicode tree when every name fits. None when the list should stay flat."""
    cleaned = [name.strip() for name in names if name and name.strip()]
    if not cleaned or len(cleaned) > TREE_LIMIT:
        return None
    root = _Node()
    for name in cleaned:
        node = root
        for part in _segments(name):
            node = node.kids.setdefault(part, _Node())
    lines = _render(root)
    if not lines:
        return None
    return "\n".join(lines)


def path_tree_block(names: list[str]) -> list[str]:
    """Fenced Markdown for a short list. Empty when the list stays bullets."""
    drawn = path_tree(names)
    if drawn is None:
        return []
    return ["```text", drawn, "```", ""]


def flat_name_lines(names: list[str], *, total: int | None = None) -> list[str]:
    """Ten sorted names, then ``(+N more)``. ``total`` includes names not passed in."""
    ordered = sorted(name.strip() for name in names if name and name.strip())
    shown = ordered[:TREE_LIMIT]
    count = len(ordered) if total is None else max(total, len(ordered))
    extra = count - len(shown)
    lines = [f"- `{name}`" for name in shown]
    if extra > 0:
        lines.append(f"- (+{extra} more)")
    return lines


def _segments(name: str) -> list[str]:
    if "/" in name or "\\" in name:
        return [part for part in name.replace("\\", "/").split("/") if part]
    return [part for part in name.split(".") if part]


def _ordered(node: _Node) -> list[str]:
    return sorted(node.kids, key=lambda key: (bool(node.kids[key].kids), key))


def _render(node: _Node) -> list[str]:
    lines: list[str] = []
    for key in _ordered(node):
        child = node.kids[key]
        if child.kids:
            lines.append(f"{key}/")
            lines.extend(_branches(child, ""))
        else:
            lines.append(key)
    return lines


def _branches(node: _Node, prefix: str) -> list[str]:
    keys = _ordered(node)
    lines: list[str] = []
    for index, key in enumerate(keys):
        last = index == len(keys) - 1
        child = node.kids[key]
        branch = _LAST if last else _MID
        label = f"{key}/" if child.kids else key
        lines.append(f"{prefix}{branch}{label}")
        if child.kids:
            lines.extend(_branches(child, prefix + (_PAD_LAST if last else _PAD_MID)))
    return lines
