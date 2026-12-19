#include "audio/psychoacoustic/masking.h"
#include "audio/psychoacoustic/bark_bands.h"

#include <cassert>
#include <cmath>
#include <cstdint>
#include <limits>

using namespace dsp::psychoacoustic;

namespace {
bool near(double a, double b, double tolerance = 1e-12) {
    return std::abs(a - b) <= tolerance;
}
}

// Test-only oracle: evaluate the published curve directly for each pair.
// It intentionally does not read the generated spreading matrix.
double direct_schroeder_weight(std::size_t target, std::size_t masker) {
    const double delta = static_cast<double>(target) - static_cast<double>(masker);
    const double shifted = delta + 0.474;
    const double curve_db =
        15.81 + 7.5 * shifted - 17.5 * std::sqrt(1.0 + shifted * shifted);
    return std::pow(10.0, curve_db / 10.0);
}

void verify_schroeder_against_direct_reference(
    const MaskingModelConfig& generated) {
    const BarkBandPower cases[] = {
        // Single low-frequency masker.
        [] { BarkBandPower x{}; x.valid_mask = 1u << 1; x.power[1] = 0.75; return x; }(),
        // Sparse asymmetric spectrum.
        [] { BarkBandPower x{}; x.valid_mask = (1u << 2) | (1u << 9) | (1u << 17); x.power[2] = 0.1; x.power[9] = 3.25; x.power[17] = 0.625; return x; }(),
        // Dense deterministic spectrum with nonuniform powers.
        [] { BarkBandPower x{}; for (std::size_t i = 0; i < kBarkBandCount; ++i) { x.valid_mask |= 1u << i; x.power[i] = static_cast<double>((i * 7u + 3u) % 19u + 1u) / 23.0; } return x; }(),
        // A partial validity mask with intentionally nonzero invalid storage.
        [] { BarkBandPower x{}; x.valid_mask = (1u << 0) | (1u << 4) | (1u << 5) | (1u << 23); x.power[0] = 2.0; x.power[4] = 0.125; x.power[5] = 1.5; x.power[23] = 0.25; x.power[12] = 1000.0; return x; }()
    };

    for (const BarkBandPower& input : cases) {
        BarkMaskingResult actual{};
        assert(compute_bark_masking_threshold(input, generated, actual));
        assert(actual.valid_mask == input.valid_mask);
        for (std::size_t target = 0; target < kBarkBandCount; ++target) {
            if ((input.valid_mask & (1u << target)) == 0u) continue;
            double direct_excitation = 0.0;
            for (std::size_t masker = 0; masker < kBarkBandCount; ++masker) {
                if ((input.valid_mask & (1u << masker)) == 0u) continue;
                direct_excitation += input.power[masker] *
                                     direct_schroeder_weight(target, masker);
            }
            assert(near(actual.excitation_power[target], direct_excitation, 1e-11));
            // Candidate has no absolute threshold or offset, so threshold equals excitation.
            assert(near(actual.masking_threshold_power[target], direct_excitation, 1e-11));
        }
    }
}

// Independent finite-band oracle: composite midpoint integration, deliberately
// different from the production builder's Gauss-Legendre quadrature.
double midpoint_band_average(std::size_t target, std::size_t masker) {
    constexpr std::size_t subdivisions = 64;
    double sum = 0.0;
    for (std::size_t ti = 0; ti < subdivisions; ++ti) {
        const double target_bark = static_cast<double>(target) +
            (static_cast<double>(ti) + 0.5) / static_cast<double>(subdivisions);
        for (std::size_t si = 0; si < subdivisions; ++si) {
            const double masker_bark = static_cast<double>(masker) +
                (static_cast<double>(si) + 0.5) / static_cast<double>(subdivisions);
            const double shifted = (target_bark - masker_bark) + 0.474;
            const double curve_db = 15.81 + 7.5 * shifted -
                17.5 * std::sqrt(1.0 + shifted * shifted);
            sum += std::pow(10.0, curve_db / 10.0);
        }
    }
    return sum / static_cast<double>(subdivisions * subdivisions);
}


void verify_partial_nyquist_masking(const MaskingModelConfig& point_sampled,
                                   const MaskingModelConfig& band_integrated) {
    // Exercise several Nyquist positions, including a partial top Bark band.
    // The Nyquist endpoint is intentionally populated to verify that the
    // aggregator assigns it only to supported Bark regions.
    constexpr std::size_t fft_size = 2048;
    constexpr std::size_t bin_count = fft_size / 2 + 1;
    const double sample_rates[] = {8000.0, 11025.0, 16000.0};

    for (double sample_rate : sample_rates) {
        BarkBandMap map{};
        assert(make_bark_band_map(sample_rate, map));
        assert(map.valid_mask != 0u);
        assert(map.valid_mask != 0x00FFFFFFu);

        double spectrum[bin_count]{};
        spectrum[bin_count - 1] = 0.75; // exact Nyquist bin
        spectrum[bin_count - 2] = 0.25; // immediately below Nyquist
        BarkBandPower aggregated{};
        assert(aggregate_bark_band_power(spectrum, bin_count, fft_size,
                                         sample_rate, map, aggregated));
        assert(aggregated.valid_mask == map.valid_mask);
        assert(near(aggregated.unmapped_power, 0.0, 1e-12));

        // Unsupported bands must not receive power from the Nyquist edge.
        for (std::size_t band = 0; band < kBarkBandCount; ++band) {
            if ((map.valid_mask & (std::uint32_t{1} << band)) == 0u) {
                assert(aggregated.power[band] == 0.0);
            }
        }

        // Deliberately poison invalid-band storage with finite values. The
        // masking engine must use the validity mask, not stale array contents.
        BarkBandPower input = aggregated;
        for (std::size_t band = 0; band < kBarkBandCount; ++band) {
            if ((map.valid_mask & (std::uint32_t{1} << band)) == 0u) {
                input.power[band] = 1000000.0 + static_cast<double>(band);
            }
        }

        const MaskingModelConfig* candidates[] = {
            &point_sampled, &band_integrated
        };
        for (const MaskingModelConfig* candidate : candidates) {
            BarkMaskingResult result{};
            assert(compute_bark_masking_threshold(input, *candidate, result));
            assert(result.valid_mask == map.valid_mask);

            for (std::size_t target = 0; target < kBarkBandCount; ++target) {
                const std::uint32_t target_bit = std::uint32_t{1} << target;
                if ((map.valid_mask & target_bit) == 0u) {
                    assert(result.excitation_power[target] == 0.0);
                    assert(result.masking_threshold_power[target] == 0.0);
                    continue;
                }

                double expected = 0.0;
                for (std::size_t masker = 0; masker < kBarkBandCount; ++masker) {
                    if ((map.valid_mask & (std::uint32_t{1} << masker)) == 0u) {
                        continue;
                    }
                    expected += aggregated.power[masker] *
                        candidate->spreading_weights[target * kBarkBandCount + masker];
                }
                assert(near(result.excitation_power[target], expected, 1e-11));
                assert(near(result.masking_threshold_power[target], expected, 1e-11));
            }
        }
    }
}


BarkBandPower make_tonal_case() {
    BarkBandPower x{};
    x.valid_mask = (std::uint32_t{1} << kBarkBandCount) - 1u;
    x.power[8] = 1.0;
    return x;
}

BarkBandPower make_sparse_case() {
    BarkBandPower x{};
    x.valid_mask = (std::uint32_t{1} << kBarkBandCount) - 1u;
    x.power[2] = 0.8;
    x.power[7] = 0.15;
    x.power[18] = 0.45;
    return x;
}

BarkBandPower make_dense_case() {
    BarkBandPower x{};
    x.valid_mask = (std::uint32_t{1} << kBarkBandCount) - 1u;
    for (std::size_t i = 0; i < kBarkBandCount; ++i) {
        // Deterministic broadband, noise-like power profile; no audio is stored.
        const std::uint32_t code =
            static_cast<std::uint32_t>((i * 73u + 19u) * (i * 11u + 7u));
        x.power[i] = 0.02 + static_cast<double>(code % 997u) / 997.0;
    }
    return x;
}

BarkBandPower make_two_tone_case() {
    BarkBandPower x{};
    x.valid_mask = (std::uint32_t{1} << kBarkBandCount) - 1u;
    x.power[4] = 0.65;
    x.power[15] = 0.35;
    return x;
}

void verify_candidate_comparison(const MaskingModelConfig& point,
                                 const MaskingModelConfig& integrated) {
    const BarkBandPower cases[] = {
        make_tonal_case(), make_sparse_case(),
        make_dense_case(), make_two_tone_case()
    };
    constexpr double levels[] = {0.01, 1.0, 100.0};

    for (const BarkBandPower& base : cases) {
        double total_difference = 0.0;
        double total_reference = 0.0;
        for (double level : levels) {
            BarkBandPower input = base;
            for (double& value : input.power) value *= level;

            BarkMaskingResult point_result{};
            BarkMaskingResult integrated_result{};
            assert(compute_bark_masking_threshold(input, point, point_result));
            assert(compute_bark_masking_threshold(input, integrated, integrated_result));
            assert(point_result.valid_mask == input.valid_mask);
            assert(integrated_result.valid_mask == input.valid_mask);

            for (std::size_t target = 0; target < kBarkBandCount; ++target) {
                const double p = point_result.excitation_power[target];
                const double b = integrated_result.excitation_power[target];
                assert(std::isfinite(p) && p >= 0.0);
                assert(std::isfinite(b) && b >= 0.0);
                assert(near(point_result.masking_threshold_power[target], p, 1e-11));
                assert(near(integrated_result.masking_threshold_power[target], b, 1e-11));
                total_difference += std::abs(p - b);
                total_reference += std::abs(p);
            }
        }

        // The discretizations must remain observably distinct on these
        // constructed spectra; this is a comparison, not a winner criterion.
        assert(total_reference > 0.0);
        assert(total_difference > 1e-8);

        // Both configurations are linear in input power: scaling the input
        // by 10,000 scales every valid-band excitation by the same factor.
        BarkBandPower unit = base;
        BarkBandPower loud = base;
        for (double& value : loud.power) value *= 10000.0;
        BarkMaskingResult point_unit{}, point_loud{};
        BarkMaskingResult integrated_unit{}, integrated_loud{};
        assert(compute_bark_masking_threshold(unit, point, point_unit));
        assert(compute_bark_masking_threshold(loud, point, point_loud));
        assert(compute_bark_masking_threshold(unit, integrated, integrated_unit));
        assert(compute_bark_masking_threshold(loud, integrated, integrated_loud));
        for (std::size_t target = 0; target < kBarkBandCount; ++target) {
            assert(near(point_loud.excitation_power[target],
                        point_unit.excitation_power[target] * 10000.0, 1e-8));
            assert(near(integrated_loud.excitation_power[target],
                        integrated_unit.excitation_power[target] * 10000.0, 1e-8));
        }
    }
}

void verify_band_integrated_candidate() {
    MaskingModelConfig integrated{};
    assert(make_schroeder_spreading_band_integrated_candidate(integrated));
    MaskingModelConfig repeated{};
    assert(make_schroeder_spreading_band_integrated_candidate(repeated));
    for (std::size_t target = 0; target < kBarkBandCount; ++target) {
        for (std::size_t masker = 0; masker < kBarkBandCount; ++masker) {
            const std::size_t index = target * kBarkBandCount + masker;
            const double value = integrated.spreading_weights[index];
            assert(std::isfinite(value) && value >= 0.0);
            assert(near(value, repeated.spreading_weights[index]));
            assert(near(value, midpoint_band_average(target, masker), 4e-5));
        }
    }
    for (double threshold : integrated.absolute_threshold_power) assert(threshold == 0.0);
    assert(integrated.masker_offset_db == 0.0);

    // Finite-band averaging lowers the diagonal relative to centre sampling,
    // and preserves the curve's directional asymmetry.
    assert(near(integrated.spreading_weights[5 * kBarkBandCount + 5],
                0.8134737442356921, 1e-12));
    const double positive = integrated.spreading_weights[6 * kBarkBandCount + 5];
    const double negative = integrated.spreading_weights[5 * kBarkBandCount + 6];
    assert(positive > negative);
    assert(near(positive, 0.4166221926192776, 1e-12));
    assert(near(negative, 0.2635618647797052, 1e-12));
}

int main() {
    verify_band_integrated_candidate();

    MaskingModelConfig point_candidate{};
    MaskingModelConfig integrated_candidate{};
    assert(make_schroeder_spreading_candidate(point_candidate));
    assert(make_schroeder_spreading_band_integrated_candidate(integrated_candidate));
    verify_partial_nyquist_masking(point_candidate, integrated_candidate);
    verify_candidate_comparison(point_candidate, integrated_candidate);

    // Literature-derived Schroeder candidate: deterministic, directional,
    // relative-power only, with no absolute threshold or tonality offset.
    MaskingModelConfig schroeder{};
    assert(make_schroeder_spreading_candidate(schroeder));
    MaskingModelConfig schroeder_again{};
    assert(make_schroeder_spreading_candidate(schroeder_again));
    for (std::size_t i = 0; i < schroeder.spreading_weights.size(); ++i) {
        const double weight = schroeder.spreading_weights[i];
        assert(std::isfinite(weight));
        assert(weight >= 0.0 && weight <= 1.001);
        assert(near(weight, schroeder_again.spreading_weights[i]));
    }
    for (double threshold : schroeder.absolute_threshold_power) {
        assert(threshold == 0.0);
    }
    assert(schroeder.masker_offset_db == 0.0);

    // Rounded published constants put the zero-separation response very
    // close to unity, not mathematically exactly unity.
    assert(near(schroeder.spreading_weights[5 * kBarkBandCount + 5],
                0.9996802095863313, 1e-12));
    // The curve is directional: +1 Bark and -1 Bark have different weights.
    const double plus_one =
        schroeder.spreading_weights[6 * kBarkBandCount + 5];
    const double minus_one =
        schroeder.spreading_weights[5 * kBarkBandCount + 6];
    assert(near(plus_one, 0.3710212142562937, 1e-12));
    assert(near(minus_one, 0.16187264342925944, 1e-12));
    assert(plus_one > minus_one);

    // An isolated masker contributes through the generated matrix using the
    // documented [target maskee][source masker] orientation.
    BarkBandPower single_masker{};
    single_masker.valid_mask = std::uint32_t{1} << 5;
    single_masker.power[5] = 0.25;
    BarkMaskingResult generated_result{};
    assert(compute_bark_masking_threshold(single_masker, schroeder,
                                          generated_result));
    assert(generated_result.valid_mask == single_masker.valid_mask);
    assert(near(generated_result.excitation_power[5],
                0.25 * schroeder.spreading_weights[5 * kBarkBandCount + 5]));

    BarkBandPower input{};
    input.valid_mask = (std::uint32_t{1} << 2) |
                       (std::uint32_t{1} << 3) |
                       (std::uint32_t{1} << 4);
    input.power[2] = 2.0;
    input.power[3] = 3.0;
    input.power[4] = 5.0;

    MaskingModelConfig config{};
    // Deliberately asymmetric: source band 2 contributes to target 3,
    // while source band 3 has a different effect on target 2.
    config.spreading_weights[3 * kBarkBandCount + 2] = 0.25;
    config.spreading_weights[2 * kBarkBandCount + 3] = 0.5;
    config.spreading_weights[4 * kBarkBandCount + 2] = 1.0;
    config.spreading_weights[4 * kBarkBandCount + 3] = 2.0;
    config.absolute_threshold_power[2] = 4.0;
    config.absolute_threshold_power[3] = 0.1;
    config.absolute_threshold_power[4] = 0.2;
    config.masker_offset_db = 10.0;

    BarkMaskingResult result{};
    assert(compute_bark_masking_threshold(input, config, result));
    assert(result.valid_mask == input.valid_mask);
    assert(near(result.excitation_power[2], 1.5));
    assert(near(result.excitation_power[3], 0.5));
    assert(near(result.excitation_power[4], 8.0));
    // +10 dB is a 10x power multiplier.
    assert(near(result.masking_threshold_power[2], 15.0));
    assert(near(result.masking_threshold_power[3], 5.0));
    assert(near(result.masking_threshold_power[4], 80.0));

    // Per-source adjustments are dB power gains applied before summation.
    MaskingModelConfig source_adjusted{};
    source_adjusted.spreading_weights[3 * kBarkBandCount + 2] = 0.25;
    source_adjusted.spreading_weights[4 * kBarkBandCount + 2] = 1.0;
    source_adjusted.spreading_weights[4 * kBarkBandCount + 3] = 2.0;
    source_adjusted.masker_strength_db[2] = 3.0;
    source_adjusted.masker_strength_db[3] = -6.0;
    BarkMaskingResult adjusted_result{};
    assert(compute_bark_masking_threshold(input, source_adjusted, adjusted_result));
    assert(near(adjusted_result.excitation_power[3], 2.0 * 0.25 * std::pow(10.0, 3.0 / 10.0)));
    const double expected_adjusted_target4 = 2.0 * std::pow(10.0, 3.0 / 10.0) +
        3.0 * 2.0 * std::pow(10.0, -6.0 / 10.0);
    assert(near(adjusted_result.excitation_power[4], expected_adjusted_target4));
    assert(near(adjusted_result.masking_threshold_power[4], expected_adjusted_target4));

    // Absolute threshold dominates when no masker contributes.
    MaskingModelConfig absolute_only{};
    absolute_only.absolute_threshold_power[3] = 0.75;
    BarkMaskingResult absolute_result{};
    BarkBandPower one_band{};
    one_band.valid_mask = std::uint32_t{1} << 3;
    assert(compute_bark_masking_threshold(one_band, absolute_only, absolute_result));
    assert(absolute_result.valid_mask == (std::uint32_t{1} << 3));
    assert(absolute_result.excitation_power[3] == 0.0);
    assert(near(absolute_result.masking_threshold_power[3], 0.75));

    // Invalid source bands do not contribute, even if their stored values are nonzero.
    BarkBandPower partial{};
    partial.valid_mask = std::uint32_t{1} << 3;
    partial.power[2] = 100.0;
    partial.power[3] = 2.0;
    MaskingModelConfig partial_config{};
    partial_config.spreading_weights[3 * kBarkBandCount + 2] = 1.0;
    partial_config.spreading_weights[3 * kBarkBandCount + 3] = 0.5;
    BarkMaskingResult partial_result{};
    assert(compute_bark_masking_threshold(partial, partial_config, partial_result));
    assert(near(partial_result.excitation_power[3], 1.0));

    config.masker_offset_db = 0.0;
    BarkMaskingResult zero_offset{};
    assert(compute_bark_masking_threshold(input, config, zero_offset));
    assert(near(zero_offset.masking_threshold_power[3], 0.5));

    config.spreading_weights[0] = -1.0;
    assert(!compute_bark_masking_threshold(input, config, result));
    assert(result.valid_mask == 0u);
    config.spreading_weights[0] = std::numeric_limits<double>::quiet_NaN();
    assert(!compute_bark_masking_threshold(input, config, result));
    config.spreading_weights[0] = 0.0;
    config.masker_offset_db = std::numeric_limits<double>::infinity();
    assert(!compute_bark_masking_threshold(input, config, result));
    config.masker_offset_db = 0.0;
    config.masker_strength_db[7] = std::numeric_limits<double>::quiet_NaN();
    assert(!compute_bark_masking_threshold(input, config, result));
    config.masker_strength_db[7] = 4000.0;
    assert(!compute_bark_masking_threshold(input, config, result));
    config.masker_strength_db[7] = 0.0;

    config.masker_offset_db = 0.0;
    input.power[2] = -1.0;
    assert(!compute_bark_masking_threshold(input, config, result));
    assert(result.valid_mask == 0u);

    BarkBandPower invalid_mask{};
    invalid_mask.valid_mask = std::uint32_t{1} << 31;
    assert(!compute_bark_masking_threshold(invalid_mask, config, result));

    return 0;
}
