#include "kiss_fft_test_allocator.h"
#include "kiss_fftr.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <vector>

namespace {
std::size_t g_fft_allocator_calls = 0;
constexpr std::size_t kBatches = 31;
constexpr std::size_t kIterationsPerBatch = 1000;
constexpr std::size_t kWarmupIterations = 256;

struct ChannelBuffers {
    std::vector<double> input;
    std::vector<kiss_fft_cpx> output;
};

double percentile(std::vector<double> values, double p) {
    std::sort(values.begin(), values.end());
    const std::size_t index = static_cast<std::size_t>(
        std::ceil(p * static_cast<double>(values.size() - 1)));
    return values[index];
}

void run_case(std::size_t n, std::size_t channels) {
    const auto setup_start = std::chrono::steady_clock::now();
    std::size_t plan_bytes = 0;
    (void)kiss_fftr_alloc(static_cast<int>(n), 0, nullptr, &plan_bytes);
    std::vector<std::max_align_t> plan_storage(
        (plan_bytes + sizeof(std::max_align_t) - 1) / sizeof(std::max_align_t));
    std::size_t supplied_bytes = plan_bytes;
    kiss_fftr_cfg plan = kiss_fftr_alloc(
        static_cast<int>(n), 0, plan_storage.data(), &supplied_bytes);
    const double setup_us = std::chrono::duration<double, std::micro>(
        std::chrono::steady_clock::now() - setup_start).count();
    if (!plan || supplied_bytes != plan_bytes) {
        std::cerr << "plan setup failed for N=" << n << "\n";
        std::exit(2);
    }

    std::vector<ChannelBuffers> buffers(channels);
    for (std::size_t c = 0; c < channels; ++c) {
        auto& b = buffers[c];
        b.input.resize(n);
        b.output.resize(n / 2 + 1);
        for (std::size_t i = 0; i < n; ++i) {
            const double phase = 6.283185307179586 * (7.0 + c) * i / n;
            b.input[i] = 0.4 * std::sin(phase) + 0.1 * std::cos(phase * 0.37);
        }
    }

    auto execute = [&]() {
        for (auto& b : buffers) kiss_fftr(plan, b.input.data(), b.output.data());
    };

    g_fft_allocator_calls = 0;
    for (std::size_t i = 0; i < kWarmupIterations; ++i) execute();
    const std::size_t warmup_allocations = g_fft_allocator_calls;
    g_fft_allocator_calls = 0;

    std::vector<double> batch_us;
    batch_us.reserve(kBatches);
    for (std::size_t batch = 0; batch < kBatches; ++batch) {
        const auto start = std::chrono::steady_clock::now();
        for (std::size_t i = 0; i < kIterationsPerBatch; ++i) execute();
        const auto stop = std::chrono::steady_clock::now();
        const double elapsed_us =
            std::chrono::duration<double, std::micro>(stop - start).count();
        batch_us.push_back(elapsed_us /
            static_cast<double>(kIterationsPerBatch * channels));
    }

    const double mean = std::accumulate(batch_us.begin(), batch_us.end(), 0.0)
                      / static_cast<double>(batch_us.size());
    const double max_observed = *std::max_element(batch_us.begin(), batch_us.end());
    double variance = 0.0;
    for (double value : batch_us) variance += (value - mean) * (value - mean);
    variance /= static_cast<double>(batch_us.size());
    const double coefficient_of_variation = mean > 0.0 ? std::sqrt(variance) / mean : 0.0;
    std::cout << n << ',' << channels << ',' << kIterationsPerBatch << ','
              << kBatches << ',' << std::setprecision(9) << setup_us << ',' << mean << ','
              << percentile(batch_us, 0.50) << ','
              << percentile(batch_us, 0.95) << ','
              << percentile(batch_us, 0.99) << ',' << max_observed << ','
              << coefficient_of_variation << ',' << warmup_allocations << ',' << g_fft_allocator_calls << ','
              << plan_bytes << '\n';

    // Keep output observable so an optimizing compiler cannot discard work.
    volatile double sink = buffers.front().output[7].r;
    (void)sink;
}
} // namespace

extern "C" void* psycho_fft_test_alloc(size_t bytes) {
    ++g_fft_allocator_calls;
    return std::malloc(bytes);
}

extern "C" void psycho_fft_test_free(void* pointer) {
    std::free(pointer);
}

int main() {
    std::cout << "fft_size,channels,iterations_per_batch,batches,setup_us,mean_us_per_transform,"
                 "p50_us_per_transform,p95_us_per_transform,p99_us_per_transform,"
                 "max_batch_us_per_transform,coefficient_of_variation,warmup_allocations,measured_allocations,"
                 "plan_bytes\n";
    for (std::size_t n : {256u, 512u, 1024u, 2048u, 4096u}) {
        run_case(n, 1);
        run_case(n, 2);
    }
    return 0;
}
