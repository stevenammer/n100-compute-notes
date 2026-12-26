/* Synthetic Q4 x int8, GCC -O3 -mavx2 -mavxvnni -fopenmp.
 * Keep q4dot.c unchanged. Reuse its exact scalar and VNNI baselines. */
#define _GNU_SOURCE
#define main original_main
#include "q4dot.c"
#undef main
#include <omp.h>
#include <sched.h>

enum kernel { BASE, ROW, ROW_LATE, TILE, LATE, PREFETCH, PACK4, EXPAND4, COUNT };
static const char *const label[] = {
    "vnni_precomputed", "row", "row_late", "tile4", "late4", "prefetch4", "pack4", "expand4",
    "pack4_setup", "expand4_setup", "read_only"
};
typedef __m256i vec;
static inline vec load(const void *p) { return _mm256_loadu_si256(p); }

// Keep all three operands in registers. GCC 13 spilled accumulators with
// the intrinsic in the tiled loop. Force AVX-VNNI's VEX encoding.
static inline vec dot(vec a, vec w, vec x) {
    __asm__("%{vex%} vpdpbusd %2, %1, %0" : "+x"(a) : "x"(w), "x"(x));
    return a;
}

// Pack four rows at a time, ordered by block, then row within the tile.
// The last 0..3 rows stay in native Q4, even in the expanded buffer.
static size_t stride(enum kernel k, unsigned d) { return k == EXPAND4 ? d : d/2; }

static void pack(enum kernel k, uint8_t *restrict dst, const uint8_t *src,
                 unsigned rows, unsigned d, int nt) {
    unsigned full = rows / 4 * 4;
    const vec mask = _mm256_set1_epi8(15);
    #pragma omp parallel for schedule(static) num_threads(nt) if(nt > 1)
    for (unsigned i=0; i<full; i+=4) {
        uint8_t *p = dst + i*stride(k,d);
        for (unsigned j=0; j<d/2; j+=32) {
            for (size_t r=0; r<4; ++r) {
                vec w = load(src + (size_t)(i+r)*(d/2) + j);
                if (k == EXPAND4) {
                    _mm256_storeu_si256((vec *)p, _mm256_and_si256(w,mask));
                    _mm256_storeu_si256((vec *)(p+32), _mm256_and_si256(_mm256_srli_epi16(w,4),mask));
                    p += 64;
                } else {
                    _mm256_storeu_si256((vec *)p,w);
                    p += 32;
                }
            }
        }
    }
    if (rows != full)
        memcpy(dst + full*stride(k,d), src + (size_t)full*(d/2), (rows-full)*(d/2));
}

static inline int correction(const int8_t *x, unsigned d) {
    vec a = _mm256_setzero_si256(), eight = _mm256_set1_epi8(8);
    for (size_t j=0; j<d; j+=32) a = dot(a,eight,load(x+j));
    return hsum(a);
}

static inline int row(int late, const uint8_t *w, const int8_t *x, unsigned d, int corr) {
    vec a = _mm256_setzero_si256(), b = a, mask = _mm256_set1_epi8(15);
    for (size_t j=0; j<d; j+=64) {
        vec v = load(w+j/2);
        a = dot(a,_mm256_and_si256(v,mask),load(x+j));
        vec hi = late ? _mm256_andnot_si256(mask,v)
                      : _mm256_and_si256(_mm256_srli_epi16(v,4),mask);
        b = dot(b,hi,load(x+j+32));
    }
    if (late) b = _mm256_srai_epi32(b,4);
    return hsum(_mm256_add_epi32(a,b)) - corr;
}

// Each horizontal add combines adjacent pairs within each 128-bit half.
// After two stages each half contains one subtotal for each of four rows.
static inline void finish(vec a[4], int corr, int32_t *y) {
    vec p = _mm256_hadd_epi32(a[0],a[1]), q = _mm256_hadd_epi32(a[2],a[3]);
    vec t = _mm256_hadd_epi32(p,q);
    __m128i sum = _mm_add_epi32(_mm256_castsi256_si128(t),_mm256_extracti128_si256(t,1));
    _mm_storeu_si128((__m128i *)y,_mm_sub_epi32(sum,_mm_set1_epi32(corr)));
}

// k is constant at each call site. LATE keeps the upper nibble scaled
// by 16 through the entire dot, then divides exactly before reduction.
__attribute__((always_inline)) static inline void tile(enum kernel k,
    const uint8_t *w, const int8_t *x, int32_t *y, unsigned d, int corr) {
    const vec mask = _mm256_set1_epi8(15);
    vec a[4] = {0}, b[4] = {0};
    for (size_t j=0; j<d; j+=64) {
        vec x0 = load(x+j), x1 = load(x+j+32);
        #pragma GCC unroll 4
        for (size_t r=0; r<4; ++r) {
            vec lo,hi;
            if (k == EXPAND4) {
                const uint8_t *p = w + 4*j + r*64;
                lo = load(p);
                hi = load(p+32);
            } else {
                const uint8_t *p = w + (k == PACK4 ? 2*j + r*32 : r*(d/2) + j/2);
                if (k == PREFETCH && j+256 < d)
                    __builtin_prefetch(p+128,0,3);
                vec v = load(p);
                __asm__("" : "+x"(v)); // one load shared by both masks
                lo = _mm256_and_si256(v,mask);
                hi = k == TILE ? _mm256_and_si256(_mm256_srli_epi16(v,4),mask)
                               : _mm256_andnot_si256(mask,v);
            }
            a[r] = dot(a[r],lo,x0);
            b[r] = dot(b[r],hi,x1);
        }
    }
    #pragma GCC unroll 4
    for (size_t r=0; r<4; ++r) {
        if (k != TILE && k != EXPAND4) b[r] = _mm256_srai_epi32(b[r],4);
        a[r] = _mm256_add_epi32(a[r],b[r]);
    }
    finish(a,corr,y);
}

static void slice(enum kernel k, const uint8_t *w, const int8_t *x,
                  int32_t *y, unsigned rows, unsigned d, int corr) {
    if (k == BASE) {
        matvec(w,x,y,rows,d,vnni_pre);
        return;
    }
    if (k > ROW_LATE) {
        while (rows >= 4) {
            switch (k) {
            case TILE:     tile(TILE,w,x,y,d,corr); break;
            case LATE:     tile(LATE,w,x,y,d,corr); break;
            case PREFETCH: tile(PREFETCH,w,x,y,d,corr); break;
            case PACK4:    tile(PACK4,w,x,y,d,corr); break;
            case EXPAND4:  tile(EXPAND4,w,x,y,d,corr); break;
            default: abort();
            }
            w += 4*stride(k,d);
            rows -= 4;
            y += 4;
        }
    }
    for (unsigned i=0; i<rows; ++i)
        y[i] = row(k==ROW_LATE,w+(size_t)i*(d/2),x,d,corr);
}

// w is native except for PACK4 and EXPAND4, which take pack() output.
// Positive rows <= 32768, d in 64,128,...,8192, disjoint buffers.
__attribute__((noipa))
static void run(enum kernel k, const uint8_t *w, const int8_t *x,
                int32_t *y, unsigned rows, unsigned d, int nt) {
    int corr = k == BASE ? 0 : correction(x,d);
    if (nt == 1) {
        slice(k,w,x,y,rows,d,corr);
        return;
    }
    #pragma omp parallel num_threads(nt)
    {
        unsigned t = omp_get_thread_num(), n = omp_get_num_threads();
        unsigned begin = (rows/4*t/n)*4;
        unsigned end = t+1 == n ? rows : (rows/4*(t+1)/n)*4;
        if (end > begin)
            slice(k,w+begin*stride(k,d),x,y+begin,end-begin,d,corr);
    }
}

static void *alloc64(size_t n) {
    void *p;
    if (posix_memalign(&p,64,n)) abort();
    return p;
}

static void check(enum kernel k, const int32_t *y, const int32_t *ref,
                  unsigned rows, unsigned d, int nt, int pattern) {
    for (unsigned i=0; i<rows; ++i) {
        if (y[i] != ref[i]) {
            fprintf(stderr,"%s nt=%d rows=%u d=%u pattern=%d row=%u: %d vs %d\n",
                    label[k],nt,rows,d,pattern,i,y[i],ref[i]);
            exit(4);
        }
    }
}

static void tests(int nt) {
    unsigned cases = 0;
    for (unsigned d=64; d<=8192; d+=64) {
        // Four uniform corners, opposite nibble extremes, alternating
        // signed extremes, then random data with each possible tile tail.
        const unsigned shapes[] = {35,35,35,35,35,35,35,1,14,49,64,51};
        for (unsigned p=0; p<sizeof(shapes)/sizeof(*shapes); ++p) {
            unsigned rows = shapes[p];
            size_t size = (size_t)rows*d;
            unsigned off = p%2;
            uint8_t *w = alloc64(size/2+off), *buf = alloc64(size+off);
            int8_t *x = alloc64(d+off);
            x += off; w += off; buf += off;
            int32_t ref[64], y[64];
            for (size_t j=0; j<size/2; ++j)
                w[j] = p<4 ? (p&1 ? 255 : 0) : p==4 ? 0xf0 : p==5 ? 0x0f : rnd();
            for (size_t j=0; j<d; ++j)
                x[j] = p<2 ? -128 : p<4 ? 127 : p<6 ? (j%64<32 ? -128 : 127) :
                       p==6 ? (j%2 ? -128 : 127) : (int8_t)rnd();
            matvec(w,x,ref,rows,d,ref_block);
            for (enum kernel k=BASE; k<COUNT; ++k) {
                if (k>=PACK4) pack(k,buf,w,rows,d,nt);
                for (unsigned i=0; i<rows; ++i) y[i] = ~ref[i];
                run(k,k>=PACK4 ? buf : w,x,y,rows,d,nt);
                check(k,y,ref,rows,d,nt,p);
            }
            free(buf-off); free(w-off); free(x-off);
            ++cases;
        }
    }
    printf("PASS %d threads, %u cases x %d kernels, d=64..8192 step 64\n",nt,cases,COUNT);
}

// Bandwidth control only. Reduce every weight byte, without decoding it.
__attribute__((noipa))
static uint32_t scan(const uint8_t *w, size_t bytes, int nt) {
    uint32_t hash = 0;
    #pragma omp parallel num_threads(nt) if(nt>1) reduction(^:hash)
    {
        size_t t = omp_get_thread_num(), n = omp_get_num_threads();
        size_t start = (bytes/128*t/n)*128, end = (bytes/128*(t+1)/n)*128;
        vec a[4] = {0};
        for (size_t j=start; j<end; j+=128)
            for (int i=0; i<4; ++i) a[i] = _mm256_xor_si256(a[i],load(w+j+i*32));
        vec v = _mm256_xor_si256(_mm256_xor_si256(a[0],a[1]),_mm256_xor_si256(a[2],a[3]));
        uint32_t words[8];
        _mm256_storeu_si256((vec *)words,v);
        for (int i=0; i<8; ++i) hash ^= words[i];
    }
    return hash;
}

enum { SETUP4=COUNT, SETUP8, READ_ONLY, JOBS };
static void bench(int nt, unsigned rows, unsigned d, unsigned iterations, unsigned reps) {
    size_t bytes = (size_t)rows*d/2;
    uint8_t *w = alloc64(bytes), *packed = alloc64(bytes), *expanded = alloc64(2*bytes);
    int8_t *x = alloc64(d);
    int32_t *y = alloc64(rows*sizeof(*y)), *ref = alloc64(rows*sizeof(*ref));
    for (size_t j=0; j<bytes; ++j) w[j] = rnd();
    for (size_t j=0; j<d; ++j) x[j] = rnd();
    matvec(w,x,ref,rows,d,ref_block);
    pack(PACK4,packed,w,rows,d,nt);
    pack(EXPAND4,expanded,w,rows,d,nt);
    int order[JOBS];
    for (int j=0; j<JOBS; ++j) order[j]=j;
    for (unsigned rep=0; rep<reps; ++rep) {
        for (int j=JOBS-1; j>0; --j) {
            int r=rnd()%(j+1), tmp=order[r];
            order[r]=order[j]; order[j]=tmp;
        }
        for (int j=0; j<JOBS; ++j) {
            int job=order[j];
            enum kernel k = job==SETUP4 ? PACK4 : job==SETUP8 ? EXPAND4 :
                            job==READ_ONLY ? BASE : (enum kernel)job;
            uint8_t *data = k==PACK4 ? packed : k==EXPAND4 ? expanded : w;
            unsigned loops = job==SETUP4 || job==SETUP8 ? iterations/4 : iterations;
            if (job==READ_ONLY) sink=scan(w,bytes,nt);
            else {
                if (job>=COUNT) pack(k,data,w,rows,d,nt);
                run(k,data,x,y,rows,d,nt);
                check(k,y,ref,rows,d,nt,-1);
            }
            int64_t checksum=0;
            double start=secs();
            for (unsigned it=0; it<loops; ++it) {
                if (job==READ_ONLY) checksum+=scan(w,bytes,nt);
                else if (job>=COUNT) {
                    pack(k,data,w,rows,d,nt);
                    __asm__ volatile ("" ::: "memory");
                } else {
                    run(k,data,x,y,rows,d,nt);
                    for (unsigned i=0; i<rows; ++i) checksum+=y[i];
                }
            }
            double elapsed=secs()-start;
            sink=checksum;
            if (job!=READ_ONLY) {
                if (job>=COUNT) run(k,data,x,y,rows,d,nt);
                check(k,y,ref,rows,d,nt,-2);
            }
            printf("%d,%u,%u,%u,%d,%s,%u,%.9f,%.4f,%" PRId64 "\n",
                   nt,rows,d,rep,j,label[job],loops,elapsed,elapsed*1e6/loops,checksum);
        }
        fflush(stdout);
    }
    free(ref); free(y); free(x); free(expanded); free(packed); free(w);
}

int main(int argc, char **argv) {
    if (!__builtin_cpu_supports("avx2") || !__builtin_cpu_supports("avxvnni")) return 3;
    if (argc==2 && !strcmp(argv[1],"test")) {
        omp_set_dynamic(0);
        tests(1); tests(4);
        return 0;
    }
    if (argc!=3 || (strcmp(argv[1],"1") && strcmp(argv[1],"4")) || atoi(argv[2])<1) {
        fprintf(stderr,"usage: %s test | {1|4} repeats\n",argv[0]);
        return 2;
    }
    int nt=atoi(argv[1]), reps=atoi(argv[2]);
    omp_set_dynamic(0);
    int seen=0;
    #pragma omp parallel num_threads(nt) reduction(|:seen)
    {
        cpu_set_t cpus;
        if (sched_getaffinity(0,sizeof(cpus),&cpus) || CPU_COUNT(&cpus)!=1) abort();
        int cpu=sched_getcpu();
        if (cpu<0 || cpu>=nt) abort();
        seen |= 1<<cpu;
    }
    if (seen!=(1<<nt)-1) abort();
    fprintf(stderr,"verified %d threads pinned, CPU mask %#x\n",nt,seen);
    puts("threads,rows,d,trial,position,kernel,loops,seconds,us_per_call,checksum");
    bench(nt,2048,512,512,reps);
    bench(nt,8192,4096,12,reps);
    return 0;
}
