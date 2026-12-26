/* Tests the real functions of astra_best.c.  SRC is a copy whose only edit is main -> astra_main
 * (verify_all.sh makes it; the file undefines `main` itself, so a macro cannot rename it). No timing. */
#include SRC
#include <sys/mman.h>
static uint64_t st=88172645463325252u;
static uint64_t r64(void){st^=st<<13;st^=st>>7;st^=st<<17;return st;}
static long checks;
static const char*lab;
/* independent oracle, 64-bit */
static int64_t oracle(const uint8_t*w,const int8_t*x,unsigned d){int64_t s=0;
 for(unsigned j=0;j<d;j++){unsigned b=w[j/64*32+j%32];s+=(int64_t)((int)(j%64<32?b%16:b/16)-8)*x[j];}return s;}
/* mapping with inaccessible pages on both sides; data sits against the back (or front) one */
typedef struct{uint8_t*m;size_t len;uint8_t*p;}G;
static G guard(size_t n,int front){size_t t=(n+4095)/4096*4096;G g;g.len=t+8192;
 g.m=mmap(0,g.len,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);if(g.m==MAP_FAILED)exit(3);
 mprotect(g.m,4096,PROT_NONE);mprotect(g.m+4096+t,4096,PROT_NONE);g.p=front?g.m+4096:g.m+4096+t-n;return g;}
static void fail(enum kernel k,int nt,unsigned rows,unsigned d,int mode,unsigned i,int got,long long want){
 printf("FAIL %s %s nt=%d rows=%u d=%u mode=%d row=%u got %d want %lld\n",lab,label[k],nt,rows,d,mode,i,got,want);exit(1);}
static int64_t ref[32768];
/* mode 0 random; 1..4 uniform corners; 5/6 only one nibble half large with split-sign x */
static void one(unsigned rows,unsigned d,int mode,int front,int nt){
 size_t wb=(size_t)rows*d/2;G w=guard(wb,front),x=guard(d,front),y=guard(rows*4ul,front),pk=guard(wb,front),ex=guard(2*wb,front);
 int8_t*X=(int8_t*)x.p;int32_t*Y=(int32_t*)y.p;
 for(size_t i=0;i<wb;i++)w.p[i]=mode==0?r64()>>20:mode==1||mode==3?255:mode==5?0xf0:mode==6?0x0f:0;
 for(unsigned i=0;i<d;i++)X[i]=mode==0?(int8_t)(r64()>>20):mode==1||mode==2?-128:mode<5?127:(i%64<32?-128:127);
 for(unsigned i=0;i<rows;i++)ref[i]=mode&&i?ref[0]:oracle(w.p+(size_t)i*(d/2),X,d);
 mprotect(w.m,w.len,PROT_READ);mprotect(w.m,4096,PROT_NONE);mprotect(w.m+w.len-4096,4096,PROT_NONE);
 for(enum kernel k=BASE;k<COUNT;k++){uint8_t*b=k==PACK4?pk.p:k==EXPAND4?ex.p:w.p;
  if(k>=PACK4)pack(k,b,w.p,rows,d,nt);
  if(k==PACK4)for(unsigned i=0;i<rows/4*4;i++)for(unsigned j=0;j<d/2;j++) /* packed layout, byte by byte */
   if(pk.p[(size_t)(i/4)*(2*d)+j/32*128+i%4*32+j%32]!=w.p[(size_t)i*(d/2)+j]){printf("FAIL pack layout\n");exit(1);}
  for(unsigned i=0;i<rows;i++)Y[i]=(int32_t)~ref[i];
  run(k,b,X,Y,rows,d,nt);
  for(unsigned i=0;i<rows;i++,checks++)if(Y[i]!=ref[i])fail(k,nt,rows,d,mode,i,Y[i],ref[i]);}
 munmap(w.m,w.len);munmap(x.m,x.len);munmap(y.m,y.len);munmap(pk.m,pk.len);munmap(ex.m,ex.len);}
/* the asm wrapper against scalar VPDPBUSD semantics; also proves operand order (u8 = 2nd arg, s8 = 3rd) */
static void dot1(const uint8_t*a,const uint8_t*w,const uint8_t*x){uint32_t s[8],o[8];memcpy(s,a,32);
 _mm256_storeu_si256((vec*)o,dot(load(a),load(w),load(x)));
 for(int i=0;i<8;i++){for(int k=0;k<4;k++)s[i]+=(uint32_t)((int)w[4*i+k]*(int)(int8_t)x[4*i+k]);if(s[i]!=o[i]){puts("FAIL asm dot");exit(1);}}}
static void asmtest(void){uint8_t a[32],w[32],x[32];
#define RND(b) for(int q=0;q<4;q++){uint64_t z=r64();memcpy(b+8*q,&z,8);}
 for(int pos=0;pos<32;pos++)for(unsigned p=0;p<65536;p++){RND(a)RND(w)RND(x)w[pos]=p&255;x[pos]=p>>8;dot1(a,w,x);}
 for(int n=0;n<5000000;n++){RND(a)RND(w)RND(x)dot1(a,w,x);}
 memset(w,255,32);memset(x,127,32);for(int i=0;i<8;i++)((uint32_t*)a)[i]=0x7fffffff;dot1(a,w,x);
 /* aliased inputs: same value as accumulator, w and x */
 for(int n=0;n<100000;n++){RND(a)uint32_t s[8],o[8];memcpy(s,a,32);vec v=load(a);_mm256_storeu_si256((vec*)o,dot(v,v,v));
  for(int i=0;i<8;i++){for(int k=0;k<4;k++)s[i]+=(uint32_t)((int)a[4*i+k]*(int)(int8_t)a[4*i+k]);if(s[i]!=o[i]){puts("FAIL asm alias");exit(1);}}}
 puts("PASS asm dot: all (u8,s8) at 32 positions, 5M random, wrap edge, aliased operands");}
static void ops(void){uint8_t a[32],b[32];uint32_t A[8],B[8],o[8];
 for(int n=0;n<5000000;n++){RND(a)RND(b)memcpy(A,a,32);memcpy(B,b,32);
  _mm256_storeu_si256((vec*)o,_mm256_hadd_epi32(load(a),load(b)));
  for(int h=0;h<8;h+=4)if(o[h]!=A[h]+A[h+1]||o[h+1]!=A[h+2]+A[h+3]||o[h+2]!=B[h]+B[h+1]||o[h+3]!=B[h+2]+B[h+3]){puts("FAIL hadd256");exit(1);}
  _mm256_storeu_si256((vec*)o,_mm256_srai_epi32(load(a),4));for(int i=0;i<8;i++){int64_t z=(int32_t)A[i];int64_t f=z>=0?z/16:-((-z+15)/16);if((int32_t)o[i]!=f){puts("FAIL srai");exit(1);}}
  _mm256_storeu_si256((vec*)o,_mm256_andnot_si256(load(a),load(b)));for(int i=0;i<8;i++)if(o[i]!=(~A[i]&B[i])){puts("FAIL andnot");exit(1);}}
 puts("PASS hadd256, srai, andnot: 5M random registers");}
static void hex(const void*p){const uint8_t*b=p;for(int i=0;i<32;i++)printf("%02x",b[i]);}
static void dump(void){uint8_t s[32],a[32],b[32];vec o;
#define D(n,e) o=(e);printf(n" ");hex(s);putchar(' ');hex(a);putchar(' ');hex(b);putchar(' ');hex(&o);puts("");
 for(int n=0;n<200;n++){RND(s)RND(a)RND(b) D("asmdot",dot(load(s),load(a),load(b))) D("andnot",_mm256_andnot_si256(load(a),load(b)))
  D("srai4",_mm256_srai_epi32(load(a),4)) D("hadd256",_mm256_hadd_epi32(load(a),load(b)))
  vec r[4]={load(s),load(a),load(b),_mm256_xor_si256(load(a),load(b))};int32_t y[8]={0};finish(r,-12345,y);D("finish",load(y))}}
int main(int c,char**v){lab="astra";
 if(!__builtin_cpu_supports("avx2")||!__builtin_cpu_supports("avxvnni")){puts("SKIP: CPU lacks AVX2/AVX-VNNI");return 77;}
 if(c>1&&!strcmp(v[1],"dump")){dump();return 0;}
 omp_set_dynamic(0);asmtest();ops();
 for(unsigned d=64;d<=8192;d+=64)for(int m=0;m<7;m++)one(1+(d/64+m)%9,d,m,(d/64+m)&1,1);
 puts("PASS every d=64..8192, random and 6 extreme patterns, guard pages, read-only w, 1 thread");
 for(int nt=1;nt<=9;nt++)for(unsigned rows=1;rows<=41;rows++)one(rows,64+64*(r64()%4),0,rows&1,nt);
 puts("PASS rows 1..41 x threads 1..9 (all tile remainders, empty slices)");
#ifndef SMALL
 for(int m=0;m<7;m+=(m?2:1)){one(32768,8192,m,0,1);}one(32767,8192,1,0,3);
 puts("PASS full 32768 x 8192 random and extremes; 32767 rows with 3 threads");
#endif
 /* slicing arithmetic of run(), exhaustively for small sizes and at the row limit */
 for(unsigned n=1;n<=64;n++)for(unsigned rows=1;rows<=32768;rows+=rows<600?1:4021){unsigned at=0;
  for(unsigned t=0;t<n;t++){unsigned b=(rows/4*t/n)*4,e=t+1==n?rows:(rows/4*(t+1)/n)*4;if(b!=at||e<b){puts("FAIL slicing");return 1;}at=e;}if(at!=rows){puts("FAIL slicing end");return 1;}}
 puts("PASS slicing formula tiles [0,rows) for 1..64 threads");
 printf("ALL ASTRA TESTS PASS (%ld row comparisons)\n",checks);return 0;}
