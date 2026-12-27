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

The native web panel ships as a source module for the dashboard. Its integration
is tracked in [palaia #1316](https://github.com/byte5ai/palaia/issues/1316).
Updating the image alone cannot replace the dashboard's page header or install
the web panel. Screen-only dashboards continue to use an on-demand compatibility
view. Their generic website sign-in prompt does not apply to Phone.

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
   Check the dot's identity and context with a fictional assignment. Choose **Browser ausblenden**
   in the web view or **Telefon** in the compatibility view to return to the panel. Look for one playback and one microphone stream,
   with no unexpected streams. A stream count alone cannot confirm the
   speaker, speech quality or retention of context. The screen carries
   pixels and input, no client microphone or speaker.
5. With one active microphone and one active playback stream, choose
   **Testanruf starten**. Use **Zum Chat** to return to the chat.
   The local peer sends a short tone followed by silence. It counts
   returning packets above a signal threshold. The two meters show peak
   levels for the outgoing tone and the incoming audio over ten seconds.
   Expand **Technische Details** for the measured packet counts. Ask the dot by typing to
   speak during the test. The count cannot identify speech. **Anruf stoppen**
   ends this test early. Muted or paused streams block the test. A gap
   of one second, fewer than 450 distinct packets out of the expected 500
   or less than 100 ms of total signal makes the result unusable. No other party is connected.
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
The add-on does not persist audio, transcripts or browser sessions. Service
providers have their own data policies.

## Native panel integration

Bundle a reviewed copy of [web/phone.js](web/phone.js) with the dashboard.
The add-on serves no web content on the dashboard origin. The module exports
`mount(host, open, RFB)`. Pass an empty element, an async function creating a
new ticketed screen WebSocket for this installation, and the dashboard's noVNC
constructor. Call the returned cleanup function when leaving the route.

The first connection sends the text frame `palaia.phone/v1` on open. The
existing screen relay carries text and binary messages unchanged. Ignore a
binary RFB banner that crossed the opening request. Phone sends an initial JSON
snapshot and updates it when state changes. The schema contains only the
protocol version, revision, scene, allowed actions, browser availability,
route states, two arrays of 100 coarse peaks (0–127), remaining milliseconds
and packet counts. Each command contains exactly `action` and `revision`.
The controller validates both against the current session. No command accepts
a URL, browser arguments, credentials, phone number or audio data.

A second ticketed WebSocket is only needed to see the browser. The noVNC client
waits for the RFB banner and replies in binary. Closing the viewer leaves the
controller and ChatGPT running. Without a native control session, a binary
viewer also gets the compatibility panel. Both views use the same controller.

## Diagnostics and development

The only MCP tool is the read-only `get_audio_health`. It reports path
availability, counts and ambiguity. It cannot navigate, sign in or start a
call. The supervisor uses HTTP at `/mcp` and the dashboard uses the VNC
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
