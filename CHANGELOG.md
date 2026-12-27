# Changelog

## 0.0.1-beta.2

- Guide operators through audio checks, sign-in, Voice and a local test call
  in a German panel with light and dark themes and a return button in the browser.
- Display signal levels in both directions, a countdown and packet counts.
  Distinguish silence, interruption, cancellation and successful signal detection.
- Require successful audio and SIP checks before browser launch. Block muted,
  paused or ambiguous streams and reject interrupted or incomplete calls.
  Require at least 100 ms of return signal and scope cancellation to one call.

## 0.0.1-beta.1

- Open a visible browser from palaia's dashboard and inspect the two audio paths.
- Test separate input and output with reference tones and two local SIP sessions.
- Connect an active voice chat to the local test phone for a bounded signal check.
- Report audio health over MCP. This beta cannot dial public numbers.
