<p align="center"><img src="header.png" width="820" alt="findpress: press Ctrl+Alt+/ in any Windows app, type export, and Enter presses File, Export as PDF. No mouse, no AI, no network."></p>

> **Early prototype.** On Windows, CI opens a small test window, presses the hotkey, types a name and checks that the button was pressed. It also reads Notepad. Few other apps have been tried yet, so expect rough edges.

Editors like VS Code have a command palette. findpress aims to bring one to every other Windows app. It reads the buttons and menus the app already exposes to screen readers, so the app needs no plugin.

## Try it

```
pip install git+https://github.com/MinjaeKIM753/findpress
findpress
```

| Key | What it does |
|---|---|
| `Ctrl+Alt+/` | open the palette over the current app |
| type | search buttons, menus, tabs and checkboxes |
| `↑` `↓` | choose |
| `Enter` | press it |
| `Esc` | close |

<p align="center"><img src="palette.png" width="560" alt="The palette open over Windows Notepad. Before typing it lists New, New Window, Open, Save, Save As, Print, Undo and Find with their menus and shortcuts, 44 in this app."></p>
<p align="center"><sub>Over Notepad, before typing anything. The menus are closed and it still finds what is inside.</sub></p>

The Windows key finds apps, files and settings. findpress finds the buttons inside the app you already have open.

## What you can type

| You type | It finds | Why |
|---|---|---|
| `export` | File > Export as PDF | name |
| `file pdf` | File > Export as PDF | place + name |
| `expand` | an icon with no label | its tooltip |
| `percent` | 백분율 | common commands work in English and Korean |
| `ㅂㅂㅇ` | 백분율 | Korean initials |

If another app already holds `Ctrl+Alt+/`, findpress takes `Ctrl+Alt+K` instead and says so when it starts. Pick your own with `findpress --hotkey ctrl+alt+j`.

Buttons that are switched off are shown greyed out and cannot be pressed.

## How it works

```mermaid
flowchart LR
  A[Current window] -->|UI Automation, one call| C[List of commands]
  A -->|classic menu bar| C
  C --> D[Search as you type]
  D -->|Enter| E[Invoke, toggle, select or expand]
  E -.->|if the control offers none| F[Mouse click]
```

Everything stays on your PC. There is no model and no network call.

## Which apps work

```
findpress check
```

This lists each open app with how many things can be pressed, what share of its buttons have a name, and how long reading took. It prints app names and counts, never window titles.

| Known limit | Reason |
|---|---|
| Games and custom-drawn apps | they expose no buttons |
| Items inside a closed modern menu | they do not exist until the menu opens; classic menu bars are fine |
| Apps running as administrator | run findpress as administrator too |

## Similar tools

[Fluent Search](https://fluentsearch.net) is a full Windows search app whose [in-window search](https://www.fluentsearch.net/docs/Search%20apps/In-window%20search) also finds and clicks buttons in the current app. findpress does only that one job, in a small codebase you can read. It also matches Korean initials and common commands across English and Korean.

## Development

```
pip install -e ".[dev]"
pytest
findpress find export --file fixtures/editor_synthetic.json
```

Search runs on any OS. The tests that open a real window and press its controls run on Windows only.

MIT
