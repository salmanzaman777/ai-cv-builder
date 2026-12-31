# Module 6: API and accounts

Claude wrote the code and these notes for me. I reviewed them, and I commit and push every change myself.

## What it does

It puts the app behind a web address, saves the work in a database, and keeps each person's CVs private.

## How it works

1. A page or a program sends a request, such as "here is my answer".
2. The app checks who is asking, then does the work.
3. After every step, the work is saved and encrypted.
4. If the AI fails halfway, the app carries on from the last saved step.

## Main files

- `app/main.py`: the web addresses, which anyone can try at `/docs`
- `app/service.py`: the work behind them
- `app/accounts.py`: sign-up, login and tokens
- `app/store.py`: the database

## My choices

- **Guests can start at once:** nobody needs an account to try the app.
- **Passwords are never stored:** only a scrambled form that cannot be turned back.
- **Emails are not stored either, only a fingerprint:** so a forgotten password cannot be reset.
- **CVs are deleted after 7 days:** they are personal data.

## Tests

163 tests pass, 47 of them new, on a real Postgres database.

## Questions I may be asked

**What is a JWT?**
A signed pass that says who you are and when it ends. Mine holds a random user number and no personal details.

**Can one user open another user's CV?**
No. The app answers "not found", so a stranger cannot even tell that it exists.

**What if I press Send twice?**
Only one answer is saved.
