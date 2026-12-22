# Tonal and Harmonic Specialist

**Status:** diagnostic measurement foundation exists; specialist packaging and independent learning are not yet complete.

## Existing components

The repository currently contains research-side C++ components and tests for:
- per-Bark-band partial spectral flatness;
- local spectral peak prominence, concentration and frequency;
- harmonicity and its resolution, window, noise, inharmonicity and transient counterfactuals.

The Bark tonality extractor is currently compiled into a dedicated test executable from `tests/psychoacoustic_tonality_features.cpp`. It is deliberately test-side and is not part of the production DSP library. Harmonicity research components are similarly guarded by dedicated tests.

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

1. Inventory and adversarially test the existing Bark tonality and harmonicity modules.
2. Establish a versioned Tonal evidence adapter to the shared specialist contract.
3. Add synthetic counterfactuals for pure tones, harmonic stacks, missing fundamentals, inharmonic partials, noisy bands, transients, vibrato, detuning and competing sources.
4. Promote only stable measurement code into a specialist-owned source module after tests establish its numerical and runtime contract.
5. Define a human-review taxonomy before any perceptual classifier or Gold/Silver training.
6. Compare Tonal-only baselines before permitting its evidence to influence Spatial or other specialists.

## Runtime and provenance

Current C++ diagnostics are bounded and allocation-free in their extraction path. Keep them diagnostic-only and separate from playback/masking controls. Any offline Python orchestration belongs on a worker path. Synthetic construction truth, DSP proxies, Silver and human Gold remain distinct provenance classes.
