# Psychic Military — concept note

Status: future research track only. This is not part of the current Psychic/Resonate release plan and must not influence civilian playback behavior.

## Product direction

**Soldier-worn adaptive audio: hearing protection, clear comms, and awareness in one real-time engine.**

The intended wearer experience combines three independently validated functions:

1. **Hearing protection** — a dedicated protective audio path that limits hazardous sound exposure and remains protective under faults.
2. **Communications intelligibility** — speech enhancement and noise management for authorized communications, with bounded latency and a clear fallback.
3. **Situational awareness** — preserve or selectively present relevant environmental cues without allowing an uncertain classifier to suppress critical sounds.

## Non-negotiable safety architecture

- The protective limiter/attenuation path must be deterministic, hardware-bounded where practical, and independent of model predictions.
- ML may recommend adaptation but must never be the sole mechanism enforcing exposure limits or hearing protection.
- Fail-safe behavior on power loss, processor overload, sensor failure, model crash, stale data, or low confidence must be defined and tested.
- Provide immediate wearer override and a clear indication of operating/fault state.
- No automatic suppression of alarms, warnings, distress calls, or other safety-critical cues based only on semantic classification.
- Validate acoustic output, impulse response, exposure limits, latency, intelligibility, localization, and long-duration comfort with qualified independent testing.
- Design for applicable hearing-protection, occupational safety, radio, electromagnetic compatibility, and military procurement requirements with domain experts.

## Research stages (not authorized for implementation yet)

1. Requirements and threat/hazard analysis with hearing-health, acoustics, communications, and human-factors specialists.
2. Bench prototype using non-hazardous controlled audio only.
3. Independent measurement of protection and fail-safe behavior before any adaptive features are enabled.
4. Controlled human-factors evaluation under approved ethical and safety oversight.
5. Shadow-mode adaptive inference; no authority to alter protective limits.
6. Separate validation and certification pathway before any field deployment.

## Relationship to core Psychic

The core Psychic audio-character model may eventually contribute low-level acoustic scene descriptors. It is not itself a hearing-protection system, tactical decision system, or certified communications processor. Any military variant requires a separate safety case, hardware architecture, data governance, validation programme, and release boundary.
