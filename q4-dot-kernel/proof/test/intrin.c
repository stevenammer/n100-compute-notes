/* Checks the hardware/compiler behaviour of each modelled intrinsic against scalar code written
 * from Intel's pseudocode.  Mode "dump" prints cases for proof/Conformance.lean, so the Lean
 * definitions themselves are compared with the silicon.  No timing. */
#include <immintrin.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#define T __attribute__((noinline,target("avx2,avxvnni"),optimize("no-tree-vectorize")))
typedef union{__m256i v;uint8_t u8[32];int8_t s8[32];uint16_t u16[16];int16_t s16[16];uint32_t u32[8];int32_t s32[8];}R;
static uint64_t st=0x9E3779B97F4A7C15u;
static uint64_t r64(void){st^=st<<13;st^=st>>7;st^=st<<17;return st;}
static void die(const char*s){printf("FAIL %s\n",s);exit(1);}
static R rr(void){ /* random, biased to edge bytes */
 static const uint8_t e[]={0,1,15,16,127,128,129,240,254,255};R r;unsigned m=r64()%3;
 for(int i=0;i<32;i++){uint64_t q=r64()>>11;r.u8[i]=(m==0||(m==1&&(q&256)))?(uint8_t)q:e[(q>>9)%10];}return r;}
static int sat(int z){return z>32767?32767:z<-32768?-32768:z;}

T static void ex_maddubs(void){ /* every (u0,x0,u1,x1): 2^32 */
 R a,b,o;for(unsigned p=0;p<65536;p++)for(unsigned q=0;q<65536;q+=16){
  for(int i=0;i<16;i++){a.u8[2*i]=p&255;b.u8[2*i]=p>>8;a.u8[2*i+1]=(q+i)&255;b.u8[2*i+1]=(q+i)>>8;}
  o.v=_mm256_maddubs_epi16(a.v,b.v);
  for(int i=0;i<16;i++)if(o.s16[i]!=sat((int)(p&255)*(int8_t)(p>>8)+(int)((q+i)&255)*(int8_t)((q+i)>>8)))die("maddubs");}
 puts("PASS maddubs_epi16: all 2^32 operand pairs of a word lane");}
T static void ex_words(void){ /* every (a,b): 2^32 */
 R a,b,o,one;one.v=_mm256_set1_epi16(1);for(unsigned p=0;p<65536;p++){a.v=_mm256_set1_epi16((short)p);
  for(unsigned q=0;q<65536;q+=16){for(int i=0;i<16;i++)b.u16[i]=q+i;
  o.v=_mm256_add_epi16(a.v,b.v);for(int i=0;i<16;i++)if(o.u16[i]!=(uint16_t)(p+q+i))die("add16");
  o.v=_mm256_sub_epi16(a.v,b.v);for(int i=0;i<16;i++)if(o.u16[i]!=(uint16_t)(p-q-i))die("sub16");
  if(q%32==0){R c=a;for(int i=0;i<8;i++){c.u16[2*i+1]=q+i;}
   for(int h=0;h<4;h++){for(int i=0;i<8;i++)c.u16[2*i+1]=q+h*8+i;o.v=_mm256_madd_epi16(c.v,one.v);
    for(int i=0;i<8;i++)if(o.s32[i]!=(int)(int16_t)p+(int)(int16_t)(q+h*8+i))die("madd ones");}}}}
 puts("PASS add_epi16, sub_epi16, madd_epi16(r,ones): all 2^32 word pairs");}
T static void ex_nibbles(void){
 R a,o,m;m.v=_mm256_set1_epi8(15);for(int l=0;l<16;l++)for(unsigned p=0;p<65536;p++){
  a=rr();a.u16[l]=p;R s;s.v=_mm256_srli_epi16(a.v,4);for(int i=0;i<16;i++)if(s.u16[i]!=a.u16[i]>>4)die("srli");
  o.v=_mm256_and_si256(s.v,m.v);for(int i=0;i<32;i++)if(o.u8[i]!=a.u8[i]>>4)die("hi nibble");
  o.v=_mm256_and_si256(a.v,m.v);for(int i=0;i<32;i++)if(o.u8[i]!=(a.u8[i]&15))die("lo nibble");}
 puts("PASS nibble split: all 65536 words in each of 16 lanes");}
T static void dp1(R s,R a,R b){R o;o.v=_mm256_dpbusd_avx_epi32(s.v,a.v,b.v);
 for(int i=0;i<8;i++){uint32_t z=s.u32[i];for(int k=0;k<4;k++)z+=(uint32_t)((int)a.u8[4*i+k]*(int)b.s8[4*i+k]);if(o.u32[i]!=z)die("dpbusd");}}
T static void ex_dp(void){
 for(int pos=0;pos<32;pos++)for(unsigned p=0;p<65536;p++){R s=rr(),a=rr(),b=rr();a.u8[pos]=p&255;b.u8[pos]=p>>8;dp1(s,a,b);}
 for(int n=0;n<20000000;n++)dp1(rr(),rr(),rr());
 R s,a,b;s.v=_mm256_set1_epi32(0x7fffffff);a.v=_mm256_set1_epi8(-1);b.v=_mm256_set1_epi8(127);dp1(s,a,b);
 s.v=_mm256_set1_epi32(-2147483647-1);b.v=_mm256_set1_epi8(-128);dp1(s,a,b);
 puts("PASS dpbusd: all (u8,s8) at each of 32 byte positions, 20M random, wrap (non-saturating) edges");}
T static void ex_dw(void){
 for(int n=0;n<20000000;n++){R a=rr(),b=rr(),o;o.v=_mm256_sub_epi32(a.v,b.v);for(int i=0;i<8;i++)if(o.u32[i]!=a.u32[i]-b.u32[i])die("sub32");
  __m128i l=_mm256_castsi256_si128(a.v),h=_mm256_extracti128_si256(a.v,1);uint32_t q[4],t[4];_mm_storeu_si128((void*)q,l);_mm_storeu_si128((void*)t,h);
  if(memcmp(q,a.u8,16)||memcmp(t,a.u8+16,16))die("cast/extract");
  _mm_storeu_si128((void*)q,_mm_add_epi32(l,h));for(int i=0;i<4;i++)if(q[i]!=a.u32[i]+a.u32[4+i])die("add32");
  _mm_storeu_si128((void*)q,_mm_hadd_epi32(l,h));for(int i=0;i<4;i++)if(q[i]!=a.u32[2*i]+a.u32[2*i+1])die("hadd");
  if((uint32_t)_mm_cvtsi128_si32(l)!=a.u32[0])die("cvt");}
 puts("PASS sub_epi32, extracti128, add_epi32, hadd_epi32, cvtsi128: 20M random/edge registers");}
static void hex(const void*p,int n){const uint8_t*b=p;for(int i=0;i<n;i++)printf("%02x",b[i]);}
T static void dump(void){
 for(int n=0;n<200;n++){R a=rr(),b=rr(),s=rr(),o;
#define D(name,e) o.v=(e);printf(name" ");hex(&s,32);putchar(' ');hex(&a,32);putchar(' ');hex(&b,32);putchar(' ');hex(&o,32);puts("");
  D("maddubs",_mm256_maddubs_epi16(a.v,b.v)) D("dpbusd",_mm256_dpbusd_avx_epi32(s.v,a.v,b.v))
  D("madd",_mm256_madd_epi16(a.v,b.v)) D("add16",_mm256_add_epi16(a.v,b.v)) D("sub16",_mm256_sub_epi16(a.v,b.v))
  D("add32",_mm256_add_epi32(a.v,b.v)) D("sub32",_mm256_sub_epi32(a.v,b.v)) D("srli4",_mm256_srli_epi16(a.v,4)) D("and",_mm256_and_si256(a.v,b.v))
  D("hadd128",_mm256_zextsi128_si256(_mm_hadd_epi32(_mm256_castsi256_si128(a.v),_mm256_castsi256_si128(b.v))))
  D("extract1",_mm256_zextsi128_si256(_mm256_extracti128_si256(a.v,1)))
  D("ones8",_mm256_set1_epi8(8)) D("ones16",_mm256_set1_epi16(1))}}
int main(int c,char**v){if(c>1&&!strcmp(v[1],"dump")){dump();return 0;}
 ex_nibbles();ex_dp();ex_dw();ex_words();ex_maddubs();puts("ALL INTRINSIC TESTS PASS");return 0;}
