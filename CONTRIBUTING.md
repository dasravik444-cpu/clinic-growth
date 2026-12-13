# Contributing to Clinic Growth

Thanks for helping. Clinic Growth is a small project, so every fix counts.

## Good places to start

Look for issues labelled **good first issue**. Each one says what to change and
how to check it. Comment on an issue before you start so two people don't do
the same work.

## Set up

```bash
git clone https://github.com/<your-username>/clinic-growth
cd clinic-growth
pip install -r requirements.txt
node --test demo/engine.test.js
python3 -m pytest -q
```

All tests should pass before you open a pull request. The Python tests need the
packages in `requirements.txt`; without them they fail at import.

## Ground rules

- **No real data in git.** The repository is public. Never commit lead lists,
  patient details, rosters, keys, `settings.txt` or anything under `secrets/`.
  `.gitignore` covers these; please don't work around it.
- **Patients first.** The receptionist talks to real patients. It must never
  give medical advice, and it should hand over to clinic staff when unsure.
- **Keep changes small.** One fix per pull request, with a test where it makes
  sense.
- **Write for non-programmers.** Clinic staff and the owner read the docs, so
  use plain words and exact commands.

## AI-assisted contributions

Using AI tools is fine. You must understand your change and be able to answer
questions about it in review.

## License

By contributing, you agree that your work is released under the
[MIT License](LICENSE).
