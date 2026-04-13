<!-- SPDX-FileCopyrightText: 2026 Bora Yarkın -->
<!-- SPDX-License-Identifier: GPL-3.0-only -->

# Contributing to DETYS

Thanks for helping improve DETYS.

## Before you start

- Read the [Code of Conduct](CODE_OF_CONDUCT.md).
- Check open issues and pull requests so work does not overlap.
- For security-sensitive problems, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.

## Development setup

1. Create and activate a virtual environment.
2. Install dependencies with `pip install -r requirements.txt`.
3. Copy `.env.example` into `instance/.env` and set `DATABASE_URL` and `SECRET_KEY`.
4. Apply migrations with `flask db upgrade`.
5. Run the app with `flask run` or `python run.py`.

## Working style

- Keep changes focused and easy to review.
- Update docs when behavior, setup, or workflow changes.
- Add or update tests when changing behavior.
- Avoid committing secrets, local database files, or generated exports.
- If you add new project-authored files, include SPDX headers consistent with the rest of the repo.

## Pull requests

- Use a short, descriptive title.
- Explain what changed, why it changed, and how it was tested.
- Link related issues when relevant.
- Update [CHANGELOG.md](CHANGELOG.md) for notable user-facing or maintainer-facing changes.

## Reporting bugs

- Use the bug report template when possible.
- Include reproduction steps, expected behavior, and actual behavior.
- Share relevant logs, screenshots, or stack traces if they help.

