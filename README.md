<p align="center"><img src="header.png" width="820" alt="findpress shows you where the button is, in any Windows app. Your AI says: Click Start free trial. You wonder where that is. On your real screen an orange frame surrounds the button with the note Click here."></p>

<p align="center">
<a href="https://github.com/MinjaeKIM753/findpress/actions/workflows/test.yml"><img src="https://github.com/MinjaeKIM753/findpress/actions/workflows/test.yml/badge.svg" alt="tests"></a>
<img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0067c0" alt="Windows 10 and 11">
<img src="https://img.shields.io/badge/license-MIT-green" alt="MIT license">
</p>

"Click Settings, then the gear." **Where?**

An AI can tell you which button to press, but not where it is on your screen. findpress draws a frame around it, in the app you have open.

<p align="center"><img src="demo.gif" width="720" alt="A GitHub page in Chrome. An orange frame appears around the Code button with the note Step 1, Click Code. The mouse clicks it, a menu opens, and a second frame appears around Download ZIP."></p>
<p align="center"><sub>"How do I download this project?" The AI points, you click, and it moves on to the next step.<br>Recorded on Windows with <a href="tests/demo/record.py">this script</a>, which also makes the clicks. The wait at the start is shortened.</sub></p>

- **Works in the apps you already use.** Browsers, Electron apps, classic Windows apps and the taskbar. No plugin in any of them.
- **Finds what you see, not what the app calls it.** If a button says *Start free trial* but reports itself as `cta-primary-7f3`, findpress still finds it.
- **It points, you press.** The AI cannot click unless you start findpress with `--allow-press`.
- **Useful without an AI too.** `Ctrl+Alt+/` opens a search box for every button and menu in the current app.

## Install

You need [uv](https://docs.astral.sh/uv/) (`winget install astral-sh.uv`). It keeps findpress apart from your other Python projects.

```powershell
uv tool install --python 3.13 "findpress[mcp] @ git+https://github.com/MinjaeKIM753/findpress"
& "$(uv tool dir --bin)\findpress" connect
```

The second line adds findpress to the Claude desktop app. Quit the app when it asks, open it again, and try:

> Where is the button to turn on dark mode? Show me with findpress.

It adds one entry to the app's settings file, keeps your other servers, and leaves a backup beside it.

<details><summary>Claude Code, other AI apps, or without uv</summary>

To type just `findpress`, run `uv tool update-shell` once and open a new terminal.

**Claude Code:** `claude mcp add findpress -- findpress mcp`

**Other apps that support MCP:** run the command `findpress` with the argument `mcp`.

**Without uv** (Python 3.11 or newer). Use a folder of its own, because the MCP library needs newer packages than some web projects accept:

```powershell
python -m venv $HOME\findpress-env
& $HOME\findpress-env\Scripts\pip install "findpress[mcp] @ git+https://github.com/MinjaeKIM753/findpress"
& $HOME\findpress-env\Scripts\findpress connect
```

</details>

## What the AI can see

| Tool | What the AI gets |
|---|---|
| `windows` | titles of open windows, and the taskbar |
| `buttons` | names of the buttons and text in one window |
| `icons` | small pictures of the buttons that have no name, and nothing else on the screen |
| `show` | draws the frame. With `wait`, also whether you clicked it |
| `press` | only with `findpress mcp --allow-press` |

These results go to the AI app you connected, so names and text in a window it reads leave your PC the same way your chat does. findpress itself has no server and collects nothing.

## Without an AI: a search box for buttons

Run `findpress`, then press `Ctrl+Alt+/` in any app.

<p align="center"><img src="palette.png" width="560" alt="The palette open over Windows Notepad. Before typing it lists New, New Window, Open, Save, Save As, Print, Undo and Find with their menus and shortcuts, 44 in this app."></p>
<p align="center"><sub>Over Notepad, before typing anything. The menus are closed and it still finds what is inside.</sub></p>

| Key | What it does |
|---|---|
| type | search buttons, menus, tabs and checkboxes |
| `Enter` | press it |
| `Ctrl+Enter` | only show where it is |
| `Esc` | close |

The palette makes no network call. You can also paste a whole sentence from any chat, and it finds the button the sentence names:

<p align="center"><img src="where.png" width="560" alt="A Korean sentence saying to click the button API 및 서비스 사용 설정 is pasted into the palette. The palette lists that one button and an orange frame marks it on the web page in Chrome."></p>

### What you can type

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

## How well it works

Every button and link visible on the screen, asked for by the name a person sees. It counts only if the first answer is in the right place. Measured on 2027-01-01 with [this script](tests/real/score.py), not signed in anywhere.

| | first answer is right |
|---|---|
| Chrome, 7 pages | **267 of 270** |
| Edge, the same 7 pages | **261 of 264** |
| VS Code | **63 of 69** |

The pages: Google Cloud Vision, its setup guide, Angular Material, GitHub, YouTube, Korean Wikipedia and Naver. Most misses are names that appear several times on one screen, such as `Windows` on YouTube.

### Buttons that lie about their name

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

### Which apps work

```
findpress check
```

This lists each open app with how many things can be pressed, what share of its buttons have a name, and how long reading took. It prints app names and counts, never window titles.

| Kind of app | What is found |
|---|---|
| The taskbar | open and pinned apps, tray icons |
| Classic Windows apps | buttons, and every menu item even while the menu is closed |
| Chrome and Edge | browser buttons and the page: links, buttons, clickable text and images, frames, shadow DOM |
| Electron apps | same as a web page |
| Newer apps with their own menus | buttons; menu items only while the menu is open |
| Games, and pages drawn on a canvas | text that OCR can read, no icons |
| Apps running as administrator | nothing, unless findpress runs as administrator too |

Browsers describe a page only after someone asks. The first list can hold just the browser's own buttons, and the page follows in about a second.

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

## Similar tools

| | Finds by | Needs an AI | Points on your screen |
|---|---|---|---|
| **findpress** | reported names, OCR and icon names in one search | optional | yes |
| [screen-mcp-overlay](https://github.com/abdallah913/screen-mcp-overlay) | reported names; OCR as a separate tool | yes | yes, with more kinds of drawings |
| [Pupil](https://github.com/ADevillers/Pupil) | the app's structure | yes | yes, and can act for you |
| [clicky-windows](https://github.com/AbhishekVulla/clicky-windows) | a vision model guesses from a screenshot | yes | yes |
| [Fluent Search](https://www.fluentsearch.net/docs/Search%20apps/In-window%20search) | reported names | no | previews the result |

From their own documentation on 2027-01-01, not from a side by side test. screen-mcp-overlay also hides every window from the AI until you share it, which findpress does not do.

## Limits

- Windows only. Apps running as administrator are invisible unless findpress runs as administrator too.
- An icon with no name is sent to the AI as a small picture. The search box can only list it by its place, such as `top right`.
- Some apps show nothing to other programs. The OP.GG desktop app is one: its taskbar icon is found, the buttons inside are not.
- A signed-in Google Cloud console, games and remote desktops have not been measured.

## Development

```
pip install -e ".[dev]"
pytest
findpress find export --file fixtures/editor_synthetic.json
```

Search runs on any OS. The tests that open a real window and press its controls run on Windows only.

MIT
