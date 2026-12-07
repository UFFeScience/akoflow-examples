#include <inttypes.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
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

static uint64_t masks[3];
static Result solve_prefix(unsigned n) {
    uint64_t full = (UINT64_C(1) << n) - 1;
    Result result = {0, 0};
    uint64_t columns = masks[0] | masks[1] | masks[2];
    uint64_t left = 0, right = 0;
    for (unsigned row = 0; row < 3; row++) {
        left = ((left | masks[row]) << 1) & full;
        right = (right | masks[row]) >> 1;
    }
    search(n, full, columns, left, right, &result);
    return result;
}

static int parse_prefix(const char *text, unsigned n) {
    char *end = NULL;
    for (unsigned row = 0; row < 3; row++) {
        unsigned long value = strtoul(text, &end, 10);
        if (end == text || value >= n) return 0;
        masks[row] = UINT64_C(1) << value;
        if (row < 2) {
            if (*end != ',') return 0;
            text = end + 1;
        } else if (*end != '\0') return 0;
    }
    return !(masks[0] & masks[1]) && !(masks[0] & masks[2]) && !(masks[1] & masks[2]) &&
           !(masks[0] & (masks[1] >> 1)) && !(masks[0] & (masks[1] << 1)) &&
           !(masks[0] & (masks[2] >> 2)) && !(masks[0] & (masks[2] << 2)) &&
           !(masks[1] & (masks[2] >> 1)) && !(masks[1] & (masks[2] << 1));
}

static int enumerate_group(const char *policy, unsigned group, const char *outdir) {
    if (mkdir(outdir,0777) != 0 && errno != EEXIST) { perror("mkdir output"); return 2; }
    char manifest[512], output[512];
    snprintf(manifest, sizeof(manifest), "/input/%s-manifest.csv", policy);
    snprintf(output, sizeof(output), "%s/%s-group-%03u.csv", outdir, policy, group);
    FILE *in = fopen(manifest, "r"), *out = fopen(output, "w");
    if (!in || !out) { perror("manifest/output"); return 2; }
    fprintf(out, "prefix_id,row0,row1,row2,solutions,visited_nodes\n");
    char line[256];
    if (!fgets(line, sizeof(line), in)) return 3;
    unsigned seen = 0; uint64_t solutions = 0, visited = 0;
    struct timespec start, finish; clock_gettime(CLOCK_MONOTONIC, &start);
    while (fgets(line, sizeof(line), in)) {
        unsigned id, r0, r1, r2, assigned; uint64_t estimate;
        if (sscanf(line, "%u,%u,%u,%u,%u,%" SCNu64, &id, &r0, &r1, &r2, &assigned, &estimate) != 6) { fclose(in); fclose(out); return 4; }
        if (assigned != group) continue;
        char prefix[96]; snprintf(prefix, sizeof(prefix), "%u,%u,%u", r0,r1,r2);
        if (!parse_prefix(prefix, 17)) { fclose(in); fclose(out); return 5; }
        Result result = solve_prefix(17);
        fprintf(out, "%u,%u,%u,%u,%" PRIu64 ",%" PRIu64 "\n", id, r0, r1, r2, result.solutions, result.visited);
        solutions += result.solutions; visited += result.visited; seen++;
    }
    clock_gettime(CLOCK_MONOTONIC, &finish); fclose(in); fclose(out);
    double elapsed = (finish.tv_sec-start.tv_sec)+(finish.tv_nsec-start.tv_nsec)/1e9;
    fprintf(stderr, "{\"policy\":\"%s\",\"group\":%u,\"prefixes\":%u,\"solutions\":%" PRIu64 ",\"visitedNodes\":%" PRIu64 ",\"searchSeconds\":%.9f}\n", policy, group, seen, solutions, visited, elapsed);
    return 0;
}

static int count_board(unsigned n, const char *outdir) {
    if (mkdir(outdir,0777) != 0 && errno != EEXIST) { perror("mkdir output"); return 2; }
    if (n < 1 || n > 20) return 64;
    struct timespec start, finish; clock_gettime(CLOCK_MONOTONIC, &start);
    Result result = solve(n); clock_gettime(CLOCK_MONOTONIC, &finish);
    double elapsed = (finish.tv_sec-start.tv_sec)+(finish.tv_nsec-start.tv_nsec)/1e9;
    char path[512]; snprintf(path,sizeof(path),"%s/count-n%u.json",outdir,n);
    FILE *out=fopen(path,"w"); if(!out){perror("count output");return 2;}
    fprintf(out,"{\"n\":%u,\"solutions\":%" PRIu64 ",\"visitedNodes\":%" PRIu64 ",\"elapsedSeconds\":%.9f}\n",n,result.solutions,result.visited,elapsed); fclose(out);
    printf("{\"n\":%u,\"solutions\":%" PRIu64 ",\"visitedNodes\":%" PRIu64 ",\"elapsedSeconds\":%.9f}\n",n,result.solutions,result.visited,elapsed);
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 4 && strcmp(argv[1], "--count") == 0) {
        char *end = NULL; unsigned long n = strtoul(argv[2], &end, 10);
        if (*end) return 64;
        return count_board((unsigned)n,argv[3]);
    }
    if (argc == 5 && strcmp(argv[1], "--group") == 0) {
        char *end = NULL; unsigned long group = strtoul(argv[3], &end, 10);
        if (*end || group >= 128) return 64;
        return enumerate_group(argv[2], (unsigned)group, argv[4]);
    }
    if (argc != 1) {
        fprintf(stderr, "usage: nqueens --count N OUTPUT_DIR | --group POLICY GROUP OUTPUT_DIR\n");
        return 64;
    }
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
