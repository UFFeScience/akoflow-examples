#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

typedef struct { uint64_t solutions; uint64_t visited; } Result;

static void search(unsigned n, uint64_t full, uint64_t columns,
                   uint64_t left, uint64_t right, Result *result) {
    if (columns == full) {
        result->solutions++;
        return;
    }
    uint64_t available = full & ~(columns | left | right);
    while (available) {
        uint64_t bit = available & (~available + 1);
        available ^= bit;
        result->visited++;
        search(n, full, columns | bit, ((left | bit) << 1) & full,
               (right | bit) >> 1, result);
    }
    (void)n;
}

static Result solve(unsigned n) {
    Result result = {0, 0};
    uint64_t full = (UINT64_C(1) << n) - 1;
    search(n, full, 0, 0, 0, &result);
    return result;
}

int main(void) {
    struct timespec start, finish;
    clock_gettime(CLOCK_MONOTONIC, &start);
    Result control = solve(4);
    Result primary = solve(14);
    clock_gettime(CLOCK_MONOTONIC, &finish);
    double elapsed = (finish.tv_sec - start.tv_sec) +
                     (finish.tv_nsec - start.tv_nsec) / 1e9;
    if (control.solutions != 2 || primary.solutions != UINT64_C(365596)) {
        fprintf(stderr, "validation failed: N=4=%" PRIu64 ", N=14=%" PRIu64 "\n",
                control.solutions, primary.solutions);
        return 1;
    }
    printf("{\"n\":14,\"solutions\":%" PRIu64
           ",\"visitedNodes\":%" PRIu64
           ",\"n4ControlSolutions\":%" PRIu64
           ",\"elapsedSeconds\":%.9f,\"validated\":true}\n",
           primary.solutions, primary.visited, control.solutions, elapsed);
    return 0;
}
