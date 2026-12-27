# palaia Phone (Beta)

Phone is an experimental [palaia](https://github.com/byte5ai/palaia) add-on for
testing a voice session and a local SIP phone in one Linux container. The
existing ChatGPT dot handles the conversation. Phone moves audio directly,
without a transcription service or a second agent.

**Scope** — The screen opens a regular browser. Two synthetic tests check the
audio paths and an internal SIP peer with the browser closed. This build has
no external dialer, sipgate credentials, or public telephone connectivity.
Native Voice support and conversation latency need an interactive test.

## Operator guide

1. Install **Phone (Beta)** from the official catalog when listed. The
   signed entry describes the ports and network access. Review the
   resolved image digest before installation.
2. Open Phone's screen from the signed-in dashboard. Start Firefox ESR.
   Chromium is an additional compatibility check. It failed to open under
   the default restrictions in the first Linux container test. Leave both
   the browser sandbox and the container restrictions in place.
3. Sign in normally, open the existing dot, and start Voice from that
   conversation. Grant the microphone only for that site. Use one tab.
   Check the dot's identity and context with a fictional assignment. Alt+Tab
   returns to the panel. Look for one playback and one microphone stream,
   with no unexpected streams. A stream count alone cannot confirm the
   speaker, speech quality or retention of context. The screen carries
   pixels and input, no client microphone or speaker.
4. End Voice and close the browser. Choose **Run audio + SIP checks**.
   The first check sends 600 Hz towards the phone and 1 kHz towards the
   browser. It requires both tones on the intended paths and checks for
   leakage. The second runs two independent Baresip registrations and calls
   on loopback with two-way G.711 media and hangup. It starts only after
   the first check succeeds. A failure stops the sequence.
5. After the checks pass, reopen your dot in Voice. Once there is one
   microphone and one playback stream, choose **10-second local call**.
   The local peer sends a short tone followed by silence. It counts
   returning packets above a signal threshold. Ask the dot by typing to
   speak during the test. The count cannot identify speech. **Stop call**
   ends this test early. No other party is connected.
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

The container check builds the image, tests it offline with a read-only
root and no capabilities, prints package versions and removes the test
container. It never signs in. It cannot establish native Voice support,
provider compatibility or real conversation latency.

[Contributing](CONTRIBUTING.md) · [MIT License](LICENSE).
This project is not affiliated with OpenAI or sipgate.
