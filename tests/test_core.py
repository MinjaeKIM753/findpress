import json
from pathlib import Path

import pytest

from findpress import from_tree, search
from findpress.__main__ import main
from findpress.app import ENGLISH, KOREAN, parse_hotkey, short_title
from findpress.commands import clean
from findpress.search import initials, suggest

FIX = Path(__file__).parent.parent / "fixtures"


def load(name):
    return from_tree(json.loads((FIX / name).read_text(encoding="utf-8")))


def top(query, commands):
    hits = search(query, commands)
    return hits[0].name if hits else None


@pytest.fixture(scope="module")
def editor():
    return load("editor_synthetic.json")


@pytest.fixture(scope="module")
def calc():
    return load("calculator_real.json")


def test_clean():
    assert clean("&Save As...\tCtrl+S") == "Save As"
    assert clean("R&&D") == "R&D"
    assert clean(None) == ""


def test_finds_menu_item_with_its_place(editor):
    hit = search("export", editor)[0]
    assert hit.name == "Export as PDF"
    assert hit.where == ("File",)


def test_two_words_use_the_place(editor):
    assert top("file pdf", editor) == "Export as PDF"
    assert top("export pdf", editor) == "Export as PDF"


def test_files_do_not_bury_buttons(editor):
    names = [c.name for c in search("export", editor)]
    assert names[-1] == "export-notes.txt" and len(names) == 3


def test_unnamed_button_uses_its_tooltip(editor):
    assert top("expand", editor) == "Expand all"


def test_disabled_is_listed_but_marked(editor):
    hit = search("undo", editor)[0]
    assert not hit.enabled


def test_no_match_is_empty(editor):
    assert search("zebra", editor) == []
    assert search("", editor) == []


# A real Korean Windows Calculator capture.
def test_calculator_korean(calc):
    assert top("백분율", calc) == "백분율"
    assert top("ㅂㅂㅇ", calc) == "백분율"


def test_calculator_from_english(calc):
    assert top("percent", calc) == "백분율"


def test_calculator_digit_by_its_face(calc):
    assert top("0", calc) == "공"
    assert top("CE", calc) == "입력 지우기"


def test_every_named_calculator_button_is_its_own_best_match(calc):
    for c in calc:
        assert top(c.name, calc) == c.name


def test_initials():
    assert initials("내보내기") == "ㄴㅂㄴㄱ"


def test_hotkey():
    assert parse_hotkey("ctrl+alt+space") == (3, 0x20)
    assert parse_hotkey("ctrl+alt+/") == (3, 0xBF)
    assert parse_hotkey("Win+K") == (8, ord("K"))
    for bad in ("space", "ctrl+", "hyper+k", "ctrl+가"):
        with pytest.raises(ValueError):
            parse_hotkey(bad)


def test_cli_find(capsys):
    assert main(["find", "pdf", "--file", str(FIX / "editor_synthetic.json")]) == 0
    assert "File > Export as PDF" in capsys.readouterr().out


def test_suggestions_before_typing(editor):
    names = [c.name for c in suggest(editor)]
    assert names[:3] == ["Open", "Print", "Bold"]
    assert "Undo" not in names and "export-notes.txt" not in names
    assert suggest(editor, ["File > Export images"])[0].name == "Export images"


def test_calculator_suggestions_skip_window_buttons(calc):
    names = {c.name for c in suggest(calc, limit=99)}
    assert "탐색 열기" in names and not names & {"Minimize 계산기", "Close 계산기"}


def test_short_title():
    assert short_title("Report.docx - Word") == "Word"
    assert short_title("제목 없음 - 메모장") == "메모장"
    assert short_title("계산기") == "계산기"


def test_both_languages_have_the_same_words():
    assert ENGLISH.keys() == KOREAN.keys()


def node(role, name="", *children, **more):
    return {"role": role, "name": name, "children": list(children), **more}


def test_clickable_web_parts_count_whatever_their_role():
    page = node("Window", "w",
                node("Group", "", node("Text", "7 days"), press=True),
                node("Image", "Profile photo", press=True),
                node("Group", "", node("Button", "Inner"), node("Text", "A long section"), press=True),
                node("Group", "", node("Text", "Just text")))
    assert [c.name for c in from_tree(page)] == ["7 days", "Profile photo", "Inner"]


def test_page_comes_before_browser_in_suggestions():
    page = node("Window", "w", node("Button", "Reload", keys="Ctrl+R"), node("Document", "", node("Button", "Buy")))
    assert [c.name for c in suggest(from_tree(page))] == ["Buy", "Reload"]


def test_icons_without_a_name():
    page = node("Window", "w", node("Button", id="openNotifications", rect=(900, 0, 930, 30)),
                node("Button", id="view_1012", rect=(900, 0, 930, 30)), rect=(0, 0, 1000, 900))
    first, second = from_tree(page)
    assert (first.name, second.name) == ("open notifications", "icon, top right")
    assert first.unnamed and second.unnamed
    assert from_tree(page, korean=True)[1].name == "아이콘, 오른쪽 위"
    assert len(search("top right", [first, second])) == 2


@pytest.mark.parametrize("said, name", [
    ('Click "Export as PDF" in the menu', "Export as PDF"),
    ("상단의 Export images를 누르세요", "Export images"),
    ("Printing is not what I asked", None),
])
def test_pasted_sentence_finds_the_button_it_names(editor, said, name):
    assert top(said, editor) == name
