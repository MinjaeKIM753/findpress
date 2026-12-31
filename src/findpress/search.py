"""Rank commands for what was typed. No model, no network."""

from __future__ import annotations

import re
import unicodedata

from .commands import Command, squeeze

CHOSEONG = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"

# The same command in English and Korean, so either works in either app.
PAIRS = [
    ("save", "저장"), ("save as", "다른 이름으로 저장"), ("open", "열기"), ("close", "닫기"), ("print", "인쇄"),
    ("export", "내보내기"), ("import", "가져오기"), ("copy", "복사"), ("paste", "붙여넣기"), ("cut", "잘라내기"),
    ("undo", "실행 취소"), ("redo", "다시 실행"), ("find", "찾기"), ("search", "검색"), ("replace", "바꾸기"),
    ("settings", "설정"), ("options", "옵션"), ("delete", "삭제"), ("share", "공유"), ("new", "새로 만들기"),
    ("file", "파일"), ("edit", "편집"), ("view", "보기"), ("help", "도움말"), ("insert", "삽입"),
    ("download", "다운로드"), ("refresh", "새로 고침"), ("rename", "이름 바꾸기"), ("percent", "백분율"),
    ("clear", "지우기"), ("history", "기록"),
]

# Rows of files and links should not bury real buttons.
ROLE_COST = {"Text": 20, "Seen": 20, "ListItem": 12, "TreeItem": 12, "Hyperlink": 8, "Edit": 6}


def norm(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).lower().split())


def initials(text: str) -> str:
    """'내보내기' -> 'ㄴㅂㄴㄱ'"""
    out = []
    for c in text:
        i = ord(c) - 0xAC00
        out.append(CHOSEONG[i // 588] if 0 <= i < 11172 else c)
    return "".join(out)


def _score(q: str, text: str) -> int:
    """0 = no match, 100 = the same text."""
    if not q or not text:
        return 0
    if q == text:
        return 100
    if text.startswith(q):
        return 90
    if re.search(r"(?:^|[\s\-_/(])" + re.escape(q), text):
        return 80
    if q in text:
        return 65
    if any(c in CHOSEONG for c in q):
        short, packed = initials(text), q.replace(" ", "")
        if short.replace(" ", "").startswith(packed):
            return 75
        return 60 if packed in short.replace(" ", "") else 0
    # OCR and page authors do not agree with people on where spaces go.
    if len(q) > 3 and squeeze(q) and squeeze(q) in squeeze(text):
        return 62
    words = re.findall(r"\w+", text)
    if len(q) > 1 and "".join(w[0] for w in words).startswith(q):
        return 55
    return 0


def _translations(q: str) -> list[str]:
    out = []
    for en, ko in PAIRS:
        if len(q) >= 3 and en.startswith(q):
            out.append(ko)
        elif len(q) >= 2 and norm(ko).startswith(q):
            out.append(en)
    return out


def score(query: str, cmd: Command) -> int:
    q = norm(query)
    if not q:
        return 0
    name = norm(cmd.name)
    best = _score(q, name)
    best = max(best, *(_score(q, norm(a)) - 5 for a in cmd.aliases), 0) if cmd.aliases else best
    if best < 60:
        best = max([best] + [_score(t, name) - 25 for t in _translations(q)])
    words = q.split()
    if best < 60 and len(words) > 1:  # "file export": every word must hit the name or the place
        place = [norm(w) for w in (*cmd.where, cmd.near) if w]
        hits = [max([_score(w, name)] + [_score(w, p) - 20 for p in place]) for w in words]
        if min(hits) > 0 and any(_score(w, name) for w in words):
            best = max(best, sum(hits) // len(hits) - 10)
    if best <= 0:
        return 0
    # A browser tab repeats the words of the page it shows.
    cost = ROLE_COST.get(cmd.role, 10 if cmd.role == "TabItem" and not cmd.in_page else 0) + (0 if cmd.enabled else 30) + (4 if cmd.offscreen else 0)
    return max(best - cost, 1)


def _says(sentence: str, name: str) -> bool:
    # Korean particles follow a name directly, so only Latin names need a word end.
    end = r"(?![a-z0-9])" if name[-1].isascii() else ""
    return bool(re.search(r"(?<!\w)" + re.escape(name) + end, sentence))


def mentioned(text: str, commands: list[Command]) -> list[tuple[int, int, Command]]:
    """For a pasted sentence such as 'Click "Enable APIs" at the top': buttons it names, longest name first."""
    q, out = norm(text), []
    if " " not in q:
        return out
    for i, c in enumerate(commands):
        said = [n for n in map(norm, (c.name, *c.aliases)) if len(n) > 1 and _says(q, n)]
        if said:
            # A guessed icon name such as "more" is also an ordinary word. A real name goes first.
            out.append((max(map(len, said)) - ROLE_COST.get(c.role, 0) // 4 - 5 * c.unnamed, i, c))
    return out


def shown_name(query: str, cmd: Command) -> str:
    """The name that made it match. An app can call a button 'Submit form' and draw 'Send' on it."""
    q = norm(query)
    if not q or _score(q, norm(cmd.name)):
        return cmd.name
    best = max(cmd.aliases, key=lambda a: _score(q, norm(a)), default="")
    return f"{best} ({cmd.name})" if best and _score(q, norm(best)) else cmd.name


def search(query: str, commands: list[Command], limit: int = 8) -> list[Command]:
    hits = [(score(query, c), i, c) for i, c in enumerate(commands)]
    hits = [h for h in hits if h[0] > 0] or [(max(n, 1), i, c) for n, i, c in mentioned(query, commands)]
    hits.sort(key=lambda h: (-h[0], len(h[2].name), h[1]))
    return [c for _, _, c in hits[:limit]]


WINDOW_BUTTONS = {"minimize", "maximize", "restore", "close", "system", "최소화", "최대화", "이전 크기로 복원", "복원",
                  "닫기", "시스템"}


def suggest(commands: list[Command], recent: list[str] = (), limit: int = 8) -> list[Command]:
    """What to show before anything is typed: pressed lately, then visible buttons and menus."""
    seen, first, rest = set(), [], []
    # Store apps call theirs "Minimize Calculator", "Close Calculator" and so on.
    app = next((c.name[9:] for c in commands if c.name.startswith("Minimize ")), None)
    frame = WINDOW_BUTTONS | {norm(f"{verb} {app}") for verb in ("minimize", "maximize", "restore", "close") if app}
    for c in commands:
        if c.label in seen or not c.enabled:
            continue
        seen.add(c.label)
        if c.label in recent:
            first.append(c)
        elif c.role not in ROLE_COST and not c.offscreen and not c.unnamed and len(c.name) > 1 and norm(c.name) not in frame:
            rest.append(c)
    first.sort(key=lambda c: recent.index(c.label))
    # In a browser the page matters more than the browser. Then ones with a shortcut,
    # because the app's makers expect those to be used.
    rest.sort(key=lambda c: (not c.in_page, not c.keys))
    return (first + rest)[:limit]
