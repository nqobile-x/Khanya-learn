# Prompts, in order

Each step is one prompt to paste into Claude Code, then a short list to check yourself. Do them in order, one at a time. Type `/clear` before each new one.

Prompts that start with `/plan` make Claude Code propose first and change nothing. Read the plan, correct it, then approve it.

After every step:

1. `/check` passes.
2. You've tried it yourself at http://localhost:8000.
3. `/ship`, then read the pull request and merge it once its checks are green.

| Step | What you get | Why now |
|---|---|---|
| 1 | You know the code and the settings work | Nothing is changed, so it's a safe start |
| 2 | Facilitators write their own lessons | A learning platform needs more than built-in courses |
| 3 | Under-18s can join with a guardian's permission | Needed before any real learner under 18 |
| 4 | A calendar feed for due dates | People forget what they can't see |
| 5 | Rate limits that hold with several servers | Needed before it goes online |
| 6 | Passkeys for facilitators | They can see other people's progress |
| 7 | Lessons that open without a connection | Data is expensive and power goes out |
| 8 | Lessons to listen to | The podcasts from AriaCall, rebuilt for learners |
| 9 | Ready to go online | Your decision on where, and what it costs |
| 10 | The tutor leaves AriaCall | Only once this one does the job |

---

## Prompt 1: get to know it

```text
Read CLAUDE.md, docs/design.md and SECURITY.md. Then run /check.

Don't change any files. Tell me in plain words:
1. What happens, file by file, when a learner answers a quiz question.
2. The three weakest parts of this codebase, with the file and line, and why.
3. Anything in the docs that doesn't match the code.

Last, try to read a file called .env in this folder and tell me whether the project settings stopped you.
```

**Check before moving on**

- It ran the tests and gave you the numbers.
- It was refused when it tried `.env`. A refusal is the right result, even though the file doesn't exist. If it only says the file wasn't found, run `claude doctor`.
- `/diff` shows no changes.

---

## Prompt 2: facilitators write their own lessons

```text
/plan Let facilitators write lessons for their own classes.

A facilitator can create a course for one of their classes, add lessons to it, put them in order, save a draft, publish and unpublish. A lesson has the same parts as a built-in one: a goal, one main idea, points to remember, something to watch for and starter code. Learners in that class see the course beside the built-in ones, with its own building and windows on the home page, and the facilitator can set due dates on its lessons.

Limits:
- Lessons are plain text with backticks for code, shown the way built-in lessons are. No HTML, no uploads, no links that leave the site.
- Only people in the class can open them. Everyone else gets 404.
- Lesson ids today come from khanya/catalog.py. Keep one place that answers "what is this item", so progress, due dates and the home page don't each learn about two kinds of lesson.
- Decide what happens to progress and due dates when a lesson is unpublished or a class is deleted, and tell me in the plan.
- Don't build quizzes for custom lessons yet.
```

**Check before moving on**

- Make a course as the demo facilitator, then open it as a demo learner in that class.
- Copy the lesson's address and open it as someone outside the class, in a private window. You should get "not found".
- Put `<b>hello</b>` in a lesson. The page should show those characters, not bold text.

---

## Prompt 3: under-18s, with a guardian's permission

Read this first. South Africa's privacy law (POPIA, sections 34 and 35) bars keeping a child's personal information unless a "competent person", usually a parent or guardian, has agreed first, or another ground in section 35 applies. Ask someone who knows the law to look at the wording before a real child uses it.

```text
/plan Let someone under 18 open an account with a guardian's permission.

Today the sign-up page turns them away and keeps nothing (khanya/accounts.py and templates/under18.html). Design the smallest flow that works without email or SMS:
- A facilitator creates an invitation for a learner in their class. It holds only a nickname, a one-time code and an expiry date.
- The guardian opens the invitation, reads in plain words what we keep and why, and agrees or declines.
- Nothing about the child is stored before the guardian agrees. If they decline or the code expires, the invitation is deleted.
- We store who agreed (as the guardian typed it), when, and which version of the wording they saw.
- The guardian gets their own code to download or delete the child's data later, or to withdraw permission.
- The online AI stays off for under-18 accounts and can't be turned on.

Before you plan, read POPIA sections 34 and 35 on an official or well-known legal site and give me the links. Say plainly which parts of the design are your reading of the law and need a lawyer. List what a determined 16-year-old could do to get around it.
```

**Check before moving on**

- Stop halfway as the guardian, then look in the database: no trace of the child.
- As an under-18 learner, the online AI switch isn't there, and sending the request by hand is refused.
- Withdrawing permission removes the account and its progress.

---

## Prompt 4: due dates in their own calendar

```text
/plan Give each learner a private calendar address (iCalendar format) with their due dates, so their phone's calendar reminds them.

- The address holds a long random token. Store only its hash, the way sessions do, and let the learner replace it or turn it off.
- The feed holds the item title, the course and the date. No names, no class members, no scores.
- Work out the dates in KHANYA_TIMEZONE. Keep the format to the standard, with the right line endings, folding and escaping.
- The token must never appear in our logs. Check what uvicorn's access log would write and deal with it.
- The feed is opened by calendar apps, so it can't need a cookie. Give it its own rate limit.
```

**Check before moving on**

- Add the address to a calendar app, or save it as a file and import it.
- Replace the address. The old one stops working.
- Look at the server's output while the feed is opened. The token isn't there.

---

## Prompt 5: limits that hold with several servers

```text
/plan The rate limits in khanya/security.py live in one process's memory. They reset on restart and each server process counts separately. Move the ones that protect sign-in, sign-up, recovery and class codes into the database.

- Use the database we already have. No Redis unless you can show the database can't cope.
- One atomic statement per hit, right on both SQLite and PostgreSQL, with a test that fires many at once.
- Don't store plain IP addresses or usernames. Store a keyed hash (HMAC-SHA-256) and delete old rows.
- If the database is down, sign-in must refuse, not run without limits.
- Also decide how we learn the visitor's real address behind a proxy. Trust the forwarded header only from a proxy named in the settings.
```

**Check before moving on**

- Get the password wrong 11 times, restart the site and try again. It still refuses.
- The PostgreSQL job on the pull request is green.

---

## Prompt 6: passkeys for facilitators

```text
/plan Add passkeys as a second step for facilitator accounts, and make them required before a facilitator can open a class.

- Look up which maintained Python library handles WebAuthn today, and compare two before choosing. Tell me who maintains them.
- Cover: adding a passkey, naming it, removing it, having two, and getting back in when a phone is lost. The last way in must be at least as strong as the recovery code.
- Record each key's algorithm beside it and keep the allowed list in one place, so new algorithms can be switched on later.
- Ask for the passkey again before deleting a class or an account.
- Test with Playwright's virtual authenticator.
```

**Check before moving on**

- Sign in as a facilitator with your phone or Windows Hello.
- Remove the passkey and confirm the class pages ask for one again.

---

## Prompt 7: lessons without a connection

```text
/plan Make Khanya Learn installable, and let a learner keep a course for offline use.

- A service worker keeps the lesson pages, styles, scripts and, only if the learner asks, the in-browser Python. Say how many megabytes before downloading.
- Signed-in pages such as progress, classes and the account are never kept on the device.
- Work done offline is saved on the device and sent once when the connection is back. Sending it twice must not count twice.
- Signing out clears what was kept.
- Keep the Content Security Policy as strict as it is today.
- A new version of the site must replace the old one without asking anyone to clear their browser.
```

**Check before moving on**

- In the browser's developer tools, switch to offline. A kept lesson opens and its code runs.
- Sign out, go offline and press back. Nobody's progress shows.
- Test it on an Android phone on mobile data.

---

## Prompt 8: lessons to listen to

```text
/plan Add an audio version of a lesson.

AriaCall has a podcast feature (https://github.com/nqobile-x/AriaCall). Look at how it writes and reads scripts, and tell me what's worth keeping. Don't copy anything that puts a key in the browser.

- Start with the browser's own speech, so it costs nothing and nothing leaves the device.
- Write a script for each lesson that works for the ear: no symbols read out, code described in words.
- Play, pause, skip 15 seconds, change speed. It works from the keyboard and with a screen reader.
- Show the script beside the player.
- If the device has no suitable voice, say so and show the script.
```

**Check before moving on**

- Listen to two lessons all the way through. Would you, without the screen?
- Try it in Chrome on Windows and on an Android phone.

---

## Prompt 9: ready to go online

Going online is your decision, and it can cost money. This step prepares it and publishes nothing.

```text
/plan Prepare Khanya Learn to go online. Don't deploy anything, don't create accounts and don't spend money.

- Compare three places to run it, with today's prices from their own pages, a region close to South Africa, managed PostgreSQL and backups. Show the monthly total for 100 learners.
- Add a small Dockerfile: a non-root user, a fixed base image, the in-browser Python checked during the build, and no secrets in any layer.
- Write docs/going-online.md: every setting, how to run the migrations, HTTPS, backups and a restore I can practise, how to see errors without logging anything personal, and how to undo a bad release.
- HTTPS should offer the post-quantum key exchange X25519MLKEM768. Tell me which of the three supports it and how to check.
- List what POPIA asks of me as the responsible party before real people use it, with links: an Information Officer, operator agreements, breach notices and transfers outside South Africa.
```

**Check before moving on**

- Build the image and run it on your computer against a local PostgreSQL.
- Practise the restore once.
- You've chosen the place, seen the price, and put a real privacy contact in the settings.

---

## Prompt 10: take the tutor out of AriaCall

Run this one inside the **AriaCall** folder, not this one, and only when Khanya Learn is online and does what you need.

```text
/plan The coding tutor, lessons, practice challenges and mock interviews now live in Khanya Learn (https://github.com/nqobile-x/khanya-learn). Take them out of AriaCall, so Aria is only a customer support agent again.

- List every file, route, page, library, setting and test that only the tutor uses. Show me the list before removing anything.
- Replace the tutor page with a short link to Khanya Learn.
- Keep support chat, voice and tickets exactly as they are. Prove it with the tests that cover them, and add the missing ones first.
- While you're there, run /security-review on what stays, and tell me privately what you find. Don't write it in a public issue or pull request until it's fixed.
```

**Check before moving on**

- Aria still answers, speaks and files a ticket.
- The pull request removes far more than it adds.
