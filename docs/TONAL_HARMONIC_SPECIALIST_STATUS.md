# Tonal/Harmonic specialist research status

**Specialist:** `tonal_harmonic`  
**Current lifecycle:** `feature_validation`  
**Specialist evidence adapter:** `tonal-harmonic-evidence-0.2.0`  
**Shared evidence envelope:** `1.0.0`

## Existing work retained

The Tonal research path already contains two independent measurement components:

1. **Bark PSD descriptors** (`tests/psychoacoustic_tonality_features.*`)
   - 24 Bark bands with explicit Nyquist support.
   - Partial spectral flatness using an explicit numerical PSD floor.
   - Local peak prominence and peak-bin energy concentration.
   - Peak frequency and per-band support/status.
   - Bounded input sizes, finite-value checks and fail-closed output reset.
2. **Harmonicity estimator** (`tests/psychoacoustic_harmonicity.*`)
   - Bounded local-peak selection and integer harmonic-comb matching.
   - Explicit fundamental search range, tolerance and support gates.
   - Abstention for silence, too few peaks and insufficient harmonic matches.
   - Reports structural harmonic evidence, not perceived tonality or a validated pitch estimate.

Both are research/test-side code. Neither is linked into `dsp_engine` or the real-time playback path.

## Shared-scene WAV diagnostic

`tonal_shared_wav_diagnostic` reads the same ephemeral PCM16 WAV used by the shared-scene integration harness. It selects one centered 8192-sample frame with a 4096-sample hop, applies a symmetric Hann window, calculates a one-sided power-per-Hz PSD, and emits 24-band evidence plus bounded harmonic-comb measurements with frame and PSD provenance.

The stereo analysis now computes each channel's spectrum independently and averages channel power. The same PSD is also passed to the existing bounded harmonicity estimator; its candidate fundamental, matched-peak support and harmonic index are serialized as separate frame-scoped `dsp_proxy` evidence. The adapter preserves insufficient-support and abstention states rather than emitting numeric guesses. This prevents anti-phase stereo content from disappearing through pre-FFT waveform downmix. It is still a single mono-equivalent diagnostic PSD: it does not estimate interaural timing, width, localization, or binaural perception.

The regression `tonal_antiphase_stereo_wav_regression` writes an anti-phase stereo 1 kHz tone to a temporary WAV and verifies that the Tonal diagnostic retains its spectral peak. No audio fixture is retained in the repository.

## What the measurements do and do not establish

- Spectral flatness measures the geometric-to-arithmetic PSD ratio within a Bark band; it is not a direct human tonality judgment.
- Peak prominence depends on FFT resolution, windowing, peak neighbourhood and signal mixture. Existing tests explicitly characterize resolution dependence. Values from different analysis configurations must not be compared as if calibrated.
- Harmonic peak matching can identify structure consistent with an integer series. It does not establish musical note, key, chord, melody, instrument, or perceived consonance.
- A frame-level descriptor is not a whole-track summary. Gaps between sampled windows must remain gaps; do not concatenate them or infer continuity.
- Synthetic signals validate mathematical behaviour and failure handling only. They are not human-gold perceptual labels.

## Validation still required

1. Run the registered C++ extractor and harmonicity tests on the exact branch commit.
2. Run the anti-phase stereo WAV regression and the four-specialist shared-scene smoke test.
3. Extend adversarial coverage to multichannel downmix policy, DC/Nyquist boundaries, low sample rates, off-bin and close partials, detuned/in-harmonic stacks, broadband/noise mixtures, and frame selection at track boundaries.
4. Validate PSD normalization and descriptor stability across supported decoders and sample rates.
5. Define the perceptual task/taxonomy separately from the measurement schema.
6. Obtain rights-cleared representative material and blinded human-gold judgments before training or making claims about perceived tonal/harmonic character.

## Resonate integration boundary

Do not copy the research FFT or harmonicity estimator into the playback callback. The next Resonate step is an offline/background-only adapter that consumes existing sampled PCM windows, retains timestamps and gaps, and emits versioned DSP-proxy evidence. It must remain advisory and fail-open. It cannot alter EQ, limiter, gain, routing, playback or manual settings.

No production dependency or DSP engine source list change is required for this research stage.
