# Tonal and Harmonic Specialist

**Status:** diagnostic measurement foundation and a research-only shared-evidence adapter exist; specialist packaging and independent learning are not yet complete.

## Existing components

The repository currently contains research-side C++ components and tests for:
- per-Bark-band partial spectral flatness;
- local spectral peak prominence, concentration and frequency;
- harmonicity and its resolution, window, noise, inharmonicity and transient counterfactuals.

The Bark tonality extractor is currently compiled into a dedicated test executable from `tests/psychoacoustic_tonality_features.cpp`. It is deliberately test-side and is not part of the production DSP library. Harmonicity research components are similarly guarded by dedicated tests.

## Shared evidence adapter

`evidence_adapter.py` serializes one already-computed 24-band Bark feature frame into the common evidence contract. It emits frame-scoped, namespaced measurements for partial spectral flatness, peak prominence, peak-energy concentration and peak frequency. Extractor abstentions remain explicit null-valued statuses. No confidence is invented.

The adapter requires caller-supplied frame timing and explicit sample rate, FFT size, hop size, window identity, PSD normalization and PSD reference. It verifies that frame index and time bounds agree with the declared hop and FFT duration, and bounds sample rate/frame index. Per-band support coverage is the observed valid-bin count divided by the expected bin count; unsupported bands can carry zero support with an explicit `not_observable` status. Coverage is spectral-bin coverage, not temporal coverage or confidence. Measurements retain `dsp_proxy` provenance.

**This adapter does not calculate a PSD, select a window, normalize a spectrum, or make the Tonal extractor production-ready.** It is a serialization boundary for the existing research measurement output. It must not be connected to the shared-scene runner until the PSD producer and metadata semantics are defined and independently tested.

## What these measurements do not establish

These features are not a complete Tonal specialist and do not currently provide:
- calibrated pitch or note transcription;
- melody or chord recognition;
- perceptual tonal salience or masking strength;
- a human-reviewed Tonal label taxonomy;
- a trained model or held-out human-gold evaluation.

Partial spectral flatness, local peaks and harmonicity are signal descriptors. They must not be interpreted as perceptual labels or allowed to directly change masking strength.

## Initial specialist direction

Build a bounded, auditable Tonal measurement stack around:
1. resolved spectral evidence and frequency geometry;
2. harmonic peak relationships with explicit resolution/aliasing limits;
3. pitch-track continuity only where evidence supports it;
4. temporal stability and confidence/abstention;
5. separate feature families for harmonic, inharmonic, noisy and transient material.

Keep per-band evidence and track-level summaries distinct. Do not collapse all Tonal behaviour into one score.

## Next work

1. Identify or define the canonical PSD producer and its window/normalization/hop metadata contract before runtime integration.
2. Continue adversarial rendered counterfactuals for pure tones, harmonic stacks, missing fundamentals, inharmonic partials, noisy bands, transients, vibrato, detuning and competing sources.
3. Connect the adapter to the C++ diagnostic output only through an explicit, test-only boundary with reproducible PSD metadata.
4. Promote only stable measurement code into a specialist-owned source module after tests establish its numerical and runtime contract.
5. Define a human-review taxonomy before any perceptual classifier or Gold/Silver training.
6. Compare Tonal-only baselines before permitting its evidence to influence Spatial or other specialists.

## Runtime and provenance

Current C++ diagnostics are bounded and allocation-free in their extraction path. Keep them diagnostic-only and separate from playback/masking controls. Any offline Python orchestration belongs on a worker path. Synthetic construction truth, DSP proxies, Silver and human Gold remain distinct provenance classes.
