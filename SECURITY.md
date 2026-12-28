# Security and privacy

What this project does to protect learners, why, and what is still weak. Checked against the OWASP Top 10:2025 and ASVS 5.0.

## Reporting a problem

Please don't open a public issue. Use **Security > Report a vulnerability** on GitHub, once the owner has switched on private reporting.

## What it does, and why

| Risk | What we do | In plain words |
|---|---|---|
| Someone opens another person's data | Every page looks the item up together with its owner. The wrong person gets "not found" | Being signed in isn't enough. It also has to be yours |
| Stolen passwords | Argon2id, at least 12 characters, common ones refused, 10 tries in 15 minutes for each account | Guessing is slow, and a stolen database doesn't hand over passwords |
| Stolen sign-ins | A random token in a cookie that scripts can't read. The database keeps only its hash. It ends after 3 idle days or 14 in total | Copying the database doesn't let anyone in |
| Another site acting as you | Every change must come from our own pages (`Sec-Fetch-Site`, then `Origin`) | A link in a message can't delete your account |
| Harmful scripts in the page | A strict Content Security Policy with Trusted Types, and all text escaped | If someone slips in a script, the browser won't run it |
| Learners' code | It runs in the learner's own browser, in a worker that can only load Python itself. It's never sent to or run on the server | Code can't reach the site, the account or other people |
| Input made to jam the server | Requests up to 64 KB, code up to 10,000 characters, patterns tested with hostile input | One person can't slow it down for the rest |
| Learners' words going to an AI | Off by default. Emails, keys, and ID, card and phone numbers are taken out first | The learner decides. Taking details out catches most, not all |
| Weak or tampered libraries | Versions locked with fingerprints, checked on every push. The in-browser Python is checked before it's installed | We know exactly what we run |
| Quantum computers | No RSA or elliptic-curve keys in the app. It only hashes | What's left is the HTTPS connection, which should offer X25519MLKEM768 |
| A half-configured server | It won't start without its database and host names | It fails closed, not open |

## Privacy (POPIA)

We keep a username, a nickname, and learning progress. We don't ask for an email address, phone number or ID. Practice code isn't stored. People can download or delete everything themselves, and `python -m khanya purge` removes accounts unused for two years. It has to be scheduled by whoever runs the site.

Under-18s can read and run every lesson but can't open an account yet, because the guardian's permission step isn't built.

## Still weak

Read this before putting it online.

1. **Rate limits live in memory.** They reset on restart, and each server process counts on its own. Step 5.
2. **Python answers are marked in the learner's browser.** Someone determined can fake a pass. Fine for practice, not for certificates or marks that count.
3. **The answers are in this public repository.** The same applies.
4. **One recovery code is the only way back in.** We chose that over collecting email addresses. A lost password and a lost code mean a lost account.
5. **Facilitators sign in with a password only.** Step 6.
6. **Taking details out before the AI isn't perfect.** It can't spot a name or a story. That's why the switch is off until someone turns it on.
7. **There's no record of who changed what in a class.**
8. **It hasn't been tested by an outside security person.** The automated scans find common mistakes, not every one.

Before real people use it, set `KHANYA_PRIVACY_CONTACT`, because the privacy page needs a real address.
