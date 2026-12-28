/* How long does GNU OpenMP keep checking before a waiting thread sleeps?
   The loop is a copy of do_spin() in libgomp/config/linux/wait.h (GCC 13), timed with nothing to wait for.
     gcc -O2 how_long.c -o how_long && ./how_long */
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

static inline void cpu_relax(void) {
#if defined(__x86_64__) || defined(__i386__)
  __builtin_ia32_pause();              /* config/linux/x86/futex.h */
#else
  __asm volatile("" : : : "memory");   /* config/linux/futex.h: ARM has no version of its own */
#endif
}

static int do_spin(int *addr, int val, unsigned long long count) {
  for (unsigned long long i = 0; i < count; i++)
    if (__builtin_expect(__atomic_load_n(addr, __ATOMIC_RELAXED) != val, 0)) return 0;
    else cpu_relax();
  return 1;
}

static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e6 + t.tv_nsec / 1e3; }
static int cmp(const void *a, const void *b) { double d = *(double *)a - *(double *)b; return (d > 0) - (d < 0); }

int main(void) {
  static int word = 7;
  unsigned long long counts[] = {100, 1000, 10000, 300000};
  double t[51];
  for (int c = 0; c < 4; c++) {
    for (int i = 0; i < 51; i++) { double s = now(); if (!do_spin(&word, 7, counts[c])) return 1; t[i] = now() - s; }
    qsort(t, 51, sizeof *t, cmp);
    printf("%6llu checks: %9.1f microseconds (middle of 51; lowest %.1f, highest %.1f)\n", counts[c], t[25], t[0], t[50]);
  }
  return 0;
}
