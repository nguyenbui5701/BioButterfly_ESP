#pragma once
#include "fc_session.h"
namespace fcf {
// One owner publishes immutable copies to observational consumers. All
// requested/effective values come directly from the actual kernel snapshot.
struct ControlOutput {
    uint64_t boot=0,sample=0,generation=0;
    uint32_t ms=0;
    fcl::Phase phase=fcl::Phase::closed;
    fcl::State state{};
    gp::Frame input{};
    bool input_valid=false,fault=false,history_exhausted=false,radio=false;
};
inline ControlOutput output(uint64_t boot,uint64_t sample,uint32_t ms,fcl::Phase phase,
    const fcl::State& st,uint64_t generation,const gp::Frame& accepted,uint64_t accepted_generation,
    bool accepted_valid,bool fault,bool history_exhausted,bool radio){
    ControlOutput o;o.boot=boot;o.sample=sample;o.ms=ms;o.phase=phase;o.state=st;o.generation=generation;
    o.fault=fault||st.mode==5;o.history_exhausted=history_exhausted;o.radio=radio;
    o.input_valid=radio&&!o.fault&&phase==fcl::Phase::ready&&accepted_valid&&st.session&&st.last_seq&&
        accepted.session==st.session&&accepted.seq==st.last_seq&&accepted_generation==generation&&st.age<fcl::state_ms&&st.mode!=4;
    if(o.input_valid)o.input=accepted;
    return o;
}
}
