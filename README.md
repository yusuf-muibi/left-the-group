# Left the group

[![Test](https://github.com/yusuf-muibi/left-the-group/actions/workflows/test.yml/badge.svg)](https://github.com/yusuf-muibi/left-the-group/actions/workflows/test.yml)

Leave the Telegram groups and channels you forgot you joined, all in one go, from a page on your own computer.

![Chats sorted into Leaving, Not sure and Staying](docs/sort.jpg)

A few years of crypto "signals", betting tips and airdrops add up, and finding each one again to leave it by hand is slow. This app lists everything you are in, suggests what looks like spam, lets you change any of it, learns from your changes, and then leaves the ones you chose.

**[Try it in your browser](https://yusuf-muibi.github.io/left-the-group/)** with 48 invented chats. No account, no install.

## Use it on your account

You need [Python 3.11 or newer](https://www.python.org/downloads/). On a Mac or Linux, type `python3`.

```bash
python -m pip install https://github.com/yusuf-muibi/left-the-group/archive/refs/heads/main.zip
python -m left_the_group
```

On Windows you can also [download the code](https://github.com/yusuf-muibi/left-the-group/archive/refs/heads/main.zip), unzip it and double-click `start.cmd`.

1. The page opens at http://localhost:8420.
2. The first time, get a free key from [my.telegram.org/apps](https://my.telegram.org/apps). Telegram asks every app for one.
3. Enter your number, the key and the code Telegram sends you.
4. Sort your chats, press Leave, check the list and type LEAVE.
5. When it finishes, it asks Telegram for your list again and tells you which chats are really gone.

Add `--demo` to the second command to practise on invented chats first.

![Names of chats closing up as they are left](docs/leaving.jpg)

## What keeps you safe

* **Nothing is left without you.** Suggestions come from the chat's name. You see the full list before it starts, and you can stop halfway.
* **Your own groups are locked.** The app refuses to leave a chat you own or help run, and checks again before each one.
* **Private chats and bots are never touched.**
* **Your login stays with you.** It is kept in `.left-the-group` in your home folder, outside this code. Whoever has the `.session` file there can use your Telegram, so never share it. Logging out deletes it, and can erase your word list and history too.
* **Only your computer can reach the page.** It listens on 127.0.0.1 and refuses requests from other websites.
* **It goes slowly on purpose.** One chat every 3 to 6 seconds, and it waits when Telegram asks. Going faster can get an account limited.

Leaving cannot be undone from here. Public chats keep a Rejoin link, private ones need a new invite.

## How it is built

```mermaid
flowchart LR
  page[Page in the browser] -->|on your computer| server[server.py, local web server]
  page -->|online demo| worker[online.js, Python in the browser]
  server --> api[api.py]
  worker --> api
  api --> service[service.py, steps and safety checks]
  service --> rules[rules.py and habits.py]
  service --> gateway{gateway.py}
  gateway --> telegram[telegram.py, the real thing]
  gateway --> demo[demo.py, invented chats]
```

The online demo is not a copy. It runs the same Python as the app, through [Pyodide](https://pyodide.org), with invented chats in place of Telegram. The code that talks to Telegram is not even in it.

| File | What it does |
|---|---|
| `rules.py` | Suggests leave, keep or not sure from a name, including names in fancy lettering |
| `habits.py` | Notices when you sort the same kind of chat the same way, and offers to do the rest |
| `service.py` | The steps, and every check before a chat is left |
| `gateway.py` | What the app needs from Telegram, so the real one and the invented one are interchangeable |
| `telegram.py` | The only file that talks to Telegram, through [Telethon](https://docs.telethon.dev) |
| `web/` | The page, in plain HTML, CSS and JavaScript with no build step |

[What was decided and why](docs/decisions.md) has the reasoning.

```bash
python -m venv .venv
.venv/bin/python -m pip install -e ".[test,dev]"     # Windows: .venv\Scripts\python
.venv/bin/python -m pytest
.venv/bin/python scripts/build_site.py && .venv/bin/python -m pytest tests/browser
```

Every push runs the tests on Linux and Windows, checks types and style, and walks through the online demo in a real browser. The demo is only published when all of that passes.

## Licence

The code is under the [MIT licence](LICENSE). The typefaces, [Anybody](https://github.com/Etcetera-Type-Co/Anybody) and [Schibsted Grotesk](https://github.com/schibsted/schibsted-grotesk), are under the SIL Open Font License, included beside them. The online demo includes Pyodide, under the Mozilla Public License 2.0. This project is not made by or connected to Telegram.
