#pragma once
#include "fc_session.h"
#include "obs_logger.h"
namespace fcl {
// Called by the TX owner only AFTER the actual adapter accepted the packet.
// No second authentication, no clock change, and no new control decision.
inline bool observe_tx_generation(LogQueue& logs,uint64_t boot,uint32_t now,uint64_t before,const Tx& tx,const Wire& wire){
    if(tx.phase()!=Phase::ready||tx.generation()==before)return true;
    if(!boot||tx.generation()<before||(wire[3]!=uint8_t(Kind::READY)&&wire[3]!=uint8_t(Kind::STATE))||get(wire.data()+36,8)!=tx.generation()||get(wire.data()+48,4)!=tx.session())return false;
    char hex[161]{};static const char digits[]="0123456789abcdef";
    for(unsigned i=0;i<80;++i){hex[2*i]=digits[wire[i]>>4];hex[2*i+1]=digits[wire[i]&15];}
    return logs.add("FC_OBS_TX_GEN boot=%016llx ms=%lu prefix=%s\n",(unsigned long long)boot,(unsigned long)now,hex);
}
}
