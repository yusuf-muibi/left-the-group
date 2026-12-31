# What was decided and why

**It runs on your computer, not on a website.** A hosted version would have to hold other people's Telegram logins. That is a risk nobody should take to tidy a chat list.

**You bring your own Telegram key.** Telegram asks each app for an `api_id`. Sharing one in public code breaks its rules and can get accounts blocked, so the page explains how to get one.

**It suggests, you decide.** A name is weak evidence. "Forex Trading Course for Students" has a word from each side, so it goes to Not sure instead of being guessed. When a longer phrase explains a word, the phrase wins: "data mining" is not "mining".

**The server does not trust the page.** To start leaving, the page must send the exact list the person confirmed. If the server's list is different, nothing happens. Chats you run are refused in three places.

**The page asks for progress every half second.** A live connection would be neater, but this survives a refresh, a sleeping laptop and a closed tab with no extra code.

**"Done" is checked.** Telegram can accept a request to leave and still list the chat. When a run ends, the app reads the list again and reports what Telegram says, including anything still there. If it cannot check, it says that instead.

**It learns by counting.** After three chats with the same word go the same way, it offers to move the rest. One chat the other way and the offer goes. There is no model and nothing is sent anywhere, so it can always say why: "You kept 3 chats with movies in the name."

**Logging out asks what to forget.** The login always goes. The history and word list are separate, because the history holds the links for rejoining and someone may want them. Erasing everything removes the folder too.

**The online demo runs the real code.** A second version in JavaScript would drift from the first. The Python runs in the visitor's browser instead, served from the same site, and only downloads (about 6 MB the first time, with the progress shown) when someone scrolls to the demo or presses the button. It never asks for a phone number, so nobody types one into a public website.

**No Windows program to download.** An unsigned program sets off a security warning, and an app that signs in to Telegram should not teach people to click past those.

**No framework.** It is one page with a handful of states. Plain JavaScript is easier to read here than a build step.

## The look

Telegram's blue, turned all the way up. Tangerine always means leaving, mint always means staying, and chalk means undecided.

The idea is crowding. The headline typeface can go from very narrow to very wide, so names start crushed together and spread out when others leave. Each row is measured and solved to fill the width exactly, so the space you see is the space that chat was taking.

Everything that moves is in `web/motion.js`. For people who ask their device for less motion, it stays still.
