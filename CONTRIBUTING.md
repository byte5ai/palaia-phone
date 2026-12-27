# Contributing to the palaia phone add-on

This repository is for palaia's experimental phone add-on. palaia itself,
including the add-on supervisor and the add-on index, lives in
[byte5ai/palaia](https://github.com/byte5ai/palaia).

## Development setup

```bash
git clone https://github.com/byte5ai/palaia-phone.git
cd palaia-phone
script/setup      # turns on the git hooks in .hooks/
```

## Branches and pull requests

`main` is protected: every change goes through a pull request, the `ci-lint`
check must pass, and the branch must be up to date with `main`. Nobody pushes
to `main` directly; the pre-push hook in `.hooks/` refuses it. The first pull
request that brings code also brings its own tests as a required check.

- Work on a branch with a conventional prefix (`feat/`, `fix/`, `chore/`,
  `docs/`) and conventional commit messages.
- One logical change per pull request.
- Never commit credentials, real phone numbers, call recordings or
  transcripts of real calls. Tests use invented data and place no real calls.

## Versions and releases

There is no release yet. Before the first one, `VERSION` and `CHANGELOG.md`
are added; versions follow SemVer.

## Issues

Every issue has a **Type** (Bug, Feature or Task), open issues have exactly
one **Progress** value, optionally a **Priority** (Urgent, High, Medium,
Low) and any number of tags (labels).

- Bug: behaves differently than intended, regressions included.
  Feature: changes what the product can do. Task: everything else.
- Progress: Needs triage (from outside, not looked at yet), Accepted,
  Needs info (waits for the reporter), In progress, Needs maintainer (waits
  for a decision or approval), Blocked (external).
- Whoever sets Needs info, Needs maintainer or Blocked says in a comment
  what is missing.
- Blocked by another issue: set the "blocked by" dependency.
- An issue is declined by closing it as "Not planned" or "Duplicate", with a
  comment.
- Set field values through the API only with `POST …/issue-field-values`,
  never with `PUT`.

## Security

Report a vulnerability privately through GitHub's "Report a vulnerability"
on this repository, not in a public issue.
