# Left the group

Leave the Telegram groups and channels you forgot you joined, all in one go, from a page on your own computer.

![Chats sorted into Leaving, Not sure and Staying](docs/sort.jpg)

A few years of crypto "signals", betting tips and airdrops add up, and finding each one again to leave it by hand is slow. This app lists everything you are in, suggests what looks like spam, lets you change any of it, and then leaves the ones you chose.

## Try it without a Telegram account

You need [Python 3.11 or newer](https://www.python.org/downloads/).

```bash
git clone https://github.com/yusuf-muibi/left-the-group.git
cd left-the-group
python -m venv .venv
.venv/bin/python -m pip install -e .        # Windows: .venv\Scripts\python
.venv/bin/python -m left_the_group --demo
```

The demo uses invented chats. The code is `12345` and the password is `demo`.

## Use it on your account

1. On Windows, double-click `start.cmd`. Elsewhere, run the last command above without `--demo`. The page opens at http://localhost:8420.
2. The first time, get a free key from [my.telegram.org/apps](https://my.telegram.org/apps). Telegram asks every app for one.
3. Enter your number, the key and the code Telegram sends you.
4. Sort your chats, press Leave, check the list and type LEAVE.

![Names of chats closing up as they are left](docs/leaving.jpg)

## What keeps you safe

* **Nothing is left without you.** Suggestions come from the chat's name. You see the full list before it starts, and you can stop halfway.
* **Your own groups are locked.** The app refuses to leave a chat you own or help run, and checks again before each one.
* **Private chats and bots are never touched.**
* **Your login stays with you.** It is kept in `.left-the-group` in your home folder, outside this code. Whoever has the `.session` file there can use your Telegram, so never share it. Log out in the app deletes it.
* **Only your computer can reach the page.** It listens on 127.0.0.1 and refuses requests from other websites.
* **It goes slowly on purpose.** One chat every 3 to 6 seconds, and it waits when Telegram asks. Going faster can get an account limited.

Leaving cannot be undone from here. Public chats keep a Rejoin link, private ones need a new invite.

## How it is built

| File | What it does |
|---|---|
| `left_the_group/rules.py` | Suggests leave, keep or not sure from a name, including names in fancy lettering |
| `left_the_group/service.py` | The steps, and every check before a chat is left |
| `left_the_group/telegram.py` | The only file that talks to Telegram, through [Telethon](https://docs.telethon.dev) |
| `left_the_group/demo.py` | A stand-in for Telegram, used by the demo and the tests |
| `left_the_group/server.py` | The local web server |
| `left_the_group/web/` | The page, in plain HTML, CSS and JavaScript with no build step |
| `docs/decisions.md` | What was decided and why |

```bash
.venv/bin/python -m pip install -e ".[test]"
.venv/bin/python -m pytest
```

## Licence

The code is under the [MIT licence](LICENSE). The typefaces, [Anybody](https://github.com/Etcetera-Type-Co/Anybody) and [Schibsted Grotesk](https://github.com/schibsted/schibsted-grotesk), are under the SIL Open Font License, included beside them. This project is not made by or connected to Telegram.
