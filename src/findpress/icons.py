"""What an icon means, from the name its maker gave it or from the character it is drawn with."""

from __future__ import annotations

import re

# English, Korean, words used in class names and ids, characters (emoji, then Segoe Fluent Icons).
TABLE = [
    ("delete", "삭제", "trash bin garbage remove", "🗑 \ue74d"),
    ("settings", "설정", "cog gear preferences sliders", "⚙ \ue713"),
    ("search", "검색", "magnifier magnifying magnify find", "🔍🔎 \ue721"),
    ("menu", "메뉴", "hamburger bars navicon", "☰≡ \ue700"),
    ("more", "더보기", "ellipsis kebab overflow dots", "⋮⋯… \ue712"),
    ("notifications", "알림", "bell notification alarm", "🔔 \uea8f"),
    ("refresh", "새로 고침", "reload sync redo rotate", "🔄↻⟳ \ue72c"),
    ("share", "공유", "", "\ue72d"),
    ("close", "닫기", "xmark times dismiss cross", "✕✖×❌ \ue711\ue8bb"),
    ("add", "추가", "plus create", "＋➕+ \ue710"),
    ("edit", "편집", "pencil pen compose", "✏✎🖉 \ue70f"),
    ("save", "저장", "floppy disk", "💾 \ue74e"),
    ("download", "다운로드", "", "⬇📥 \ue896"),
    ("upload", "업로드", "", "⬆📤 \ue898"),
    ("print", "인쇄", "printer", "🖨 \ue749"),
    ("copy", "복사", "clipboard duplicate", "📋⧉ \ue8c8"),
    ("home", "홈", "house", "🏠⌂ \ue80f"),
    ("profile", "프로필", "user account avatar person", "👤 \ue77b"),
    ("favorite", "즐겨찾기", "star bookmark heart", "★☆⭐❤♥ \ue734\ue735"),
    ("help", "도움말", "question support", "❓? \ue897"),
    ("info", "정보", "information", "ℹ \ue946"),
    ("send", "보내기", "paperplane", "➤ \ue724"),
    ("attach", "첨부", "paperclip attachment", "📎 \ue723"),
    ("filter", "필터", "funnel", "\ue71c"),
    ("sort", "정렬", "", "⇅ \ue8cb"),
    ("calendar", "달력", "", "📅📆 \ue787"),
    ("mail", "메일", "email envelope inbox", "✉📧 \ue715"),
    ("lock", "잠금", "padlock", "🔒 \ue72e"),
    ("back", "뒤로", "", "←⬅ \ue72b"),
    ("forward", "앞으로", "", "→➡ \ue72a"),
    ("play", "재생", "", "▶ \ue768"),
    ("pause", "일시 정지", "", "⏸ \ue769"),
    ("mute", "음소거", "", "🔇 \ue74f"),
    ("microphone", "마이크", "mic", "🎤🎙 \ue720"),
    ("camera", "카메라", "", "📷 \ue722"),
    ("folder", "폴더", "directory", "📁📂 \ue8b7"),
    ("full screen", "전체 화면", "fullscreen maximize expand", "⛶ \ue740"),
    ("log out", "로그아웃", "logout signout", ""),
    ("chat", "채팅", "comment message bubble", "💬 \ue8bd"),
    ("theme", "테마", "moon sun dark", "🌙☀ \ue708"),
]
WORDS = {w: row for row in TABLE for w in (row[0].replace(" ", ""), *row[2].split())}
CHARS = {c: row for row in TABLE for c in row[3] if c != " "}


def split(ident: str) -> list[str]:
    return [w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", ident or "")]


def meaning(drawn: str, idents: list[str]) -> tuple[str, str, str] | None:
    """(English, Korean, other words for it) or None."""
    row = next((CHARS[c] for c in drawn if c in CHARS), None)
    row = row or next((WORDS[w] for ident in idents for w in split(ident) if w in WORDS), None)
    return row[:3] if row else None
