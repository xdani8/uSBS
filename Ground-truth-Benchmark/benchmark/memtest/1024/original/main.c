#include "lwip/mem.h"
#include <stdint.h>

/* Rebuild all three versions after changing either value. */
volatile uint32_t benchmark_iterations = 100;
volatile uint32_t benchmark_buffer_size = 1024;

/* The emulator reads these values to verify the result. */
volatile uint32_t benchmark_completed = 0;
volatile uint32_t benchmark_checksum = 0;

extern int iprintf(const char *fmt, ...);

/* The measured region includes allocation, reads, writes, validation and free. */
__attribute__((noinline))
int benchmark_run(void)
{
    const uint32_t iterations = benchmark_iterations;
    const uint32_t size = benchmark_buffer_size;
    uint32_t checksum = 0;

    if (iterations == 0 || size == 0 || size > MEM_SIZE)
        return 3;

    for (uint32_t round = 0; round < iterations; ++round) {
        uint8_t *p = (uint8_t *)mem_malloc((mem_size_t)size);
        if (p == 0) {
            benchmark_completed = round;
            return 1;
        }

        /* Use volatile so the compiler reads each byte from memory
           instead of reusing the value it just wrote. */
        volatile uint8_t *buffer = p;
        for (uint32_t i = 0; i < size; ++i)
            buffer[i] = (uint8_t)(round + i);

        for (uint32_t i = 0; i < size; ++i) {
            uint8_t value = buffer[i];
            if (value != (uint8_t)(round + i)) {
                mem_free(p);
                benchmark_completed = round;
                return 2;
            }
            checksum += value;
        }

        mem_free(p);
        /* The next iteration uses only the newly allocated buffer. */
    }

    benchmark_checksum = checksum;
    benchmark_completed = iterations;
    return 0;
}

/* At entry, R0 holds the result of benchmark_run.
   The emulator can stop here before the final message. */
__attribute__((noinline))
int benchmark_end(int result)
{
    return result;
}

int main(void)
{
    mem_init();
    iprintf("[heap-loop] starting\n");

    int result = benchmark_run();
    result = benchmark_end(result);

    if (result == 0)
        iprintf("[heap-loop] done. All allocations, reads, writes and frees succeeded.\n");
    else
        iprintf("[heap-loop] error (1=allocation, 2=data, 3=parameters)\n");
    return result;
}
