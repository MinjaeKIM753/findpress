import json
from pathlib import Path

import pytest

from findpress import from_tree, search
from findpress.__main__ import main
from findpress.app import ENGLISH, KOREAN, parse_hotkey, short_title
from findpress.commands import add_seen, clean
from findpress.search import initials, shown_name, suggest
from findpress.see import words_to_phrases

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
    for c in (c for c in calc if not c.is_text):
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
    commands = from_tree(page)
    assert [c.name for c in commands if not c.is_text] == ["7 days", "Profile photo", "Inner"]
    assert [c.name for c in commands if c.is_text] == ["A long section", "Just text"]
    assert commands[0].click and not commands[1].click


def test_page_comes_before_browser_in_suggestions():
    page = node("Window", "w", node("Button", "Reload", keys="Ctrl+R"), node("Document", "", node("Button", "Buy")))
    assert [c.name for c in suggest(from_tree(page))] == ["Buy", "Reload"]


def test_icons_without_a_name():
    page = node("Window", "w", node("Button", id="openNotifications", rect=(900, 0, 930, 30)),
                node("Button", id="view_1012", rect=(900, 0, 930, 30)), rect=(0, 0, 1000, 900))
    first, second = from_tree(page)
    assert (first.name, second.name) == ("notifications", "icon, top right")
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


@pytest.mark.parametrize("more, english, korean", [
    ({"cls": "icon-trash"}, "delete", "삭제"), ({"id": "btnSettings"}, "settings", "설정"),
    ({"name": "\U0001f514"}, "notifications", "알림"), ({"name": "\ue713"}, "settings", "설정"),
])
def test_icon_meaning(more, english, korean):
    page = node("Window", "w", node("Button", **{"name": "", **more}))
    assert from_tree(page)[0].name == english
    icon = from_tree(page, korean=True)[0]
    assert icon.name == korean and search(english, [icon]) and search(korean, [icon])


def test_ocr_text_becomes_another_name():
    window = (0, 0, 1000, 800)
    page = node("Window", "w", node("Button", "Submit form", rect=(10, 10, 110, 40)),
                node("Button", rect=(120, 10, 200, 40)), rect=window)
    seen = [("Send message", (20, 15, 100, 35)), ("Buy ticket", (125, 15, 195, 35)), ("Rotate", (400, 400, 460, 420))]
    commands = add_seen(from_tree(page), seen, window)
    assert top("send message", commands) == "Submit form"
    assert shown_name("send message", commands[0]) == "Send message (Submit form)"
    assert top("buy ticket", commands) == "Buy ticket"
    rotate = search("rotate", commands)[0]
    assert rotate.role == "Seen" and rotate.click and rotate.rect == (400, 400, 460, 420)


def test_same_name_is_told_apart_by_the_text_beside_it():
    page = node("Window", "w", node("Text", "Invoice A", rect=(0, 0, 80, 30)), node("Button", "Remove", rect=(90, 0, 160, 30)),
                node("Text", "Invoice B", rect=(200, 0, 280, 30)), node("Button", "Remove", rect=(290, 0, 360, 30)),
                rect=(0, 0, 900, 900))
    commands = from_tree(page)
    assert search("remove invoice b", commands)[0].rect[0] == 290
    assert search("remove invoice a", commands)[0].rect[0] == 90


def test_ocr_line_is_cut_between_buttons():
    line = [("Sign", 10, 0, 40, 20), ("out", 45, 0, 70, 20), ("Archive", 120, 0, 180, 20)]
    assert [t for t, _ in words_to_phrases([line])] == ["Sign out", "Archive"]


def test_word_drawn_as_an_icon_is_not_in_the_way():
    from findpress.commands import Command

    page = {"role": "Pane", "name": "", "children": [
        {"role": "Button", "name": "Cloud Shell Editor (console) quickstarts"},
        {"role": "Hyperlink", "name": "display_settings Console"}]}
    assert top("console", from_tree(page)) == "display_settings Console"
    tab = Command("Button - Angular Material", "TabItem")
    assert search("material", [tab, Command("Angular Material", "Hyperlink", in_page=True)])[0].role == "Hyperlink"


def test_connect_keeps_other_servers_and_a_backup(tmp_path):
    from findpress.connect import NAME, add, config_files

    packaged = tmp_path / "local/Packages/Claude_abc/LocalCache/Roaming/Claude"
    roaming = tmp_path / "roaming/Claude"
    packaged.mkdir(parents=True)
    roaming.mkdir(parents=True)
    old = '\ufeff{"mcpServers": {"other": {"command": "x"}}, "theme": "어둡게"}'
    (roaming / NAME).write_text(old, encoding="utf-8")
    files = config_files({"LOCALAPPDATA": str(tmp_path / "local"), "APPDATA": str(tmp_path / "roaming")})
    assert files == [packaged / NAME, roaming / NAME]
    exe = r"C:\Users\me\findpress-env\Scripts\python.exe"
    assert [add(f, exe) for f in files] == ["added", "added"]
    new = json.loads((roaming / NAME).read_text(encoding="utf-8"))
    assert new["theme"] == "어둡게" and new["mcpServers"]["other"] == {"command": "x"}
    assert new["mcpServers"]["findpress"] == {"command": exe, "args": ["-m", "findpress", "mcp"]}
    assert (roaming / (NAME + ".before-findpress")).read_text(encoding="utf-8") == old
    assert add(roaming / NAME, exe) == "already there"


@pytest.mark.parametrize("broken", ["{ not json", "[]", '{"mcpServers": []}'])
def test_connect_leaves_a_broken_file_alone(tmp_path, broken):
    from findpress.connect import add

    f = tmp_path / "c.json"
    f.write_text(broken, encoding="utf-8")
    with pytest.raises(ValueError):
        add(f, "x")
    assert f.read_text(encoding="utf-8") == broken
