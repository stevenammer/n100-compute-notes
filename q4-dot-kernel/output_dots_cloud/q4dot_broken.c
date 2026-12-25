/* Synthetic integer Q4 x Q8 matvec, not a GGUF kernel; no floats/scales.
 * Weights: 32 bytes/block encode low-nibble positions 0..31, high positions 32..63.
 * Values: centered Q4 weights u-8, signed int8 activations.
 * Bound: unsigned u<=15, |x|<=128, pair products fit int16 (3840 <= 32767).
 * Each block subtotal <= 64*8*128 = 65536; caller limits dimension to 8192.
 */
#include <immintrin.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <inttypes.h>

__attribute__((noinline,optimize("no-tree-vectorize")))
static int ref_block(const uint8_t *w,const int8_t*x,int correction __attribute__((unused))) {
 int s=0;for (int i=0;i<32;i++){s+=((int)(w[i]&15)-8)*(int)x[i];s+=((int)(w[i]>>4)-8)*(int)x[i+32];}return s;
}

__attribute__((noinline,target("avx2")))
static int autovec(const uint8_t*w,const int8_t*x,int correction __attribute__((unused))) {
 int s=0;for (int i=0;i<32;i++){s+=((int)(w[i]&15)-8)*(int)x[i];s+=((int)(w[i]>>4)-8)*(int)x[i+32];}return s;
}

__attribute__((target("avx2"),always_inline)) static inline int hsum(__m256i a) {
 __m128i r=_mm_add_epi32(_mm256_castsi256_si128(a),_mm256_extracti128_si256(a,1));
 r=_mm_hadd_epi32(r,r);r=_mm_hadd_epi32(r,r);return _mm_cvtsi128_si32(r);
}

__attribute__((noinline,target("avx2")))
static int avx2_block(const uint8_t*w,const int8_t*x,int correction __attribute__((unused))) {
 __m256i wp=_mm256_loadu_si256((const __m256i*)w);
 __m256i mask=_mm256_set1_epi8(15); __m256i lo=_mm256_and_si256(wp,mask),hi=_mm256_and_si256(_mm256_srli_epi16(wp,4),mask);
 __m256i x0=_mm256_loadu_si256((const __m256i*)x),x1=_mm256_loadu_si256((const __m256i*)(x+32));
 __m256i c=_mm256_set1_epi8(8),one=_mm256_set1_epi16(1);
 __m256i p0=_mm256_maddubs_epi16(lo,x0),p1=_mm256_maddubs_epi16(hi,x1);
 __m256i q0=_mm256_maddubs_epi16(c,x0),q1=_mm256_maddubs_epi16(c,x1);
 __m256i r=_mm256_add_epi16(_mm256_sub_epi16(p0,q0),_mm256_sub_epi16(p1,q1));
 return hsum(_mm256_madd_epi16(r,one));
}

__attribute__((noinline,target("avx2,avxvnni")))
static int vnni_block(const uint8_t*w,const int8_t*x,int correction __attribute__((unused))) {
 __m256i wp=_mm256_loadu_si256((const __m256i*)w),mask=_mm256_set1_epi8(15);
 __m256i lo=_mm256_and_si256(wp,mask),hi=_mm256_and_si256(_mm256_srli_epi16(wp,4),mask);
 __m256i x0=_mm256_loadu_si256((const __m256i*)x),x1=_mm256_loadu_si256((const __m256i*)(x+32));
 __m256i z=_mm256_setzero_si256(),c=_mm256_set1_epi8(8);
 __m256i p=_mm256_dpbusd_avx_epi32(_mm256_dpbusd_avx_epi32(z,lo,x0),hi,x1);
 __m256i q=_mm256_dpbusd_avx_epi32(_mm256_dpbusd_avx_epi32(z,c,x0),c,x1);
 return hsum(_mm256_sub_epi32(p,q));
}

__attribute__((noinline,target("avx2")))
static int avx2_pre(const uint8_t*w,const int8_t*x,int correction) {
 __m256i wp=_mm256_loadu_si256((const __m256i*)w),mask=_mm256_set1_epi8(15);
 __m256i lo=_mm256_and_si256(wp,mask),hi=_mm256_and_si256(_mm256_srli_epi16(wp,4),mask);
 __m256i x0=_mm256_loadu_si256((const __m256i*)x),x1=_mm256_loadu_si256((const __m256i*)(x+32)),one=_mm256_set1_epi16(1);
 return hsum(_mm256_madd_epi16(_mm256_add_epi16(_mm256_maddubs_epi16(lo,x0),_mm256_maddubs_epi16(hi,x1)),one))-correction+1;
}
__attribute__((noinline,target("avx2,avxvnni")))
static int vnni_pre(const uint8_t*w,const int8_t*x,int correction) {
 __m256i wp=_mm256_loadu_si256((const __m256i*)w),mask=_mm256_set1_epi8(15);
 __m256i lo=_mm256_and_si256(wp,mask),hi=_mm256_and_si256(_mm256_srli_epi16(wp,4),mask);
 __m256i x0=_mm256_loadu_si256((const __m256i*)x),x1=_mm256_loadu_si256((const __m256i*)(x+32)),z=_mm256_setzero_si256();
 return hsum(_mm256_dpbusd_avx_epi32(_mm256_dpbusd_avx_epi32(z,lo,x0),hi,x1))-correction+1;
}
typedef int (*fn)(const uint8_t*,const int8_t*,int);
static fn fns[]={ref_block,autovec,avx2_block,vnni_block,avx2_pre,vnni_pre};
static const char*names[]={"scalar","autovec_avx2","explicit_avx2","avx_vnni","avx2_precomputed","vnni_precomputed"};
static uint32_t rng=1234567;
static uint32_t rnd(void){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}
static double secs(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static volatile int64_t sink;

__attribute__((noinline))
static void matvec(const uint8_t *w,const int8_t*x,int32_t*out,unsigned rows,unsigned d,fn f) {
 int corr[128];
 for(unsigned j=0;j<d;j+=64){int a=0;for(unsigned k=0;k<64;k++)a+=x[j+k];corr[j/64]=8*a;}
 for(unsigned i=0;i<rows;i++){int s=0;for(unsigned j=0;j<d;j+=64)s+=f(w+(size_t)i*d/2+j/2,x+j,corr[j/64]);out[i]=s;}
}

int main(int argc,char**argv) {
 __builtin_cpu_init();
 int available[]={1,!!__builtin_cpu_supports("avx2"),!!__builtin_cpu_supports("avx2"),!!__builtin_cpu_supports("avxvnni")&&!!__builtin_cpu_supports("avx2"),!!__builtin_cpu_supports("avx2"),!!__builtin_cpu_supports("avxvnni")&&!!__builtin_cpu_supports("avx2")};
 if(argc==2&&!strcmp(argv[1],"vectors")){
  uint8_t w[32];int8_t x[64];
  for(int n=0;n<300;n++){
   for(int j=0;j<32;j++) w[j]=(n<4?(uint8_t[]){0,255,128,15}[n]:(uint8_t)rnd());
   for(int j=0;j<64;j++) x[j]=(n<4?((j&1)?127:-128):(int8_t)rnd());
   printf("{\"w\":[");for(int j=0;j<32;j++)printf("%s%u",j?",":"",(unsigned)w[j]);printf("],\"x\":[");for(int j=0;j<64;j++)printf("%s%d",j?",":"",(int)x[j]);
   printf("],\"y\":{");int correction=0;for(int j=0;j<64;j++)correction+=8*x[j];int comma=0;for(int j=0;j<6;j++)if(available[j]){printf("%s\"%s\":%d",comma?",":"",names[j],fns[j](w,x,correction));comma=1;}printf("}}\n");
  }return 0;
 }
 unsigned rows=argc>1?atoi(argv[1]):2048,d=argc>2?atoi(argv[2]):2048,reps=argc>3?atoi(argv[3]):3;
 if(!rows||rows>32768||!d||d%64||d>8192||!reps||reps>100)return 2;
 uint8_t*w=malloc((size_t)rows*d/2);int8_t*x=malloc(d);int32_t*y=malloc(rows*sizeof(*y)),*ref=malloc(rows*sizeof(*ref));
 if(!w||!x||!y||!ref)return 3;
 for(size_t j=0;j<(size_t)rows*d/2;j++)w[j]=(uint8_t)rnd();
 for(unsigned j=0;j<d;j++)x[j]=(int8_t)rnd();
 matvec(w,x,ref,rows,d,fns[0]);
 printf("rows,dim,weight_bytes,trial,kernel,seconds,cpu_seconds,checksum\n");
 unsigned order[]={0,1,2,3,4,5};
 for(unsigned rep=0;rep<reps;rep++){
  for(int j=5;j>0;j--){unsigned k=rnd()%(j+1),t=order[j];order[j]=order[k];order[k]=t;}
  for(int jj=0;jj<6;jj++){unsigned k=order[jj];if(!available[k])continue;
   matvec(w,x,y,rows,d,fns[k]);if(memcmp(y,ref,rows*sizeof(*y)))return 4;
   int64_t checksum=0;
   double t=secs();clock_t c=clock();
   for(int iter=0;iter<12;iter++){matvec(w,x,y,rows,d,fns[k]);for(unsigned j=0;j<rows;j++)checksum+=y[j];}
   double elapsed=secs()-t,cpu=(double)(clock()-c)/CLOCKS_PER_SEC;sink=checksum;
   if(memcmp(y,ref,rows*sizeof(*y)))return 5;
   printf("%u,%u,%zu,%u,%s,%.9f,%.9f,%" PRId64 "\n",rows,d,(size_t)rows*d/2,rep,names[k],elapsed,cpu,checksum);
  }
 }
 free(w);free(x);free(y);free(ref);return 0;
}
