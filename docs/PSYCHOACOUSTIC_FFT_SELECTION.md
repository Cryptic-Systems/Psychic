# Psychoacoustic FFT Selection — Evaluation Plan v0.1

Status: candidate shortlist and benchmark protocol. No FFT dependency is selected or vendored by this document.

## Decision constraints

The transform implementation must satisfy all of the following before adoption:

1. Supported desktop and mobile targets in the existing CI matrix.
2. Explicit, reviewable license compatible with Psychic's distribution model; pin an exact upstream version/commit and retain required notices.
3. No heap allocation, planning, locks, lazy initialization, or hidden first-use work in the processing/analysis hot path. Setup and plan creation occur before streaming.
4. Caller-owned, preallocated input/output/work buffers, or a demonstrated allocation-free execution API.
5. Correct single- and double-precision strategy consistent with the engine's `DSP_USE_DOUBLE` configurations. Do not silently downcast or mix normalization conventions.
6. Defined real-input one-sided spectrum behaviour, normalization, and treatment of DC/Nyquist bins.
7. Deterministic behaviour within documented floating-point tolerances across repeated runs and supported compiler configurations.
8. Benchmarks for representative transform sizes, channel counts, sample rates, and target architectures.
9. Numerical agreement against an independent slow reference implementation for impulse, DC, bin-centred sine, off-bin sine, and broadband noise.
10. No dependency that introduces unacceptable binary size, build complexity, or platform-specific maintenance.

## Candidates to investigate

| Candidate | Why evaluate it | Risks / questions to verify |
|---|---|---|
| PFFFT | Small C implementation; SIMD-oriented; attractive for fixed-size real-time transforms. | Supported transform lengths and precision; SIMD/compiler coverage; caller work-buffer requirements; exact license and notices; performance on ARM and x86. |
| KissFFT | Compact C implementation and straightforward integration surface; useful portable baseline. | Scalar/SIMD performance; exact precision configuration; allocation behaviour of plan/configuration versus execution; exact license and notices. |
| PocketFFT | Portable C++ implementation with broad transform support; useful as a correctness/performance comparator. | Header/build footprint; temporary allocation behaviour in the chosen API; compiler support; exact license and notices. |
| Platform-native transforms (e.g. Accelerate/vDSP) | May offer excellent performance on specific platforms. | Would create divergent numerical paths and maintenance; not a portable primary implementation. Evaluate only as optional platform-specific acceleration after a portable baseline exists. |
| Small in-tree radix-2 reference FFT | No third-party runtime dependency; useful as a deterministic test oracle for power-of-two cases. | Must not become the production default without independent review, extensive correctness tests, and performance evidence. |

The table is a research shortlist, not a license or safety approval. Verify current upstream license text, version, API guarantees, and build instructions directly before any code is vendored or linked.

## Benchmark protocol

Benchmark transform execution separately from setup and separately from the Bark aggregation stage.

For each candidate/configuration, record:
- transform length, hop length, window length, sample rate, channel count, precision;
- plan/setup time and persistent memory;
- caller work-buffer size;
- execution median, p95, p99, maximum observed, and coefficient of variation over a fixed long run;
- cycles or elapsed time per sample where reliable;
- cold-start versus warmed execution;
- allocation count and bytes during repeated execution;
- numerical error versus reference (max absolute, RMS error, and integrated-power error);
- output determinism and denormal/subnormal behaviour;
- compiler, optimization flags, CPU architecture, OS, and CI runner identity.

Do not describe the maximum observed duration as a formal worst-case execution-time proof. CI timing is comparative evidence on hosted runners; device-specific profiling and stress tests remain necessary.

## Initial transform sizes to compare

Do not freeze one size until latency and low-frequency resolution are considered together. Benchmark a modest grid, for example:
- 256, 512, 1024, 2048, and 4096 point transforms;
- 25%, 50%, and 75% overlap where supported by the analysis scheduling design;
- mono and stereo;
- 44.1, 48, 88.2, and 96 kHz where supported by the product.

These are evaluation points, not a commitment to all configurations. The chosen analysis window/hop must be tied to an explicit feature-age and latency budget.

## Correctness reference

Implement a deliberately slow DFT in test-only code for small vectors. Use it to validate FFT output independently of the production candidate. For every test vector, document the forward-transform sign convention and normalization.

Required fixtures:
- impulse: flat magnitude spectrum;
- constant/DC input: energy only at DC;
- bin-centred sine: energy concentrated at expected bin(s);
- off-bin sine: leakage pattern is stable and energy conserved;
- Nyquist-frequency alternating sequence: correct Nyquist-bin handling;
- silence: finite zero energy, with dB floor applied only at conversion;
- seeded noise: Parseval/integrated-power agreement within a declared tolerance.

The Bark feature extractor must consume a normalized power spectrum contract, not FFT-library-specific raw magnitudes.

## Selection gate

Select a production FFT only after:
1. upstream license and provenance are verified;
2. allocation-free execution is demonstrated by instrumentation;
3. numerical tests pass against the reference DFT and Parseval checks;
4. the candidate builds on every supported CI target;
5. representative performance and memory results are recorded;
6. the selected transform/window/hop combination meets the agreed feature-age budget.

Until then, the Bark mapper remains independent of any FFT library and no FFT dependency is added to the build.


## Candidate spike: KISS FFT (test-only)

Inspected upstream KISS FFT at commit
`de93ec32a1bed6360d6c37a71bea4d984394bb42` (repository:
`https://github.com/mborgerding/kissfft`). The pinned source and BSD-3-Clause
license text are copied under `tests/third_party/kissfft/`; each source file
retains its upstream copyright and SPDX header.

Verified from the pinned source/API:
- The real forward transform accepts even-length real input and writes
  `N/2+1` complex bins.
- Floating-point forward transforms are unnormalised.
- `kiss_fft_scalar=double` is a supported compile-time configuration.
- Plan storage can be sized first and supplied by the caller to
  `kiss_fftr_alloc`, avoiding its plan-allocation path.
- The real transform uses a plan-owned temporary complex buffer and writes to
  a separate caller-provided output buffer.
- The generic butterfly path allocates temporary memory for factors other
  than 2, 3, 4, and 5; the complex in-place path also allocates a temporary
  buffer. Therefore, allocation-free execution is conditional on using
  out-of-place operation and lengths whose internal factorization stays in
  the 2/3/4/5 set. This is a material constraint, not a general guarantee.

The test-only spike compiles the pinned C sources in double precision, uses
caller-owned plan memory, supplies distinct input/output buffers, and
replaces KISS FFT's allocator hooks with counters. It checks sizes 64 through
4096 against the independent DFT for small vectors and Parseval energy for all
sizes. The allocator counter must remain zero during every tested transform.
The vendor sources are compiled without fast-math and with strict-aliasing
optimizations disabled because the upstream real-transform implementation
views paired real samples through its complex input representation.

This is not a production selection. The spike is isolated under `tests/` and
is not linked into `dsp_engine`. Its tests establish correctness and
allocation behaviour only for the tested configurations; performance,
mobile/desktop device profiling, compiler matrix results, and long-run
stress remain open gates.

### Candidate disposition

- **KISS FFT:** strongest first prototype because the upstream source exposes
  a double-precision build and caller-owned plan storage. Conditional
  allocation behaviour is now explicitly tested for the selected radix set.
- **PFFFT:** not suitable as the sole default while Psychic's default path is
  double precision; its upstream interface is single-precision only.
- **PocketFFT:** retains value as a double-precision comparator, but its
  vector-based interface and internal temporary-memory behaviour need
  dedicated allocation instrumentation before it can meet the worker contract.

No production FFT dependency has been added. The next gate is cross-platform
CI for this candidate spike, followed by reproducible execution benchmarks
against the reference and a second candidate if the results justify it.

The current CI workflow configures Android with `DSP_BUILD_TESTS=OFF`, so this
test-only candidate is exercised by the desktop test jobs but is not currently
compiled by the Android job. Android candidate validation remains explicitly
open. Both new psychoacoustic test executables undefine `NDEBUG` before
including `<cassert>`, so their checks remain active in the Release CI
configuration.

### Reproducible KISS FFT timing harness

A manual benchmark executable is available as
`psychoacoustic_kissfft_benchmark` when `DSP_BUILD_TESTS=ON`. Run it from
the build directory (or the platform's corresponding configuration output
directory). It prints CSV to standard output; redirect that output to a file
when retaining a run.

The harness evaluates 256, 512, 1024, 2048, and 4096 point transforms for
one and two channels. Each case uses caller-owned plan storage and preallocated
input/output buffers, performs warm-up, then times 31 batches of 1,000
iterations. It reports plan setup time, mean and percentile batch-normalized
time per transform, maximum observed batch-normalized time, coefficient of
variation, allocation-hook counts, and plan storage bytes. Setup and execution
are reported separately. The allocation counters are test instrumentation,
not a system-wide allocator tracer.

Run comparisons on an otherwise idle machine, in a Release build, with the
same compiler, flags, power policy, and thermal state. Preserve the emitted
CSV together with OS, CPU, compiler/version, build flags, and commit SHA.
Repeat complete process runs; do not treat one hosted CI run as a stable
performance ranking. The batch-normalized percentiles describe variation
between timed batches, not individual-call latency distributions or formal
worst-case execution time. This harness measures the FFT only: it excludes
windowing, Bark aggregation, worker scheduling, ring-buffer transfer, and
end-to-end feature age. No timing threshold is enforced in CI.
