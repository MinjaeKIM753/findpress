<p align="center"><img src="header.png" width="820" alt="findpress: press Ctrl+Alt+/ in any Windows app, type export, and Enter presses File, Export as PDF. No mouse, no AI, no network."></p>

> **Early prototype.** On Windows, CI presses real buttons in a test window and in a Chrome page, and an Electron app was read by hand. Few everyday apps have been tried yet, so expect rough edges.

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
| `Ctrl+Enter` | only show where it is, without pressing |
| `Esc` | close |

<p align="center"><img src="palette.png" width="560" alt="The palette open over Windows Notepad. Before typing it lists New, New Window, Open, Save, Save As, Print, Undo and Find with their menus and shortcuts, 44 in this app."></p>
<p align="center"><sub>Over Notepad, before typing anything. The menus are closed and it still finds what is inside.</sub></p>

The Windows key finds apps, files and settings. findpress finds the buttons inside the app you already have open.

## An AI told you to click something?

Paste the sentence. findpress finds the button it names and draws a frame around it.

<p align="center"><img src="where.png" width="640" alt="A Korean sentence saying to click the button API 및 서비스 사용 설정 is pasted into the palette. The palette lists that one button and an orange frame marks it on the web page in Chrome."></p>

No AI is used here either. It looks for button names inside the sentence.

## What you can type

| You type | It finds | Why |
|---|---|---|
| `export` | File > Export as PDF | name |
| `file pdf` | File > Export as PDF | place + name |
| `expand` | an icon with no label | its tooltip |
| `notifications` | an icon with no label or tooltip | its id in the app, `openNotifications` |
| `top right` | the remaining icons there | their place in the window |
| `percent` | 백분율 | common commands work in English and Korean |
| `ㅂㅂㅇ` | 백분율 | Korean initials |

If another app already holds `Ctrl+Alt+/`, findpress takes `Ctrl+Alt+K` instead and says so when it starts. Pick your own with `findpress --hotkey ctrl+alt+j`.

Buttons that are switched off are shown greyed out and cannot be pressed.

## How it works

```mermaid
flowchart LR
  A[Current window] -->|UI Automation, one call| C[List of commands]
  A -->|classic menu bar| C
  A -->|web page, asked again until complete| C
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

| Kind of app | What is found |
|---|---|
| Classic Windows apps | buttons, and every menu item even while the menu is closed |
| Chrome (Edge is built the same way, not measured yet) | browser buttons and the page: links, buttons, clickable text and images, frames, shadow DOM |
| Electron apps | same as a web page |
| Newer apps with their own menus | buttons; menu items only while the menu is open |
| Games, and pages drawn on a canvas | nothing, they expose no buttons |
| Apps running as administrator | nothing, unless findpress runs as administrator too |

Browsers describe a page only after someone asks. The first list can hold just the browser's own buttons, and the page follows in about a second.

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
