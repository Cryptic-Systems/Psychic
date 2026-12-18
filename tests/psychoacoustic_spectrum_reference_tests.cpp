#ifdef NDEBUG
#undef NDEBUG
#endif
#include <cassert>
#include <cmath>
#include <complex>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace {

constexpr double kPi = 3.141592653589793238462643383279502884;

// Deliberately slow, test-only O(N^2) oracle.
// Forward convention: X[k] = sum_n x[n] exp(-j*2*pi*k*n/N), unnormalised.
// Returned bins are one-sided mean-square power contributions: |X|^2/N^2,
// with interior positive-frequency bins doubled. DC and Nyquist are not.
std::vector<double> reference_one_sided_power(const std::vector<double>& input) {
    const std::size_t n = input.size();
    assert(n >= 2 && (n % 2) == 0);
    std::vector<double> power(n / 2 + 1, 0.0);
    const double scale = 1.0 / static_cast<double>(n);
    for (std::size_t k = 0; k <= n / 2; ++k) {
        std::complex<double> sum(0.0, 0.0);
        for (std::size_t sample = 0; sample < n; ++sample) {
            const double phase = -2.0 * kPi * static_cast<double>(k * sample)
                               / static_cast<double>(n);
            sum += input[sample] * std::complex<double>(std::cos(phase), std::sin(phase));
        }
        double value = std::norm(sum) * scale * scale;
        if (k != 0 && k != n / 2) value *= 2.0;
        power[k] = value;
    }
    return power;
}

double mean_square(const std::vector<double>& input) {
    double sum = 0.0;
    for (double value : input) sum += value * value;
    return sum / static_cast<double>(input.size());
}

double sum_power(const std::vector<double>& power) {
    double sum = 0.0;
    for (double value : power) sum += value;
    return sum;
}

bool near(double actual, double expected, double tolerance) {
    return std::abs(actual - expected) <= tolerance;
}

void test_impulse() {
    constexpr std::size_t n = 64;
    std::vector<double> input(n, 0.0);
    input[0] = 1.0;
    const auto power = reference_one_sided_power(input);
    assert(power.size() == n / 2 + 1);
    assert(near(power.front(), 1.0 / (n * n), 1e-14));
    assert(near(power.back(), 1.0 / (n * n), 1e-14));
    for (std::size_t k = 1; k < n / 2; ++k)
        assert(near(power[k], 2.0 / (n * n), 1e-14));
    assert(near(sum_power(power), mean_square(input), 1e-12));
}

void test_dc() {
    std::vector<double> input(64, 0.25);
    const auto power = reference_one_sided_power(input);
    assert(near(power[0], 0.0625, 1e-14));
    for (std::size_t k = 1; k < power.size(); ++k)
        assert(power[k] < 1e-28);
    assert(near(sum_power(power), mean_square(input), 1e-12));
}

void test_bin_centred_sine() {
    constexpr std::size_t n = 128;
    constexpr std::size_t bin = 11;
    constexpr double amplitude = 0.5;
    std::vector<double> input(n);
    for (std::size_t i = 0; i < n; ++i)
        input[i] = amplitude * std::sin(2.0 * kPi * bin * i / n);
    const auto power = reference_one_sided_power(input);
    assert(near(power[bin], amplitude * amplitude / 2.0, 1e-12));
    for (std::size_t k = 0; k < power.size(); ++k)
        if (k != bin) assert(power[k] < 1e-24);
    assert(near(sum_power(power), mean_square(input), 1e-12));
}

void test_off_bin_sine_and_energy() {
    constexpr std::size_t n = 128;
    std::vector<double> input(n);
    for (std::size_t i = 0; i < n; ++i)
        input[i] = 0.4 * std::sin(2.0 * kPi * 9.37 * i / n + 0.2);
    const auto power = reference_one_sided_power(input);
    assert(power[9] > 0.0 && power[10] > 0.0);
    assert(near(sum_power(power), mean_square(input), 1e-12));
}

void test_nyquist() {
    constexpr std::size_t n = 64;
    std::vector<double> input(n);
    for (std::size_t i = 0; i < n; ++i)
        input[i] = (i % 2 == 0) ? 0.5 : -0.5;
    const auto power = reference_one_sided_power(input);
    assert(near(power[n / 2], 0.25, 1e-12));
    for (std::size_t k = 0; k < n / 2; ++k)
        assert(power[k] < 1e-24);
    assert(near(sum_power(power), mean_square(input), 1e-12));
}

void test_silence() {
    const std::vector<double> input(64, 0.0);
    const auto power = reference_one_sided_power(input);
    for (double value : power) {
        assert(std::isfinite(value));
        assert(value == 0.0);
    }
    // A dB floor belongs to a later presentation/conversion layer, not power.
}

void test_seeded_noise_parseval() {
    constexpr std::size_t n = 96;
    std::vector<double> input(n);
    std::uint32_t state = 0xC0FFEEu;
    for (double& value : input) {
        state = state * 1664525u + 1013904223u;
        const double unit = static_cast<double>(state) / 4294967295.0;
        value = (unit * 2.0 - 1.0) * 0.7;
    }
    const auto power = reference_one_sided_power(input);
    assert(near(sum_power(power), mean_square(input), 2e-12));
}

} // namespace

int main() {
    test_impulse();
    test_dc();
    test_bin_centred_sine();
    test_off_bin_sine_and_energy();
    test_nyquist();
    test_silence();
    test_seeded_noise_parseval();
    return 0;
}
