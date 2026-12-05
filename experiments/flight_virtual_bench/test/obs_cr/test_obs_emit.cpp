#include "obs_emit.h"
#include <cassert>
#include <cstdio>
using namespace fcl;
int main(){EmissionTrace e;uint8_t b[96]{};b[79]=17;b[80]=99;assert(e.start());assert(!e.start());assert(e.sent(b,1));assert(e.pending&&!e.front());e.stop();e.complete(2);assert(e.front()->id==1&&e.front()->sent_ms==1&&e.front()->mac_ms==2&&e.front()->prefix[79]==17&&e.front()->prefix.size()==80);assert(!e.start());e.pop();assert(e.start());for(size_t i=0;i<64;++i){assert(e.sent(b,3));e.complete(4);}assert(e.size()==64&&!e.overflow);assert(e.sent(b,5));e.complete(6);assert(e.overflow&&!e.active&&e.size()==64&&e.total==65);assert(e.front()->id==2);std::puts("OBS_EMIT focused native: explicit window, callback completion, 80-byte prefix, bounded overflow PASS");}
