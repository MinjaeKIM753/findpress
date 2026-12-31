<p align="center"><img src="header.png" width="820" alt="findpress: press Ctrl+Alt+/ in any Windows app, type export, and Enter presses File, Export as PDF. No mouse, no AI, no network."></p>

> **Early prototype.** Tested on Windows in CI with a desktop window, Chrome and an Electron app. Few everyday apps have been tried yet, so expect rough edges.

Editors like VS Code have a command palette. findpress aims to bring one to every other Windows app. It reads the buttons and menus the app already exposes to screen readers, so the app needs no plugin.

## Try it

```powershell
python -m venv $HOME\findpress-env
& $HOME\findpress-env\Scripts\pip install git+https://github.com/MinjaeKIM753/findpress
& $HOME\findpress-env\Scripts\findpress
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

## Let an AI point at it

"Click Settings, then the gear." Where? With the MCP server, the AI you already use draws a frame around the button on your real screen. **It points, you click.**

<p align="center"><img src="mcp.png" width="640" alt="An app window with many buttons. An orange frame surrounds the button Start free trial, with the note: Step 1. Click here to start the trial."></p>

Install it in a folder of its own. The MCP library needs newer packages than some web projects accept, so do not mix them. Needs Python 3.11 or newer. In PowerShell:

```powershell
python -m venv $HOME\findpress-env
& $HOME\findpress-env\Scripts\pip install "findpress[mcp] @ git+https://github.com/MinjaeKIM753/findpress"
```

**Claude Desktop:** run this, then quit the app when it asks and open it again.

```powershell
& $HOME\findpress-env\Scripts\findpress connect
```

It adds one entry to the app's settings file, keeps your other servers, and leaves a backup beside it.

**Claude Code:** `claude mcp add findpress -- $HOME\findpress-env\Scripts\python.exe -m findpress mcp`

| Tool | What the AI gets |
|---|---|
| `windows` | titles of open windows, and the taskbar |
| `buttons` | names of the buttons in one window |
| `icons` | small pictures of the buttons that have no name, and nothing else on the screen |
| `show` | nothing, it draws the frame |
| `press` | only with `findpress mcp --allow-press` |

What a tool returns goes to the AI app you connected. The palette on its own sends nothing anywhere.

**Without an AI app:** paste the sentence into the palette, and it finds the button that the sentence names.

<p align="center"><img src="where.png" width="560" alt="A Korean sentence saying to click the button API 및 서비스 사용 설정 is pasted into the palette. The palette lists that one button and an orange frame marks it on the web page in Chrome."></p>

## Buttons that lie about their name

What an app reports is often not what you see. [This page](tests/hard/index.html) collects 22 such buttons. Each is searched by what a person sees, pressed, and the page says which one was really hit.

| | pressed the right one |
|---|---|
| Reported names only (0.3) | 10 of 22 |
| Now (0.4) | **20 of 22** |

| On screen | What the app reports | How it is found |
|---|---|---|
| Start free trial | `cta-primary-7f3` | reads the text with the OCR built into Windows |
| Buy ticket, drawn as a picture | nothing | same |
| Rotate canvas, on a canvas | nothing | same |
| a trash can | class `icon-trash` | icon dictionary, so `delete` finds it |
| 🔔 | 🔔 | icon dictionary, so `notifications` finds it |
| two buttons called Remove | Remove, Remove | the text beside each: `remove invoice b` |
| clickable text | plain text | a real mouse click on the words |
| a bare drawing | nothing | the 2 it misses. Over MCP the AI looks at the picture |

## On real apps

Every button and link visible on the screen, asked for by the name a person sees. It counts only if the first answer is in the right place. Measured on 2027-01-01 with [this script](tests/real/score.py), not signed in anywhere.

| | first answer is right |
|---|---|
| Chrome, 7 pages | **267 of 270** |
| Edge, the same 7 pages | **261 of 264** |
| VS Code | **63 of 69** |

The pages: Google Cloud Vision, its setup guide, Angular Material, GitHub, YouTube, Korean Wikipedia and Naver. Most misses are names that appear several times on one screen, such as `Windows` on YouTube.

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
  A -->|OCR of the window| C
  C --> D[Search as you type]
  D -->|Enter| E[Invoke, toggle, select or expand]
  E -.->|if the control offers none| F[Mouse click]
```

Everything stays on your PC. The palette uses no AI and makes no network call.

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
| Games, and pages drawn on a canvas | text that OCR can read, no icons |
| Apps running as administrator | nothing, unless findpress runs as administrator too |

Browsers describe a page only after someone asks. The first list can hold just the browser's own buttons, and the page follows in about a second.

## Similar tools

| | Finds by | Needs an AI | Points on your screen |
|---|---|---|---|
| **findpress** | reported names, OCR, icon names | optional | yes |
| [Fluent Search](https://www.fluentsearch.net/docs/Search%20apps/In-window%20search) | reported names | no | previews the result |
| [screen-mcp-overlay](https://github.com/abdallah913/screen-mcp-overlay) | reported names, OCR | yes | yes |
| [clicky-windows](https://github.com/AbhishekVulla/clicky-windows) | a vision model guesses from a screenshot | yes | yes |

Taken from their own documentation on 2026-12-31, not from a side by side test.

## Development

```
pip install -e ".[dev]"
pytest
findpress find export --file fixtures/editor_synthetic.json
```

Search runs on any OS. The tests that open a real window and press its controls run on Windows only.

MIT
