# Changelog

## 0.0.1-beta.7

- Speak to ChatGPT in the test call. The call only sent a short beep, which a
  voice chat does not treat as speech, so ChatGPT heard nothing and stayed
  silent.
- Tell a page on the wrong audio device apart from a second tab, so that the
  Phone page can name the real cause.
- Requires palaia 3.1.0-rc9, the first version that reads the memory limit from
  its new place in the catalog entry.

## 0.0.1-beta.6

- Let ChatGPT hear the phone. Firefox recorded its own playback instead of the
  phone's microphone, and Phone then asked to close a second tab that did not
  exist.
- Accept a page that plays through more than one audio stream.

## 0.0.1-beta.5

- Ask palaia for 2 GB of memory and let Firefox use less. ChatGPT nearly
  filled the 1 GB limit, so pages could stall. Requires palaia 3.1.0-rc7.
- Restart the browser from the Phone page whenever no test runs. The sign-in
  survives.
- Open ChatGPT alone, without Firefox's privacy notice in a second tab.
- Start the audio services only once PipeWire answers. On a slow start,
  WirePlumber gave up and the add-on stopped.

## 0.0.1-beta.4

- Match palaia's native Phone viewer. The add-on greets noVNC directly and
  keeps the browser running when the operator hides it or reconnects.
- Remove the Tk panel and its runtime dependency. Phone requires native web
  controls, available in palaia 3.1.0-rc2. The remote viewer is available
  only for an active ChatGPT browser.
- Complete the display handshake during health checks so repeated checks
  leave the viewer available for sign-in.

## 0.0.1-beta.3

- Move browser ownership, audio checks, metering and call cancellation into a
  background controller that stays alive across dashboard disconnects.
- Add a native web panel for compatible dashboards. It only opens the remote
  browser view on request. Existing dashboards retain the previous controls
  on demand until the panel is integrated into the hub.
- Share one session across views and reject stale commands. Keep MCP read-only.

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
