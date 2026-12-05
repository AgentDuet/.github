## AgentDuet

**AgentDuet connects AI agents to real phone calls and messaging.** It handles the carrier side
(SIP trunking, phone numbers, WhatsApp, web chat) and hands your code the conversation: a live,
two-way audio stream for calls, and messages for chat. You bring the agent.

[Website](https://www.agentduet.com) · [Documentation](https://docs.agentduet.com/) ·
[Python SDK on PyPI](https://pypi.org/project/agentduet/)

### Open-source repositories

| Repository | What it is |
|---|---|
| [agentduet-adapters](https://github.com/AgentDuet/agentduet-adapters) | Model adapters for the Python SDK's `VoiceAgent`: Gemini Live, xAI Grok Voice, Alibaba Qwen-Omni, Amazon Nova Sonic |
| [agentduet-pipecat](https://github.com/AgentDuet/agentduet-pipecat) | Phone and WhatsApp calls in any [Pipecat](https://github.com/pipecat-ai/pipecat) pipeline (`pipecat-agentduet`) |
| [agentduet-samples](https://github.com/AgentDuet/agentduet-samples) | Use cases (AI receptionist, appointment booking, document collection, outbound feedback) and integrations (Bedrock AgentCore, ElevenLabs, LangGraph, MCP, n8n, Make, Vapi and more) |
| [agentduet-desktop](https://github.com/AgentDuet/agentduet-desktop) | AgentDuet Desktop: answers your phone, or records it, on your own machine |
| [voice-cloning-tts](https://github.com/AgentDuet/voice-cloning-tts) | A real-time text-to-speech server: register a voice from a short sample, then stream speech in it over a WebSocket |
| [.github](https://github.com/AgentDuet/.github) | Our engineering policy as code: the checks and reviews every pull request goes through |

### Contributing

Pull requests are welcome. Start with the five-minute
[contributor guide](https://github.com/AgentDuet/.github/blob/main/CONTRIBUTOR_GUIDE.md):

- Sign off every commit (`git commit -s`).
- Every pull request runs automated checks and an AI code review. From a fork, a maintainer
  approves the checks to run first.
- Answer each review comment, then the pull request can be merged.

The full rules are in [POLICY.md](https://github.com/AgentDuet/.github/blob/main/POLICY.md).

### Security

Please don't report a vulnerability in a public issue. Use **Security → Report a vulnerability** on
the affected repository, or email **security@b3networks.com**.

### Licence

Our repositories are Apache-2.0 (agentduet-pipecat: BSD-2-Clause), © B3Networks Pte Ltd.
