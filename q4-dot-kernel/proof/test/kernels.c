/* Tests the real static functions of q4dot.c by including it.  No timing. */
#define main q4dot_main
#ifndef SRC
#define SRC "../q4dot.c"
#endif
#include SRC
#undef main
#include <sys/mman.h>
#include <unistd.h>
#define NK 6
static uint64_t st=88172645463325252u;
static uint64_t r64(void){st^=st<<13;st^=st>>7;st^=st<<17;return st;}
static long checks;
/* independent oracle: explicit unpack of the documented layout, 64-bit accumulation */
static int64_t oracle(const uint8_t*w,const int8_t*x,unsigned d){int64_t s=0;
 for(unsigned j=0;j<d;j++){unsigned byte=w[j/64*32+j%32];int u=(j%64<32)?byte%16:byte/16;s+=(int64_t)(u-8)*x[j];}return s;}
static void blk(const uint8_t*w,const int8_t*x,const char*what){int c=0;for(int i=0;i<64;i++)c+=8*x[i];
 int64_t e=oracle(w,x,64);for(int k=0;k<NK;k++){int g=fns[k](w,x,c);checks++;if(g!=e){printf("FAIL %s %s got %d want %lld\n",what,names[k],g,(long long)e);exit(1);}}}
/* buffer ending exactly at a PROT_NONE page (and, front=1, starting right after one) */
static void*guard(size_t n,int front){size_t pg=4096,t=(n+pg-1)/pg*pg;uint8_t*p=mmap(0,t+2*pg,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
 if(p==MAP_FAILED)exit(3);mprotect(p,pg,PROT_NONE);mprotect(p+pg+t,pg,PROT_NONE);return front?p+pg:p+pg+t-n;}
static void mv(unsigned rows,unsigned d,int mode,int front){size_t wb=(size_t)rows*d/2;
 uint8_t*w=guard(wb,front);int8_t*x=guard(d,front);int32_t*o=guard(rows*4ul,front);
 for(size_t i=0;i<wb;i++)w[i]=mode==0?r64()>>20:mode==1?255:mode==2?0:mode==3?0:255;
 for(unsigned i=0;i<d;i++)x[i]=mode==0?(int8_t)(r64()>>20):mode==1?-128:mode==2?-128:mode==3?127:127;
 for(int k=0;k<NK;k++){memset(o,0x5a,rows*4ul);matvec(w,x,o,rows,d,fns[k]);
  for(unsigned i=0;i<rows;i++){checks++;if(mode&&i>4&&i+4<rows){if(o[i]!=o[0]){puts("FAIL row");exit(1);}continue;}
   int64_t e=oracle(w+(size_t)i*(d/2),x,d);if(o[i]!=e){printf("FAIL matvec %s rows=%u d=%u mode=%d row=%u got %d want %lld\n",names[k],rows,d,mode,i,o[i],(long long)e);exit(1);}}}
 size_t pg=4096;
#define UN(p,n) {size_t t=((n)+pg-1)/pg*pg;uint8_t*b=(uint8_t*)(p);b=front?b-pg:b+(n)-t-pg;munmap(b,t+2*pg);}
 UN(w,wb)UN(x,d)UN(o,rows*4ul)}
int main(int argc,char**argv){
 __builtin_cpu_init();if(!__builtin_cpu_supports("avx2")||!__builtin_cpu_supports("avxvnni")){puts("SKIP: CPU lacks AVX2/AVX-VNNI");return 77;}
 if(argc>1){unsigned d=atoi(argv[1]);uint8_t*w=calloc(1,d/2+64);int8_t*x=calloc(1,d+64);int32_t o;matvec(w,x,&o,1,d,fns[atoi(argv[2])]);printf("d=%u returned %d\n",d,o);return 0;}
 uint8_t w[32];int8_t x[64];
 /* layout: only x[j] nonzero; every nibble value and x value at every position */
 for(int j=0;j<64;j++)for(int u=0;u<16;u++)for(int v=-128;v<128;v++){
  for(int i=0;i<32;i++)w[i]=r64()>>13;memset(x,0,64);x[j]=v;int b=j%32;w[b]=j<32?(w[b]&240)|u:(w[b]&15)|(u<<4);blk(w,x,"basis");}
 printf("PASS layout: 64 positions x 16 nibbles x 256 activations\n");
 /* every sign/extreme combination by quarter plus uniform extremes */
 static const int8_t ex[]={-128,-127,-1,0,1,127};static const uint8_t we[]={0,255,15,240,128,8,136,119};
 for(int a=0;a<8;a++)for(int b=0;b<8;b++)for(int c=0;c<6;c++)for(int e=0;e<6;e++)for(int m=1;m<64;m*=2){
  for(int i=0;i<32;i++)w[i]=we[(i&m)?a:b];for(int i=0;i<64;i++)x[i]=ex[(i&m)?c:e];blk(w,x,"extreme");}
 /* adversarial: nibble chosen by sign of x to push every lane to its limit */
 for(int n=0;n<2000000;n++){int s=r64()&1;for(int i=0;i<64;i++)x[i]=(r64()>>9&1)?-128:127;
  for(int i=0;i<32;i++){int p=((x[i]<0)^s)?15:0,q=((x[i+32]<0)^s)?15:0;w[i]=p|q<<4;}blk(w,x,"adversarial");}
 for(int n=0;n<10000000;n++){for(int i=0;i<4;i++){uint64_t q=r64();memcpy(w+8*i,&q,8);}for(int i=0;i<8;i++){uint64_t q=r64();memcpy(x+8*i,&q,8);}blk(w,x,"random");}
 puts("PASS block: extremes, 2M adversarial, 10M random");
 for(unsigned d=64;d<=8192;d+=64){mv(1+r64()%7,d,0,0);mv(1+r64()%7,d,0,1);}
 for(int m=0;m<5;m++){mv(3,8192,m,0);mv(3,8192,m,1);}
 puts("PASS matvec: every d=64..8192 step 64, guard pages both sides of w, x and out");
#ifndef SMALL
 mv(32768,8192,0,0);mv(32768,8192,1,0);mv(32768,8192,2,0);
 puts("PASS matvec: full 32768 x 8192, random and both saturating extremes");
#endif
 printf("ALL KERNEL TESTS PASS (%ld comparisons)\n",checks);return 0;}
