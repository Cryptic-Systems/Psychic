# Psychoacoustic Spreading Contract — Research Prototype

Status: research-only type and validation prototype. It is not linked into
`dsp_engine`, does not evaluate a spreading equation, and is not a production
runtime API.

## Scope of this milestone

The prototype in `tests/psychoacoustic_spreading_contract.h` establishes a
bounded data contract for the next adapter work:

- Distinct compile-time level tags for normalized digital power, calibrated
  dB SPL, and PEAQ calibrated energy. There are no implicit conversions between
  these tagged types.
- Explicit model family/version, accepted Bark mapping, frequency range,
  level range, and calibration requirement.
- Explicit source validity and calibration evidence status.
- Calibration profile identity matching when a model requires calibration.
- Explicit Bark mapping identity; a Psychic Zwicker grid cannot be passed to a
  PEAQ-mapped model.
- Finite, ordered, non-overlapping target geometry and positive centre
  frequencies are checked before a request is accepted.
- Fixed-capacity arrays with a maximum of 128 source/target bands. No dynamic
  allocation is used by the contract or its validator.
- Explicit statuses for invalid model/geometry/calibration/level, unsupported
  frequency, numerical failure, and unobservable source data.

## Deliberate limitations

This is a contract prototype, not an enforcement or security boundary.
Calibration evidence fields must be populated only from the existing validated
calibration path; the current plain data structure cannot cryptographically
prevent a caller from fabricating evidence. The eventual runtime adapter must
consume an opaque validation receipt or otherwise bind evidence to the
immutable calibration snapshot and current route/configuration identity.

The validator checks a single source masker against a model contract. It does
not yet:
- convert between Bark mappings;
- validate every model's exact physical level semantics or provenance;
- calculate single-masker spreading;
- synthesize multiple maskers;
- calculate a masking index or threshold;
- provide immutable snapshot publication or worker scheduling;
- integrate with the audio callback or production DSP.

The PEAQ reference remains a separate vector-based offline mathematical oracle.
It is intentionally not called from this fixed-capacity contract. The next
adapter milestone should add a fixed-memory PEAQ-style implementation behind
these tagged types and compare it against the independent scalar oracle before
considering any worker integration.

## Verification

The dedicated `psychoacoustic_spreading_contract_tests` target checks:
- compile-time non-convertibility between the three level tags;
- acceptance of a well-formed calibrated SPL request;
- rejection of stale/missing/mismatched calibration identity;
- rejection of a Bark mapping mismatch;
- rejection of out-of-range frequency and level;
- abstention for invalid source evidence;
- fixed-capacity result storage and invalid model metadata.

These are software-contract tests only. They do not establish perceptual
validity, acoustic calibration quality, real-time performance, or safety.
