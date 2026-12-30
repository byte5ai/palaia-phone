# palaia Phone (Beta)

Phone is an experimental [palaia](https://github.com/byte5ai/palaia) add-on for
testing a voice session and a local SIP phone in one Linux container. The
existing ChatGPT dot handles the conversation. Phone moves audio directly,
without a transcription service or a second agent.

**Scope** — The audio controller runs independently of the interface. Two synthetic tests check the
audio paths and an internal SIP peer with the browser closed. This build has
no external dialer, sipgate credentials, or public telephone connectivity.
Native Voice support and conversation latency need an interactive test.

## Dashboard support

Beta 7 requires palaia 3.1.0-rc7 or newer. palaia then gives the add-on the
2 GB of memory its catalog entry asks for (`container.memory_mb`). ChatGPT in
Firefox nearly fills the 1 GB that every add-on had before.
The dashboard renders the controls and meters directly. Only the ChatGPT
browser uses the remote screen. Updating the add-on image alone cannot
install the dashboard controls.

## Operator guide

1. Install **Phone (Beta)** from the official catalog. The
   signed entry describes the ports and network access. Review the
   resolved image digest before installation.
2. Open Phone from the signed-in dashboard. Choose **Audiotest starten**.
   The first check sends 600 Hz towards the phone and 1 kHz towards the
   browser. It requires both tones on the intended paths and checks for
   leakage. The second runs two independent Baresip registrations and calls
   on loopback with two-way G.711 media and hangup. It starts only after
   the first check succeeds. If a check fails, correct the problem and retry
   before opening the browser.
3. After the checks pass, choose **ChatGPT öffnen** to start Firefox ESR.
   **Technische Details** shows the test settings and offers Chromium
   as an additional compatibility check. It failed to open under
   the default restrictions in the first Linux container test. Leave both
   the browser sandbox and the container restrictions in place.
4. Sign in normally, open the existing dot, and start Voice from that
   conversation. Grant the microphone only for that site. Use one tab.
   Check the dot's identity and context with a fictional assignment. Choose
   **ChatGPT ausblenden** to hide the browser while Voice continues running.
   Look for one microphone stream and at least one playback stream,
   with no unexpected streams. A stream count alone cannot confirm the
   speaker, speech quality or retention of context. The screen carries
   pixels and input, no client microphone or speaker.
5. With one active microphone and an active playback stream, choose
   **Testanruf starten**. Use **ChatGPT einblenden** to reopen a hidden
   browser or **Zu ChatGPT** to focus it.
   The local peer says "Hello, this is a test call. Can you hear me?" and
   then stays silent for the answer. It counts
   returning packets above a signal threshold. The two meters show peak
   levels for the outgoing sentence and the incoming audio over ten seconds.
   Expand **Technische Details** for the measured packet counts. The count cannot identify speech. **Anruf stoppen**
   ends this test early. Muted or paused streams block the test. A gap
   of one second, fewer than 450 distinct packets out of the expected 500
   or less than 100 ms of total signal makes the result unusable. No other party is connected.
   If ChatGPT does not load or stops responding, restart the browser from the
   Phone page. This keeps the sign-in and is possible whenever no test runs.
6. For a fresh session stop and start the add-on. Removing it in palaia
   tears down the container. Profiles, module IDs and test samples are
   ephemeral. Closing the dashboard alone leaves the session running.

| Client | Playback | Microphone |
| --- | --- | --- |
| Browser | `bob_to_phone` | `phone_microphone` from `phone_to_bob.monitor` |
| SIP | `phone_to_bob` | `bob_to_phone.monitor` |

Both buses use mono at 48 kHz. The add-on creates them in its own PipeWire
session. It does not mount host devices, publish host ports or change host
defaults. Network access is for the browser. Use palaia's isolated network
and authenticated screen relay only. Never publish either container port.
The add-on does not persist audio, transcripts or browser sessions. Firefox keeps
no disk cache, because the profile lives in memory ([policies.json](policies.json)).
Service providers have their own data policies.

## Native panel integration

The hub ships its own Phone interface. [web/phone.js](web/phone.js) is a
reference client used by this repository's offline browser tests. The
add-on serves no web content on the dashboard origin.

The first connection sends the text frame `palaia.phone/v1` on open. The
existing screen relay carries text and binary messages unchanged. Phone sends an initial JSON
snapshot and updates it when state changes. The schema contains only the
protocol version, revision, scene, allowed actions, browser availability,
route states, the `cause` of the scene `extra` (`device` when a single page
uses another audio device than the phone's, otherwise `tab`), two arrays of 100 coarse peaks (0–127), remaining milliseconds
and packet counts. Each command contains exactly `action` and `revision`.
The controller validates both against the current session. No command accepts
a URL, browser arguments, credentials, phone number or audio data.
While a browser runs and no test does, the action `firefox` restarts it with
the same profile. The new revision answers the command at once, and the scene
stays `voice` with `browser` true until the new browser is open.

Once a browser is running and a native panel is connected, Phone greets new
ticketed WebSockets with a binary RFB 3.8 banner. A second panel ignores this
banner and requests controls as usual. To view the browser, the dashboard
opens a separate socket and lets noVNC answer the banner directly. Only this
binary reply opens a connection to the display. Hiding the viewer leaves the
controller and ChatGPT running. Closing the last panel disconnects the viewer.

## Diagnostics and development

The only MCP tool is the read-only `get_audio_health`. It reports path
availability, counts and ambiguity. It cannot navigate, sign in or start a
call. The supervisor uses HTTP at `/mcp` and the dashboard uses the ticketed
WebSocket at `/websockify`. The same server supports the palaia SDK's stdio
test. Run the following in a development environment with the SDK installed.

```sh
palaia-addon validate .
palaia-addon test .
python3 -B -m unittest discover -s tests -v
script/test-container
```

The container check exercises the web module in Firefox with local fixtures,
checks the real control protocol across a reconnect and runs offline with a read-only
root and no capabilities, prints package versions and removes the test
container. It never signs in. It cannot establish native Voice support,
provider compatibility or real conversation latency.

[Contributing](CONTRIBUTING.md) · [MIT License](LICENSE).
This project is not affiliated with OpenAI or sipgate.
