#ifndef PSYCHOACOUSTIC_KISSFFT_TEST_ALLOCATOR_H
#define PSYCHOACOUSTIC_KISSFFT_TEST_ALLOCATOR_H

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

void* psycho_fft_test_alloc(size_t bytes);
void psycho_fft_test_free(void* pointer);

#ifdef __cplusplus
}
#endif

#endif
