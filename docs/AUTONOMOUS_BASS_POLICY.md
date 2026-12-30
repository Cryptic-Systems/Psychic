# Autonomous bass target policy

## Scope
This is the first deterministic step toward autonomous target setting. It runs on the host/control thread after a completed whole-track scan. It does not run in the audio callback, modify live parameters, or bypass the shared headroom allocator.

## Evidence
- Whole-track bass prominence and spectral confidence.
- Existing confidence-rated traits: consistently loud, bass prominent, transient rich.
- Host-resolved low-frequency output capability and confidence.
- Listener bass preference and confidence.
- Available positive headroom and a host safety ceiling.

A missing or low-confidence device profile is treated as unknown. Unknown output capability never triggers virtual bass. Current low-pass prominence cannot distinguish 808, kick-driven, melodic, or continuous-sub material, so the policy does not invent those labels.

## Output and safety
The policy returns a bounded shelf target, an optional conservative virtual-bass recommendation for sparse low end on a confidently limited output, a crossover suggestion, confidence, and reason flags. Positive target is clamped to both available headroom and the supplied maximum. Zero headroom means zero positive target.

This is a recommendation, not an applied control. The host must combine it with UnifiedHeadroomAllocator, device safety limits, and time-smoothed control publication. Manual EQ is unaffected.

## Validation
autonomous_bass_policy_tests covers sparse versus bass-prominent content, dense/transient restraint, unknown-device fail-closed behaviour, limited-output strategy, listener preference, malformed input, and zero-headroom behaviour.

## Not yet implemented
Musical section/form detection, genre/production embeddings, dedicated bass-source classification, harmonic generation and equal-loudness matching, longitudinal self-calibration, neural inference/training, and end-to-end Android route metadata integration.


## Shared headroom allocation

`AutonomousBassPolicy::allocate_shared` accepts the existing shared `HeadroomDemand` for bass, adaptive EQ, preamp and auto-gain. It inserts the autonomous bass target into the bass consumer slot and delegates the complete distribution to `UnifiedHeadroomAllocator`. The returned grant, not the unconstrained recommendation, is the maximum amount the host may publish to the bass controller. Peak reduction and safety margin are reserved before any consumer receives budget.

This remains a control-thread operation. The host should pass one coherent demand snapshot for all enhancement stages; it must not independently add the recommendation to another bass request.


## Structural transition cues

The host-side TrackSectionTransitionDetector is the first structural-awareness primitive. It compares eight spectral bands and the energy envelope, requires a spectral change plus a sustained level shift across consecutive blocks, applies a cooldown, and emits a short confidence-weighted rising/falling cue. It uses fixed memory and no model inference.

This is not verse/chorus/drop classification. It intentionally reports only section-like transitions; labels require broader temporal context, beat/onset features, and a representative labelled evaluation set. The PCM scan session now feeds detector cues into the whole-track analyzer. Explicit host transition evidence is preserved whenever its confidence is stronger. Precomputed-measurement-only scans continue to rely on host-supplied transition evidence.


## Model-training preparation

TrackContentFeatureExtractor produces a versioned 19-value, normalized feature vector from completed offline analysis. It includes eight spectral-band prominence values, log spectral centroid, spectral flatness, bass prominence, crest/dynamics, silence and section-transition ratios, true-peak confidence, output-reduction requirement, and spectral confidence.

The schema is deterministic and independent of playback device labels. Feature order and names are stable within schema version 1; any reorder, semantic change, or normalization change requires a schema-version increment. It deliberately does not fabricate tempo, genre, instrument identity, or section labels.

This is a feature contract, not a trained model. A responsible training pipeline still needs a licensed and diverse dataset, human-verified labels, track-level train/validation/test separation to prevent leakage, class-balance checks, calibration, and cross-genre/device evaluation. GitHub Actions can automate reproducible feature extraction, tests, training and artifact checks; hosted runner compute and storage remain finite. Heavy training can be delegated to explicitly configured external compute. Model inference must remain on the host/control thread and publish only bounded recommendations; audio processing stays deterministic DSP.


## Bass character intelligence (existing deterministic baseline; Stage 3)

`BassCharacterIntelligence` classifies completed whole-track summaries into deep-sub-dominant, upper-bass-dominant, transient-weighted, broad/balanced, or indeterminate. It requires at least eight seconds of programme, five seconds active audio, and at least 0.70 spectral confidence. Labels include bounded confidence and explicit evidence bits.

The existing classifier uses energy-averaged 50/100 Hz prominence bands versus 200/400 Hz prominence bands, plus the 90th-percentile crest and recurring high-crest duration ratio. A transient-weighted label therefore requires both a high crest percentile and recurring high-crest time; one isolated peak is insufficient. Weak or conflicting evidence remains indeterminate. These thresholds are a provisional deterministic baseline, not calibrated final boundaries. In particular, 50/100 Hz band centres do not provide a dedicated 20–60 Hz sub-bass measurement. The acoustic-first research plan audits actual filter responses, adds finer low-frequency and temporal-envelope measurements where justified, and calibrates rules against a blinded independent gold set.

These are measurable spectral/dynamic characters, not source identities. The current scan summary cannot reliably distinguish sparse 808-like sub notes from continuous sub, nor prove that transients are kick drums rather than other percussion. Those finer labels require a temporal low-band envelope/periodicity feature pipeline and labelled evaluation data. Rule outputs are provisional machine classifications, not independent gold labels. Synthetic recipe agreement is only a controlled diagnostic. No autonomous control is applied by this classifier; its report is an advisory input for a later policy integration stage.


## Stage 4 — character-aware autonomous bass policy

The autonomous bass policy now consumes the Stage 3 `BassCharacterReport` from the completed scan. Its decision includes the selected character and classifier confidence for diagnostics. Deep-sub- and upper-bass-dominant material receive restrained shelf targets; transient-weighted material receives a stronger reduction to limit peak stress and pumping risk. Broad/balanced material retains the base policy. Low-confidence or indeterminate analysis applies a conservative reduction rather than guessing.

This is still a target recommendation, not direct DSP application. The target is passed through `UnifiedHeadroomAllocator` alongside EQ, preamp and auto-gain demands; the granted bass amount is the only amount a host should apply. The host must use the granted value, not the requested target. Output capability confidence and listener preference confidence retain their existing gates. No virtual-bass synthesis is enabled by this change.


## Stage 5 — predictive bass guard

The live adaptive controller now consumes its existing rolling section-transition signal. When a rising section is confidently established, a bounded anticipatory hint temporarily trims up to 1.25 dB from positive auto-bass shelf enhancement. The trim attacks smoothly and releases over a longer interval when the signal returns to steady or falling behaviour. It never increases bass, never deepens a negative shelf setting, and does not alter manual EQ.

The guard is applied on the existing audio processing path using fixed-size controller state and arithmetic only; it performs no allocation, locking, or external calls. The normal shared headroom allocator and limiter remain in force. A rising trend hint is a local envelope prediction, not a song-structure prediction: it cannot anticipate a drop before the audio's rolling level trend begins to rise. That limitation is intentional until stronger, time-aligned section cues can be supplied by the host.


## Harmonic virtual-bass policy — Stage 6

Harmonic virtual bass is a bounded audibility cue, not reproduction of missing
sub-bass. The host/control-thread policy enables it only when all of these are
true:

- Automation is explicitly enabled.
- The output is confidently classified as a phone, tablet, or laptop speaker.
  Unknown routes, headphones, Bluetooth endpoints, USB DACs, car audio, and
  home stereo fail closed.
- Whole-track bass-character analysis has sufficient data and confidently
  reports deep-sub-dominant material.
- At least 1 dB of host-reported shared headroom is available.

Transient-weighted, upper-bass-dominant, broad/balanced, indeterminate, and
low-confidence material receive no virtual-bass recommendation. Device-specific
amount caps are conservative policy values, not measured speaker limits. The
host must still apply the decision through its shared-headroom allocator and
existing smoothed auto-VB control path.

The speaker DSP path now uses a smoothly bounded nonlinear harmonic cue. Its
recursive filter state is retained when only intensity changes; coefficients
are rebuilt only on sample-rate or speaker-mode changes. The processor no
longer reconfigures the filters on every audio block. The callback uses fixed
per-channel state and performs no allocation or locking.

Validation covers policy gating, generated third-harmonic energy, bounded finite
output for over-range samples, and equivalence of contiguous versus split-block
processing when intensity is unchanged. These are deterministic DSP regressions,
not proof of perceived improvement across real speakers. The host must supply a
reliable output profile and headroom value; this policy is not yet wired to an
Android route adapter or a live host calibration pipeline.
