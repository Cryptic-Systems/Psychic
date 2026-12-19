# Schroeder Spreading Candidate — Implementation Record

Status: equation-derived research candidate; not calibrated or perceptually validated.

## Source equation

The candidate implements the Schroeder Bark-domain spreading curve cited in the calibration provenance contract and in Najaf-Zadeh and Kabal (2006), DOI 10.1109/TSA.2005.855827:

SpFn(delta) = 15.81 + 7.5(delta + 0.474) - 17.5 sqrt(1 + (delta + 0.474)^2) dB.

The implementation defines delta as target maskee Bark minus source masker Bark. It evaluates each nominal band at its center, i + 0.5 Bark, and converts the relative dB contribution to a linear power weight with 10^(SpFn/10).

## API and behavior

The builder is make_schroeder_spreading_candidate in src/audio/psychoacoustic/masking.h. It fills MaskingModelConfig.spreading_weights using row-major [target_maskee][source_masker] indexing. It leaves absolute_threshold_power and masker_offset_db at zero.

The builder is deterministic, performs no allocation or I/O, and clears the output on its only possible failure path. The generated values are finite, nonnegative relative weights. The rounded source constants yield a same-band value near 0.99968021 rather than exactly 1.0. The function does not renormalize this value because doing so would alter the cited curve.

## Discretization limitation

This first implementation point-samples the curve at Bark-band centers. It does not integrate the curve over finite band intervals, account for partial Nyquist support, or adapt the spreading function to masker level or tonality. The point-sampling choice is explicit and tested so a later band-integrated or level-dependent model can be compared without silently changing semantics.

## Evidence and use boundary

Tests check deterministic generation, finite nonnegative bounded weights, the diagonal response, the published curve's positive/negative separation asymmetry, matrix orientation, and use with a single synthetic masker. These are equation and software-contract checks only.

No absolute threshold is populated because the current analyzer's normalized digital power has no universal conversion to acoustic SPL. No tonality correction or temporal masking is included. Keep this candidate in diagnostic/shadow research use; do not use it to drive EQ, gain, bass, headroom, or production playback decisions.

## Independent direct-equation verification

The masking test also evaluates the Schroeder equation directly for each target/masker pair in a test-only reference helper. It does not read the generated matrix. The reference is compared against matrix-based excitation for single-masker, sparse, dense deterministic, and partially valid synthetic spectra. Invalid-band storage is deliberately populated to verify that validity bits, rather than stale array contents, govern the sum. Because this comparison uses the same documented Bark-center sampling convention, it verifies implementation consistency and matrix orientation; it does not measure finite-band discretization error or perceptual accuracy.

## Finite-band integrated candidate

A second builder, `make_schroeder_spreading_band_integrated_candidate`, averages the linear-power Schroeder response over both the unit-width target maskee Bark interval and the unit-width source masker Bark interval. It assumes uniform distribution within each band and uses fixed 8-point Gauss-Legendre quadrature in each dimension. The matrix retains the existing row-major [target][source] orientation. It does not modify the original point-sampled builder.

The test suite independently checks all 576 entries against a 64-by-64 composite midpoint integration oracle. This different numerical method provides a discretization cross-check; its finite grid has its own approximation error, so the test uses a stated tolerance. Selected entries also have fixed regression values. The diagonal is lower than the centre-sampled value because the average includes nonzero Bark separations within the two finite intervals.

This construction is an explicit uniform-within-band averaging convention, not evidence that real masker energy is uniformly distributed in Bark. It does not handle partial Nyquist bands, level/tonality adaptation, absolute hearing threshold, or perceptual calibration. Keep it diagnostic/shadow-only.


## Partial-band and Nyquist-edge verification

The masking test now builds Bark maps at 8, 11.025, and 16 kHz sample rates, where the highest supported Bark band is partial. It places synthetic energy in the exact Nyquist bin and the immediately preceding bin, aggregates that spectrum, and checks that unsupported Bark bands receive no energy. It then runs both point-sampled and finite-band integrated spreading candidates against the partial-band validity mask.

The test deliberately writes large finite sentinel values into unsupported input-band storage and verifies that neither candidate uses them. For every supported target band, the computed excitation is compared with an independently accumulated sum over supported masker bands only; unsupported targets remain invalid and zero. This verifies the software's validity-mask boundary and Nyquist-edge handling across several sample rates. It does not establish that the spreading coefficients model human masking accurately, nor does it resolve how a psychoacoustic model should adapt coefficients for partial bands.


## Synthetic candidate comparison

A deterministic test-only comparison now exercises both discretizations with four constructed Bark-power profiles: an isolated tonal masker, a sparse three-masker profile, a two-tone profile, and a dense deterministic noise-like profile. Each profile is evaluated at three input-power scales. The test checks finite nonnegative outputs, matching validity masks, zero-offset threshold/excitation agreement, observable differences between the two discretizations, and linear scaling with input power.

The dense profile is a mathematical power vector, not rendered noise or an audio corpus. Likewise, the tonal and sparse cases are abstract Bark-band constructions rather than perceptual listening stimuli. These tests characterize how the two matrices respond to controlled inputs; they do not estimate audibility, masking accuracy, or a preferred winner. The comparison intentionally has no pass criterion that rewards one candidate for producing a larger or smaller threshold.


## Per-masker strength adjustment interface

MaskingModelConfig now includes masker_strength_db[24], an optional dB adjustment for each source masker band. Each source contribution is multiplied by 10^(adjustment_db/10) before accumulation into target-band excitation. The existing global masker_offset_db remains a separate post-summation multiplier. A zero-filled configuration preserves previous behavior.

This is an adjustment interface, not a level-dependent psychoacoustic law. The engine does not estimate masker level, tonality, noisiness, or audibility, and does not choose adjustment values. A future estimator must provide documented equations/data, input units, valid level domain, confidence/abstention behavior, and independent numerical tests before populating this vector. Normalized digital power cannot be treated as dB SPL without calibrated signal-chain mapping.

Tests apply distinct positive and negative adjustments to synthetic source bands, verify linear-power contributions, and reject non-finite or overflowing adjustment gains. No preset or adjustment curve is introduced. This remains diagnostic research infrastructure, not a perceptually validated model and must not control production EQ or gain.
