# Stage 2: output-device intelligence foundation

## Scope

This stage introduces a host-side output-device profile model. It is deliberately
separate from the real-time processing callback and does not change the C ABI,
Flutter package, native library name, backend lifecycle, or current playback
behaviour.

## Route classification and manual selection

A host may supply a detected route category and a confidence value. The model
accepts an automatic classification only at or above 0.65 confidence. Unknown
or uncertain routes resolve to a conservative unknown profile with no positive
adaptive-bass or total-boost allowance.

An explicit user selection takes precedence over automatic classification and
is treated as a known category selection, not as an acoustic measurement. The
supported categories include phone, tablet and laptop speakers; headphones,
wired headphones and Bluetooth headphones; USB DAC; car audio; home stereo;
and custom/unknown.

The model does not probe the operating system or infer hardware capability from
a product name. The host remains responsible for supplying trustworthy route
metadata. Route-change monitoring and platform-specific classification belong
in host/backend integration work, not in this portable policy header.

## Evidence-based route classification

The portable policy now exposes a route-evidence classifier that consumes
host form factor, transport type, sink/media capability, and explicit route
usage. Built-in outputs are classified using the host form factor; a phone's
built-in route therefore cannot become a laptop speaker. Wired, Bluetooth,
and USB transports map to conservative output categories. Bluetooth by itself
never implies car audio: car classification requires explicit host-provided
car-route evidence. Invalid non-sink or non-media endpoints resolve to unknown.

The classifier deliberately does not parse display names. Names are useful for
display and diagnostics, but are not reliable proof of transport, device class,
or acoustic capability. Platform hosts must supply route evidence from their
audio-device APIs. If those APIs cannot distinguish a car route reliably, the
host must report Bluetooth headphones/unknown rather than guessing car audio.

## Conservative policy templates

Each category has initial enhancement ceilings and a bass-protection start
frequency. These are conservative policy templates used to limit future
enhancement decisions. They are not measured frequency-response curves, safe
sound-pressure limits, or guarantees about a particular speaker or headphone.
Unknown and custom profiles default to zero positive adaptive boost until a
more trustworthy capability basis is available.

## Acoustic calibration input

A profile can carry eight measured correction values aligned with the current
whole-track scanner's eight diagnostic bands. Calibration is accepted only when
all values are finite and bounded, at least three measurements are represented,
and confidence is at least 0.5. Invalid calibration is rejected atomically;
partial or malformed measurements never leak into a resolved profile.

This stage defines validation and transport of calibration data only. It does
not yet implement a measurement wizard, microphone capture, room correction,
or automatic EQ. A calibration must be based on actual measurements; device
names and category defaults must never be presented as acoustic calibration.

## Validation

The output_device_intelligence_tests target covers conservative unknown fallback,
automatic classification confidence, manual override precedence, calibrated
profile acceptance, and rejection of malformed/inadequate calibration data.
All profile resolution is fixed-size, deterministic, allocation-free, and
suitable for host-side use. It is not called from the audio callback.

## Stage 8 — public host route-evidence bridge

Psychic now exposes the portable route-evidence classifier through the stable
C ABI as dsp_classify_output_route. The input is explicit host form factor,
transport, route usage, sink/media capability, and an opaque route identity.
The result returns the resolved device category, confidence, conservative
enhancement ceilings, bass-protection frequency, and the same route identity.

The Flutter FFI package exposes matching evidence/profile types and a
control-thread classifyOutputRoute method. Numeric enum ordinals are fixed in
the C header and mirrored by Dart enum order. Device display names are not
accepted as classifier inputs. Unknown, non-media, and communications-only
routes resolve conservatively; Bluetooth does not imply car audio. Car audio
requires explicit platform route-usage evidence.

The Psychic repository contains no Android Kotlin/Java application adapter.
Therefore this bridge does not itself fix Android route detection. Resonate's
Android host must gather the platform's host form factor, output transport,
media capability, and explicit car usage (where available), then pass them
through this API. If car usage cannot be proven, pass ordinary Bluetooth or
unknown. It must update route identity and reclassify on every route change.
Until that adapter is integrated and tested on physical devices, do not claim
the phone/car misclassification is fixed end-to-end.
