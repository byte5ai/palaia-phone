# palaia add-on: Phone

> [!WARNING]
> **Experimental, nothing to install yet.** This repository starts empty.
> There is no image, no release and no entry in palaia's add-on list.

An add-on for [palaia](https://github.com/byte5ai/palaia) that is meant to let
AI assistants make phone calls through [sipgate](https://www.sipgate.de/). The
first target is ChatGPT's dots; the add-on's tools will be available to every
AI app connected to palaia.

## What is known so far

- **sipgate flow** connects phone calls to an AI agent and takes care of
  telephony, speech recognition and speech output
  ([documentation](https://flow.sipgate.io/)). It is one candidate for the
  connection; nothing is decided.
- **Outgoing AI calls need approval by sipgate.** They are switched on only on
  request and after a review by sipgate's support
  ([outbound calls](https://flow.sipgate.io/api/guides/outbound-calls.html)).

This project is not affiliated with sipgate or OpenAI.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under the [MIT License](LICENSE).
