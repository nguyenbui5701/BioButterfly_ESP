#include "obs_trace.h"
#include "obs_trace_reference.h"
#include <cassert>
#include <cstdio>
#include <string>
using namespace fcl;
struct UART {unsigned calls=0;std::string out;int availableForWrite(){return calls%7==0?0:11;}std::size_t write(const uint8_t* p,std::size_t n){assert(n<=64&&n<=11);auto k=std::min<std::size_t>(n,calls%5==0?0:3);out.append(reinterpret_cast<const char*>(p),k);return k;}};
// Drive each serializer under identical bounded backpressure. Only the host
// fixture retains the full old reference, never the target implementation.
template<class T> std::string drain(T& t,LogQueue& q){UART u;t.dump();for(unsigned i=0;i<1500000&&(t.dumping||q.count);++i){u.calls=i;t.pump();q.pump(u);}assert(!t.dumping&&!q.count&&!q.fault&&q.zero&&q.partial);return u.out;}
static Wire frame(unsigned n,unsigned pair){Wire w{};for(unsigned j=0;j<96;++j)w[j]=uint8_t((j>=4&&j<36?pair: n)+j*17u);return w;}
static void add(Trace& a,OriginalTrace& b,unsigned i,unsigned pair){const char types[]="SRBKPIE";char o=types[i%7];Wire w=frame(i,pair);uint64_t slot=UINT64_MAX-uint64_t(i);uint32_t count=UINT32_MAX-i,ms=0xfffffff0u+i;a.add(slot,count,ms,o,&w);b.add(slot,count,ms,o,&w);}
int main(){LogQueue qa,qb;Trace a(qa,"TX");OriginalTrace b(qb,"TX");
    a.start();b.start();for(unsigned i=0;i<512;++i)add(a,b,i,77);assert(a.size==512&&!a.overflow);add(a,b,512,77);assert(a.size==512&&a.overflow&&!a.active);assert(drain(a,qa)==drain(b,qb));std::puts("MEM1_512_513_BYTE_EXACT_PASS");
    a.start();b.start();add(a,b,0,99);add(a,b,1,99);a.end();b.end();assert(drain(a,qa)==drain(b,qb));std::puts("MEM1_NEW_CAPTURE_PAIR_RESET_PASS");
    a.start();b.start();add(a,b,0,17);Wire w=frame(8,18);a.add(UINT64_MAX,UINT32_MAX,0,'B',&w);b.add(UINT64_MAX,UINT32_MAX,0,'B',&w);assert(a.overflow&&!a.active&&a.size==2);for(unsigned j=0;j<80;++j)assert(a.prefix_byte(1,j)==w[j]);b.overflow=true;b.end();add(a,b,2,17);assert(drain(a,qa)==drain(b,qb));std::puts("MEM1_PAIR_MISMATCH_PRESERVES_STOP_AND_FAILS_CLOSED_PASS");
    a.start();b.start();add(a,b,3,21);add(a,b,4,22);add(a,b,0,42);a.end();b.end();assert(!a.overflow&&drain(a,qa)==drain(b,qb));std::puts("MEM1_GAP_DOES_NOT_SET_PAIR_PASS");
    a.start();b.start();a.add(1,1,0,'S',nullptr);b.add(1,1,0,'S',nullptr);assert(a.overflow&&!a.active&&a.size==1);b.overflow=true;b.end();assert(drain(a,qa)==drain(b,qb));std::puts("MEM1_MISSING_PREFIX_TERMINAL_EVIDENCE_PASS");
    std::printf("HOST_LAYOUT old_stride=%zu old_trace=%zu new_trace=%zu delta=%zu\n",sizeof(OriginalTraceRecord),sizeof(OriginalTrace),sizeof(Trace),sizeof(OriginalTrace)-sizeof(Trace));
}
