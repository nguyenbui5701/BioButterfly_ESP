#pragma once
#include <algorithm>
#include <cstdarg>
#include <cstdio>
#include <cstdint>
#include <cstddef>
namespace fcl {
// Single owner; no callback or ISR access. A status group is all-or-nothing.
struct LogQueue {
    static constexpr unsigned capacity=16, width=320, burst=64;
    char data[capacity][width]{}; uint16_t len[capacity]{};
    unsigned head=0,count=0,offset=0,high=0;
    uint64_t lost=0,zero=0,partial=0,deferred=0;
    bool fault=false;
    bool strict=true,enabled=true;
    uint64_t observer_dropped=0;
    bool reserve(unsigned n,unsigned keep){
        if(!n||n>capacity||keep>capacity-n){loss();return false;}
        if(n+keep>capacity-count){bump(deferred);return false;}
        return true;
    }
    bool begin_group(unsigned n,unsigned keep=0){
        if(group_||!n||n>capacity){loss();return false;}
        if(!reserve(n,keep))return false;
        group_=n;checkpoint_=count;group_failed_=false;return true;
    }
    bool commit_group(){
        if(!group_){loss();return false;}
        const bool ok=!group_failed_&&count-checkpoint_==group_;
        if(!ok){count=checkpoint_;loss();}
        group_=0;group_failed_=false;return ok;
    }
    bool add(const char* format,...){
        if(!strict&&(!enabled||count==capacity)&&!group_){if(observer_dropped!=UINT64_MAX)++observer_dropped;return true;}
        if(count==capacity||(group_&&count-checkpoint_>=group_)){loss();return false;}
        const unsigned i=(head+count)%capacity;
        va_list args;va_start(args,format);int n=vsnprintf(data[i],width,format,args);va_end(args);
        if(n<=0||n>=int(width)){loss();return false;}
        len[i]=uint16_t(n);++count;high=std::max(high,count);return true;
    }
    template<class Writer> void pump(Writer& w){
        if(group_||!count)return;
        const int room=w.availableForWrite();if(room<=0){bump(zero);return;}
        const unsigned n=std::min<unsigned>(unsigned(burst),std::min<unsigned>(unsigned(room),len[head]-offset));
        if(!n){loss();return;}
        const std::size_t written=w.write(reinterpret_cast<const uint8_t*>(data[head]+offset),n);
        if(written>n){loss();return;}
        if(!written)bump(zero);else if(written<n)bump(partial);
        offset+=unsigned(written);if(offset==len[head]){offset=0;head=(head+1)%capacity;--count;}
    }
private:
    unsigned group_=0,checkpoint_=0;bool group_failed_=false;
    void bump(uint64_t& n){if(n==UINT64_MAX)fault=true;else ++n;}
    void loss(){fault=true;group_failed_=group_!=0;bump(lost);}
};
}
