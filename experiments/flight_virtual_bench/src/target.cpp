#include <Arduino.h>
#include <WiFi.h>
#include <esp_wifi.h>
#include <esp_now.h>
#include <esp_system.h>
#include <esp_idf_version.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <freertos/task.h>
#include <atomic>
#include "fcf_policy.h"
#include "fcf_output.h"
#include <algorithm>
#include <cstdio>
#include <cstdarg>
#include <cstring>
#include "fc_session.h"
#include "obs_emit.h"
#include "obs_logger.h"
#include "obs_capture.h"
#include "obs_generation.h"
#include "obs_trace.h"
#include "local_config.h"
#include "fc_app_key.h"
#if ESP_IDF_VERSION != ESP_IDF_VERSION_VAL(4,4,7)
#error Review pinned ESP-NOW SDK before changing target
#endif
#if defined(FCL_TX) == defined(FCL_RX)
#error Select exactly one role
#endif
#if defined(FCL_TX)
#include "gp_board.h"
#include "gp_input.h"
#include <nvs.h>
#endif
using namespace fcl;
namespace {
static_assert(sizeof(tx_mac)==6&&sizeof(rx_mac)==6&&sizeof(pmk)==16&&sizeof(lmk)==16&&sizeof(fc_app_key)==32,"private pair configuration lengths");
Mac address(const uint8_t* p){Mac a{};std::memcpy(a.data(),p,6);return a;}
Key appkey(){Key k{};std::memcpy(k.data(),fc_app_key,32);return k;}
const Mac tx_addr=address(tx_mac),rx_addr=address(rx_mac);
#if defined(FCL_TX)
const Mac& self=tx_addr;const Mac& other=rx_addr;const char* role="TX";
#else
const Mac& self=rx_addr;const Mac& other=tx_addr;const char* role="RX";
#endif
bool radio_ready=false,halted=false,paused=false;
bool operational=true,capture_pending=false;
fcf::Retry reconnect;
Phase previous_phase=Phase::closed;
struct Lock {portMUX_TYPE mux=portMUX_INITIALIZER_UNLOCKED;void lock(){portENTER_CRITICAL(&mux);}void unlock(){portEXIT_CRITICAL(&mux);}} lock;
Inbox<Lock> inbox(lock);
struct Completion {bool present=false,ok=false,overflow=false;uint32_t ms=0;Mac peer{};} completion;
SendGate gate;
Slots slots;
uint32_t last_live=0,loop_previous=0,max_loop=0;bool loop_set=false;
uint64_t sent=0,mac_ok=0,invalid=0,pause_count=0,skipped=0;
LogQueue logs;
bool status_pending=false;
CaptureWindow capture_window;
enum class BoundaryCommand {none,start,close};
BoundaryCommand boundary_command=BoundaryCommand::none;
uint32_t boundary_requested=0;
Trace trace(logs,role);
bool channel_ok(){uint8_t c=0;wifi_second_chan_t sec;return esp_wifi_get_channel(&c,&sec)==ESP_OK&&c==6;}
bool rng(void*,uint8_t* b,std::size_t n){if(!radio_ready||!channel_ok())return false;esp_fill_random(b,n);return true;}
#if defined(FCL_TX)
Tx endpoint(tx_addr,rx_addr,appkey(),{rng,nullptr});gp::Calibration calibration[4];gp::Debounce buttons[6];bool calibrated=false,collecting=false,buttons_valid=false;uint16_t raw[4]{};uint32_t last_buttons=0,last_sample=0;gp::Frame latest{};
#else
Rx endpoint(tx_addr,rx_addr,appkey(),{rng,nullptr});gp::Frame last_input{};uint32_t last_input_ms=0;uint64_t last_input_generation=0;bool last_input_valid=false;bool priority=false;bool stale_deadline_fault=false;
#endif
Response pending;
uint64_t obs_boot=0;
EmissionTrace emission;
uint32_t obs_millis(void*){return millis();}
#if defined(FCL_RX)
uint64_t obs_local_id=0;
struct VcoLine {uint16_t len=0;char bytes[320]{};};
QueueHandle_t vco_queue=nullptr;
std::atomic<bool> vco_enabled{true},vco_busy{false};
std::atomic<uint32_t> vco_drops{0};
uint32_t vco_last=0;uint64_t vco_sample=0;
fcf::ControlOutput control_output;
#endif
#if defined(FCL_RX)
uint32_t service_micros(void*){return micros();}
#endif
void on_receive(const uint8_t* mac,const uint8_t* data,int length){Mac p{};if(mac)p=address(mac);inbox.push(data,length<0?0:std::size_t(length),p,[]{return millis();});}
void on_send(const uint8_t* mac,esp_now_send_status_t status){lock.lock();if(completion.present)completion.overflow=true;else{completion.present=true;completion.ok=status==ESP_NOW_SEND_SUCCESS;completion.ms=millis();completion.peer=mac?address(mac):Mac{};}lock.unlock();}
Completion take_completion(){lock.lock();Completion c=completion;completion=Completion{};lock.unlock();return c;}
bool init_radio(){if(!key_valid(appkey())||std::all_of(pmk,pmk+16,[](uint8_t v){return v==0;})||std::all_of(lmk,lmk+16,[](uint8_t v){return v==0;})||tx_addr==rx_addr||!std::memcmp(fc_app_key,pmk,16)||!std::memcmp(fc_app_key+16,pmk,16)||!std::memcmp(fc_app_key,lmk,16)||!std::memcmp(fc_app_key+16,lmk,16))return false;WiFi.persistent(false);if(!WiFi.mode(WIFI_STA))return false;WiFi.setAutoReconnect(false);auto d=esp_wifi_disconnect();if(d!=ESP_OK&&d!=ESP_ERR_WIFI_NOT_CONNECT)return false;if(esp_wifi_set_ps(WIFI_PS_NONE)!=ESP_OK||esp_wifi_set_channel(6,WIFI_SECOND_CHAN_NONE)!=ESP_OK||!channel_ok())return false;uint8_t actual[6]{};if(esp_wifi_get_mac(WIFI_IF_STA,actual)!=ESP_OK||address(actual)!=self)return false;if(esp_now_init()!=ESP_OK||esp_now_set_pmk(pmk)!=ESP_OK)return false;esp_now_peer_info_t p{};std::memcpy(p.peer_addr,other.data(),6);std::memcpy(p.lmk,lmk,16);p.channel=6;p.ifidx=WIFI_IF_STA;p.encrypt=true;return esp_now_add_peer(&p)==ESP_OK&&esp_now_register_recv_cb(on_receive)==ESP_OK&&esp_now_register_send_cb(on_send)==ESP_OK;}
#if defined(FCL_RX)
void local_row(const char* event,const State& s,uint64_t gen,uint32_t now,Phase phase){
    logs.add("FC_OBS_LOCAL boot=%016llx id=%llu event=%s ms=%lu phase=%u session=%08lX generation=%llu last_seq=%lu age=%lu mode=%u reason=%u enable=%u flags=%u requested=%u,%d effective=%u,%d\n",(unsigned long long)obs_boot,(unsigned long long)++obs_local_id,event,(unsigned long)now,unsigned(phase),(unsigned long)s.session,(unsigned long long)gen,(unsigned long)s.last_seq,(unsigned long)s.age,unsigned(s.mode),unsigned(s.reason),unsigned(s.enable),unsigned(s.flags),unsigned(s.requested_throttle),int(s.requested_steer),unsigned(s.effective_throttle),int(s.effective_steer));
}
void local_snapshot(const char* event){auto f=endpoint.state();local_row(event,endpoint.snapshot(),f.generation,millis(),endpoint.phase());}
void observer_drop(){auto n=vco_drops.load();while(n!=UINT32_MAX&&!vco_drops.compare_exchange_weak(n,n+1)){};}
void vco_writer(void*){
    VcoLine item;
    for(;;){
        if(xQueueReceive(vco_queue,&item,portMAX_DELAY)!=pdTRUE)continue;
        vco_busy.store(true);
        if(vco_enabled.load()){
            unsigned off=0;
            while(off<item.len&&vco_enabled.load()){
                const unsigned n=std::min<unsigned>(64,item.len-off);
                // One bounded attempt per chunk, only in this low-priority
                // worker (SDK TX timeout=1ms). Do not pre-gate on free space:
                // HWCDC::write handles disconnected FIFO replacement/flush.
                // A full ring must not permanently prevent those recovery calls.
                auto sent_now=Serial.write(reinterpret_cast<const uint8_t*>(item.bytes+off),n);
                if(sent_now>n)break;
                off+=unsigned(sent_now);
                if(sent_now<n)break;
            }
            if(off!=item.len)observer_drop();
        }
        vco_busy.store(false);
    }
}
void update_control_output(uint32_t now){
    if(vco_sample==UINT64_MAX)return;
    control_output=fcf::output(obs_boot,++vco_sample,now,endpoint.phase(),endpoint.snapshot(),endpoint.state().generation,last_input,last_input_generation,last_input_valid,halted,endpoint.history_exhausted(),radio_ready&&!halted);
}
void publish_vco(uint32_t now){
    if(!vco_queue||!vco_enabled.load()||!control_output.boot||uint32_t(now-vco_last)<100||!control_output.sample)return;
    vco_last=now;const auto& f=control_output;const auto& st=f.state;
    const bool bad=f.fault,valid=f.input_valid;
    VcoLine item;item.bytes[0]='\n';
    const int n=snprintf(item.bytes+1,sizeof(item.bytes)-1,
        "VCO1,%016llx,%s,%llu,%lu,%u,%lu,%llu,%lu,%lu,%u,%u,%u,%u,%d,%d,%d,%d,%u,%u,%d,%u,%d,%u,%u,%u,%lu,%u",
        (unsigned long long)f.boot,FC_BUILD_SHA,(unsigned long long)f.sample,(unsigned long)f.ms,unsigned(f.phase),
        (unsigned long)st.session,(unsigned long long)f.generation,(unsigned long)st.last_seq,(unsigned long)st.age,unsigned(st.mode),unsigned(st.reason),unsigned(st.flags),unsigned(valid),
        valid?int(f.input.axes[0]):0,valid?int(f.input.axes[1]):0,valid?int(f.input.axes[2]):0,valid?int(f.input.axes[3]):0,valid?unsigned(f.input.buttons):0,
        unsigned(st.requested_throttle),int(st.requested_steer),unsigned(st.effective_throttle),int(st.effective_steer),unsigned(st.enable),unsigned(bad),unsigned(f.history_exhausted),(unsigned long)vco_drops.load(),unsigned(f.radio));
    if(n<=0||n+12>int(sizeof(item.bytes))){observer_drop();return;}
    const auto crc=fcf::crc32(reinterpret_cast<const uint8_t*>(item.bytes+1),unsigned(n));
    const int suffix=snprintf(item.bytes+1+n,sizeof(item.bytes)-1-unsigned(n),",%08lx\n",(unsigned long)crc);
    if(suffix!=10){observer_drop();return;}item.len=uint16_t(1+n+suffix);
    if(uxQueueMessagesWaiting(vco_queue))observer_drop();
    if(xQueueOverwrite(vco_queue,&item)!=pdPASS)observer_drop();
}
#endif
void obs_status(){
    auto& a=endpoint.diagnostics();
    logs.add("FC_OBS_EMIT_STATUS boot=%016llx total=%llu pending=%u stored=%u active=%u overflow=%u\n",(unsigned long long)obs_boot,(unsigned long long)emission.total,unsigned(emission.pending),unsigned(emission.size()),unsigned(emission.active),unsigned(emission.overflow));
    logs.add("FC_OBS_AUTH boot=%016llx phase=%u examined=%llu auth=%llu open_failed=%llu unexamined=%llu drop=%llu pending=%u saturated=%u\n",(unsigned long long)obs_boot,unsigned(endpoint.phase()),(unsigned long long)a.examined,(unsigned long long)a.auth_valid,(unsigned long long)a.open_failed,(unsigned long long)a.unexamined,(unsigned long long)a.drop,unsigned(a.pending()),unsigned(a.saturated));
    // All thirteen terminal counters per kind in fixed hex order, each line <320 bytes.
    for(unsigned k=1;k<=6;++k){
        const auto& c=a.counts[k];
        logs.add("FC_OBS_KIND boot=%016llx kind=%u values=%llx,%llx,%llx,%llx,%llx,%llx,%llx,%llx,%llx,%llx,%llx,%llx,%llx\n",(unsigned long long)obs_boot,k,(unsigned long long)c[0],(unsigned long long)c[1],(unsigned long long)c[2],(unsigned long long)c[3],(unsigned long long)c[4],(unsigned long long)c[5],(unsigned long long)c[6],(unsigned long long)c[7],(unsigned long long)c[8],(unsigned long long)c[9],(unsigned long long)c[10],(unsigned long long)c[11],(unsigned long long)c[12]);
    }
}
void obs_pump(){
    if(logs.count>=8)return;
    auto& a=endpoint.diagnostics();const auto* w=(endpoint.phase()==Phase::closed||halted)?a.front():nullptr;
    if(!w){const auto* x=emission.front();if(!x)return;char hex[161]{};static const char digits[]="0123456789abcdef";for(unsigned i=0;i<80;++i){hex[2*i]=digits[x->prefix[i]>>4];hex[2*i+1]=digits[x->prefix[i]&15];}if(logs.add("FC_OBS_EMIT boot=%016llx id=%llu sent_ms=%lu mac_ms=%lu prefix=%s\n",(unsigned long long)obs_boot,(unsigned long long)x->id,(unsigned long)x->sent_ms,(unsigned long)x->mac_ms,hex))emission.pop();return;}
    char hex[161]{};static const char digits[]="0123456789abcdef";
    for(unsigned i=0;i<80;++i){hex[2*i]=digits[w->prefix[i]>>4];hex[2*i+1]=digits[w->prefix[i]&15];}
    if(logs.add("FC_OBS_REJECT boot=%016llx id=%llu arrival=%lu decision_ms=%lu phase=%u kind=%u reason=%u prefix=%s\n",(unsigned long long)obs_boot,(unsigned long long)w->event,(unsigned long)w->arrival,(unsigned long)w->decision_ms,unsigned(w->phase),unsigned(w->kind),unsigned(w->reason),hex))a.pop();
}
void fault(const char* why){if(!halted){halted=true;trace.end();emission.cancel();pending=Response{};
#if defined(FCL_TX)
    endpoint.end();latest=gp::Frame{};
#else
    endpoint.transport_fault(millis());inbox.publish(endpoint.stamp());last_input_valid=false;local_snapshot("fault");
#endif
    logs.add("FC_FAULT role=%s reason=%s ms=%lu\n",role,why,(unsigned long)millis());}}
bool send_wire(const Wire& w,uint32_t now){if(halted||!gate.start(now))return false;if(esp_now_send(other.data(),w.data(),w.size())!=ESP_OK){gate.complete(false);fault("send_error");return false;}++sent;
#if defined(FCL_TX)
    if(w[3]==uint8_t(Kind::CONTROL))emission.sent(w.data(),now);
#else
    if(w[3]==uint8_t(Kind::STATE))emission.sent(w.data(),now);
#endif
    return true;}
void queue_response(const Response& r){if(!r.present)return;if(pending.present){fault("response_overlap");return;}pending=r;}
bool line(char (&out)[48]){static char buf[48]{};static unsigned n=0;static bool bad=false;for(unsigned i=0;i<48&&Serial.available();++i){int c=Serial.read();if(c=='\r')continue;if(c=='\n'){bool ok=n&&!bad;if(ok){buf[n]=0;std::memcpy(out,buf,n+1);}n=0;bad=false;return ok;}if(c<32||c>126||n==47)bad=true;else buf[n++]=char(c);}return false;}
void info(){logs.add("ROLE=%s FC_LINK_V1 ready=%u build=%s sdk=%s channel_ok=%u encrypted=%u key_ready=%u BENCH_ONLY=1\n",role,unsigned(radio_ready&&!halted),FC_BUILD_SHA,ESP.getSdkVersion(),unsigned(radio_ready&&channel_ok()),unsigned(radio_ready),unsigned(radio_ready));}
void state_log(const char* label,const State& s,bool known,uint64_t gen,uint32_t now){logs.add("%s ms=%lu known=%u session=%08lX generation=%llu last_seq=%lu age=%lu mode=%u reason=%u enable=%u flags=%u requested=%u,%d effective=%u,%d\n",label,(unsigned long)now,unsigned(known),(unsigned long)s.session,(unsigned long long)gen,(unsigned long)s.last_seq,(unsigned long)s.age,unsigned(s.mode),unsigned(s.reason),unsigned(s.enable),unsigned(s.flags),unsigned(s.requested_throttle),int(s.requested_steer),unsigned(s.effective_throttle),int(s.effective_steer));}
#if defined(FCL_TX)
bool fresh_sample(gp::Frame& f,uint32_t now){f=gp::Frame{};f.kind=gp::Kind::input;f.axis_count=4;f.button_count=6;uint16_t bits=0;bool ok=calibrated&&gp_board::read_raw(raw)&&gp_board::read_pressed(bits);for(unsigned i=0;i<6;++i){buttons[i].sample((bits&(1u<<i))!=0,now);ok=buttons[i].valid()&&ok;if(buttons[i].pressed())f.buttons|=uint16_t(1u<<i);}for(unsigned i=0;i<4;++i)ok=calibration[i].normalize(raw[i],gp_board::axis_invert[i],f.axes[i])&&ok;if(!ok){f=gp::Frame{};return false;}f.flags=3;return true;}
fcf::Neutral neutral_gate;
const char* cal_problem="not_loaded";
bool cal_load(){
    nvs_handle_t h;auto e=nvs_open("fcf_cal",NVS_READONLY,&h);
    if(e!=ESP_OK){cal_problem=e==ESP_ERR_NVS_NOT_FOUND?"missing":"storage";return false;}
    fcf::CalRecord b{};size_t n=b.size();e=nvs_get_blob(h,"record",b.data(),&n);nvs_close(h);
    if(e!=ESP_OK){cal_problem=e==ESP_ERR_NVS_NOT_FOUND?"missing":"storage_or_length";return false;}
    if(n!=b.size()||!fcf::decode(b,calibration)){cal_problem="schema_crc_mapping_range";return false;}
    cal_problem="none";return true;
}
bool cal_save(){
    fcf::CalRecord b{},check{};if(!fcf::encode(calibration,b))return false;
    nvs_handle_t h;if(nvs_open("fcf_cal",NVS_READWRITE,&h)!=ESP_OK)return false;
    bool ok=nvs_set_blob(h,"record",b.data(),b.size())==ESP_OK&&nvs_commit(h)==ESP_OK;
    size_t n=check.size();ok=ok&&nvs_get_blob(h,"record",check.data(),&n)==ESP_OK&&n==b.size()&&check==b;
    nvs_close(h);return ok;
}
void input_poll(uint32_t now){if(uint32_t(now-last_buttons)>=5){last_buttons=now;uint16_t bits=0;buttons_valid=gp_board::read_pressed(bits);if(buttons_valid)for(unsigned i=0;i<6;++i)buttons[i].sample((bits&(1u<<i))!=0,now);}if(collecting&&uint32_t(now-last_sample)>=50){last_sample=now;if(!gp_board::read_raw(raw)){collecting=false;calibrated=false;fault("cal_read");return;}for(unsigned i=0;i<4;++i)if(!calibration[i].observe(raw[i])){collecting=false;calibrated=false;fault("cal_range");return;}}}
void tx_slot(uint32_t now){if(endpoint.phase()!=Phase::ready)return;auto before=slots.scheduled;if(!slots.due(now))return;auto n=uint32_t(slots.scheduled-before);if(n>1){trace.add(before+1,n-1,now,'K');skipped+=n-1;}gp::Frame f{};bool ok=fresh_sample(f,now);latest=f;Wire w{};char outcome='K';if(paused){outcome='P';++pause_count;}else if(!ok){outcome='I';++invalid;}else if(!gate.busy&&!pending.present&&endpoint.control(now,f,w)){outcome=send_wire(w,now)?'S':'E';}if(outcome!='S')++skipped;trace.add(slots.scheduled,1,now,outcome,outcome=='S'?&w:nullptr);}
#endif
void try_status(){
    if(!status_pending)return;
    std::size_t ingress_pending=0;const auto ingress=inbox.ingress(ingress_pending);
    if(!ingress.accounted(endpoint.diagnostics(),ingress_pending)||ingress.dropped)fault("ingress_accounting");
#if defined(FCL_RX)
    constexpr unsigned records=12;
#else
    constexpr unsigned records=11;
#endif
    if(!logs.begin_group(records,4))return;
    logs.add("FC_OBS_LOG boot=%016llx high=%u lost=%llu zero=%llu partial=%llu deferred=%llu\n",(unsigned long long)obs_boot,logs.high,(unsigned long long)logs.lost,(unsigned long long)logs.zero,(unsigned long long)logs.partial,(unsigned long long)logs.deferred);
#if defined(FCL_RX)
    const auto& c=endpoint.service_clock();logs.add("FC_OBS_TICK boot=%016llx calls=%llu max_us=%lu over=%llu reversal=%llu terminal=%u kinds=%llx,%llx,%llx,%llx,%llx,%llx,%llx\n",(unsigned long long)obs_boot,(unsigned long long)c.calls,(unsigned long)c.max_us,(unsigned long long)c.over,(unsigned long long)c.reversals,unsigned(c.terminal),(unsigned long long)c.by_kind[0],(unsigned long long)c.by_kind[1],(unsigned long long)c.by_kind[2],(unsigned long long)c.by_kind[3],(unsigned long long)c.by_kind[4],(unsigned long long)c.by_kind[5],(unsigned long long)c.by_kind[6]);
#endif
    logs.add("FC_OBS_INGRESS boot=%016llx received=%llu enqueued=%llu dropped=%llu drained=%llu pending=%u saturated=%u\n",(unsigned long long)obs_boot,(unsigned long long)ingress.received,(unsigned long long)ingress.enqueued,(unsigned long long)ingress.dropped,(unsigned long long)ingress.drained,unsigned(ingress_pending),unsigned(ingress.saturated));
    obs_status();logs.add("FC_STATUS role=%s phase=%u scheduled=%llu skipped=%llu sent=%llu mac_ok=%llu invalid=%llu pause=%llu max_loop=%lu trace_overflow=%u fault=%u pending=%u\n",role,unsigned(endpoint.phase()),(unsigned long long)slots.scheduled,(unsigned long long)(skipped),(unsigned long long)sent,(unsigned long long)mac_ok,(unsigned long long)invalid,(unsigned long long)pause_count,(unsigned long)max_loop,unsigned(trace.overflow),unsigned(halted),unsigned(gate.busy));    status_pending=false;if(!logs.commit_group())fault("status_group");
}
void finish_end(uint32_t now){
    trace.end();emission.stop();pending=Response{};
#if defined(FCL_TX)
    endpoint.end();latest=gp::Frame{};paused=false;
#else
    const bool ended=endpoint.end(now);inbox.publish(endpoint.stamp());last_input_valid=false;if(!ended){fault("end_not_completed");logs.add("FC_COMMAND_BLOCKED\n");return;}local_snapshot("end");
#endif
    logs.add("FC_END role=%s ms=%lu\n",role,(unsigned long)now);
}
CaptureAnchor capture_values(){
    CaptureAnchor a;a.boot=obs_boot;
#if defined(FCL_TX)
    a.session=endpoint.session();a.generation=endpoint.generation();constexpr unsigned kind=6;
#else
    const auto state=endpoint.state();a.session=state.session;a.generation=state.generation;constexpr unsigned kind=5;
#endif
    const auto& d=endpoint.diagnostics();a.accepted=d.counts[kind][unsigned(Decision::accepted)];a.stop=d.counts[kind][unsigned(Decision::stop)];
    a.scheduled=slots.scheduled;a.sent=sent;a.skipped=skipped;a.pause=pause_count;a.invalid=invalid;return a;
}
void service_boundary(){
    if(boundary_command==BoundaryCommand::none||halted)return;
    const auto now=millis();const bool start=boundary_command==BoundaryCommand::start;
    // Bounded deferred continuation of one command, not a command retry.
    if(uint32_t(now-boundary_requested)>(start?150u:500u)){fault("capture_boundary_timeout");return;}
    if(start&&endpoint.phase()!=Phase::ready){fault("capture_boundary_phase");return;}
    if(!start&&(gate.busy||pending.present))return;
    if(!start&&!capture_window.active){
        if(!logs.reserve(4,2))return;
        boundary_command=BoundaryCommand::none;finish_end(now);return;
    }
    auto result=capture_window.transact(start,inbox,logs,trace,capture_values(),endpoint.diagnostics(),[]{return millis();},role,start?2u:5u);
    if(result==CaptureResult::deferred)return;
    if(result==CaptureResult::fault){fault("capture_boundary");return;}
    boundary_command=BoundaryCommand::none;
    if(start)logs.add("FC_CAPTURE role=%s ms=%lu\n",role,(unsigned long)capture_window.first.ms);
    else finish_end(capture_window.last.ms);
}
void command(const char* s,uint32_t now){
    // Explicit, one-way maintenance selection while unbound. The original
    // strict capture path is not the default operational prerequisite.
    if(operational&&!std::strcmp(s,"capture mode")){
        if(halted||gate.busy||pending.present||logs.fault||logs.count||status_pending)return;
#if defined(FCL_TX)
        if(endpoint.phase()!=Phase::closed||collecting)return;
#else
        if((endpoint.phase()!=Phase::closed&&endpoint.phase()!=Phase::hello)||endpoint.state().session||endpoint.state().virtual_enable||endpoint.state().mode==fc::Mode::FAULT_LATCHED)return;
        if(endpoint.phase()==Phase::hello&&!endpoint.end(now)){fault("capture_mode_end");return;}
        inbox.publish(endpoint.stamp());vco_enabled.store(false);
#endif
        operational=false;capture_pending=true;return;
    }
    if(capture_pending)return;
    if(operational){
#if defined(FCL_TX)
        if(std::strcmp(s,"cal center")&&std::strcmp(s,"cal finish")&&std::strcmp(s,"info")&&std::strcmp(s,"status"))return;
#else
        // Viewer has no command path. No RX host command may change
        // operational authority, including end, begin, or fault clear.
        return;
#endif
    }
    if(boundary_command!=BoundaryCommand::none){fault("boundary_command_overlap");return;}
    if(!std::strcmp(s,"info")){info();return;}
    if(!std::strcmp(s,"status")){if(status_pending){logs.add("FC_COMMAND_BLOCKED\n");return;}status_pending=true;return;}
    if(!std::strcmp(s,"end")){if(halted){logs.add("FC_COMMAND_BLOCKED\n");return;}boundary_command=BoundaryCommand::close;boundary_requested=now;return;}
    if(!std::strcmp(s,"dump")&&endpoint.phase()==Phase::closed&&!gate.busy){trace.dump();return;}if(halted||!radio_ready||trace.dumping){logs.add("FC_COMMAND_BLOCKED\n");return;}if(!std::strcmp(s,"obs witness")&&endpoint.phase()==Phase::ready&&emission.start()){logs.add("FC_OBS_WITNESS_START boot=%016llx ms=%lu\n",(unsigned long long)obs_boot,(unsigned long)now);return;}if(!std::strcmp(s,"obs witness end")&&endpoint.phase()==Phase::ready&&emission.active){emission.stop();logs.add("FC_OBS_WITNESS_END boot=%016llx ms=%lu\n",(unsigned long long)obs_boot,(unsigned long)now);return;}if(!std::strcmp(s,"capture")&&endpoint.phase()==Phase::ready){if(capture_window.used||capture_window.active){fault("capture_repeated");return;}boundary_command=BoundaryCommand::start;boundary_requested=now;return;}
#if defined(FCL_TX)
    if(endpoint.phase()==Phase::closed&&!gate.busy&&!std::strcmp(s,"cal center")){uint16_t bits=0;calibrated=false;collecting=gp_board::read_raw(raw)&&gp_board::read_pressed(bits)&&bits==0;for(unsigned i=0;i<4;++i)collecting=(raw[i]>=200&&raw[i]<=3895&&calibration[i].set_center(raw[i]))&&collecting;logs.add("CAL_CENTER ok=%u raw=%u,%u,%u,%u\n",unsigned(collecting),raw[0],raw[1],raw[2],raw[3]);return;}
    if(endpoint.phase()==Phase::closed&&!gate.busy&&collecting&&!std::strcmp(s,"cal finish")){collecting=false;calibrated=true;for(unsigned i=0;i<4;++i){calibrated=calibration[i].finish()&&calibrated;logs.add("CAL axis=%u low=%u center=%u high=%u complete=%u\n",i,calibration[i].low,calibration[i].center,calibration[i].high,unsigned(calibration[i].complete));}gp::Frame f{};calibrated=fresh_sample(f,now)&&!f.buttons&&f.axes[0]==0&&f.axes[1]==0&&f.axes[2]==0&&f.axes[3]==0;if(calibrated&&operational){calibrated=cal_save();/* Explicit unbound NVS maintenance; no active scheduler interval. */loop_set=false;}neutral_gate.clear();logs.add("CAL_RESULT ok=%u\n",unsigned(calibrated));return;}
    if(!std::strcmp(s,"begin")&&!gate.busy){Wire w{};if(endpoint.begin(now,calibrated,w)){Response r;r.present=true;r.wire=w;queue_response(r);logs.add("FC_BEGIN role=TX\n");return;}}
    if(endpoint.phase()==Phase::ready&&!std::strcmp(s,"pause")){paused=true;logs.add("FC_PAUSE ms=%lu\n",(unsigned long)now);return;}if(endpoint.phase()==Phase::ready&&!std::strcmp(s,"resume")){paused=false;logs.add("FC_RESUME ms=%lu\n",(unsigned long)now);return;}
#else
    if(!std::strcmp(s,"bench start")&&!gate.busy&&endpoint.begin(now,true)){local_snapshot("pre_ready");logs.add("FC_BEGIN role=RX BENCH_ONLY=1\n");return;}
    if(endpoint.phase()==Phase::ready&&!std::strcmp(s,"mock fault")){if(!endpoint.fault(now)){fault("mock_fault_not_completed");logs.add("FC_COMMAND_BLOCKED\n");return;}inbox.publish(endpoint.stamp());priority=true;logs.add("FC_MOCK_FAULT ms=%lu\n",(unsigned long)now);return;}
    if(endpoint.phase()==Phase::ready&&!std::strcmp(s,"mock restore")){if(!endpoint.restore_mock(now)){fault("mock_restore_not_completed");logs.add("FC_COMMAND_BLOCKED\n");return;}priority=true;logs.add("FC_MOCK_RESTORED ms=%lu\n",(unsigned long)now);return;}
    if(endpoint.phase()==Phase::ready&&!std::strcmp(s,"mock clear")){bool ok=endpoint.clear(now);inbox.publish(endpoint.stamp());if(endpoint.service_clock().terminal){fault("mock_clear_not_completed");logs.add("FC_COMMAND_BLOCKED\n");return;}priority=true;logs.add("FC_MOCK_CLEAR ok=%u ms=%lu\n",unsigned(ok),(unsigned long)now);return;}
#endif
    logs.add("FC_COMMAND_BLOCKED\n");}
std::array<Queued,queue_max> batch;
#if defined(FCL_RX)
BatchReport report;
void rx_transition(void*,const fc::FC_STATE_V1& before,const fc::FC_STATE_V1& after,uint32_t now,uint32_t safe){if(before.generation!=after.generation||before.mode!=after.mode||before.reason!=after.reason){priority=true;last_input_valid=false;local_row("transition",endpoint.snapshot(),after.generation,safe,endpoint.phase());logs.add("FC_TRANSITION ms=%lu safe_ms=%lu session=%08lX gen=%llu mode=%u reason=%u last_seq=%lu age=%lu\n",(unsigned long)now,(unsigned long)safe,(unsigned long)after.session,(unsigned long long)after.generation,unsigned(after.mode),unsigned(after.reason),(unsigned long)after.last_seq,(unsigned long)after.age_ms);}if(before.mode!=fc::Mode::FAILSAFE_STOP&&after.mode==fc::Mode::FAILSAFE_STOP&&after.reason==fc::Reason::timeout){auto age=uint32_t(after.age_ms+uint32_t(safe-now));logs.add("FC_STALE last_valid=%lu safe_ms=%lu age=%lu\n",(unsigned long)(now-after.age_ms),(unsigned long)safe,(unsigned long)age);if(age>500)stale_deadline_fault=true;}}
void check_rx_terminal(){if(endpoint.service_clock().terminal)fault("kernel_deadline_us");if(stale_deadline_fault)fault("stale_deadline");}
void rx_tick(){auto start=millis();if(halted)endpoint.transport_fault(start);else endpoint.step_into(start,nullptr,0,false,report);inbox.publish(endpoint.stamp());check_rx_terminal();update_control_output(millis());}
#endif
}
void setup(){Serial.begin(115200);
    endpoint.operational(true);logs.strict=false;
#if defined(FCL_RX)
    logs.enabled=false;
    Serial.setTxTimeoutMs(1);
    vco_queue=xQueueCreate(1,sizeof(VcoLine));
    if(vco_queue&&xTaskCreate(vco_writer,"vco",3072,nullptr,0,nullptr)!=pdPASS){vQueueDelete(vco_queue);vco_queue=nullptr;}
#endif
#if defined(FCL_RX)
    const auto boot_state=endpoint.snapshot();const auto boot_gen=endpoint.state().generation;const auto boot_ms=millis();
#endif
    radio_ready=init_radio();
#if defined(FCL_TX)
    radio_ready=radio_ready&&gp_board::init();
    if(radio_ready)calibrated=cal_load();
    logs.add("FCF_CAL state=%s reason=%s\n",calibrated?"CAL_VALID":"CAL_REQUIRED",cal_problem);
#else
    inbox.publish(endpoint.stamp());
#endif
    if(radio_ready){if(!rng(nullptr,reinterpret_cast<uint8_t*>(&obs_boot),sizeof(obs_boot))||!obs_boot)radio_ready=false;}
    if(!endpoint.diagnostics().set_clock(obs_millis,nullptr))radio_ready=false;
    info();logs.add("FC_OBS_BOOT role=%s boot=%016llx ms=%lu\n",role,(unsigned long long)obs_boot,(unsigned long)millis());
#if defined(FCL_RX)
    local_row("boot",boot_state,boot_gen,boot_ms,Phase::closed);
#endif
    if(!radio_ready)fault("init");
#if defined(FCL_RX)
    if(!endpoint.set_service_observer(rx_transition,obs_millis,nullptr)||!endpoint.start_service_clock(service_micros,nullptr))fault("service_clock_init");
#endif
}
void loop(){uint32_t now=millis();if(loop_set){auto gap=uint32_t(now-loop_previous);max_loop=std::max(max_loop,gap);if(gap>10)fault("loop_deadline");}loop_set=true;loop_previous=now;
#if defined(FCL_RX)
    rx_tick();
#endif
    auto c=take_completion();
    if(c.overflow||(c.present&&(!gate.busy||c.peer!=other||uint32_t(c.ms-gate.since)>=500)))fault("callback");
    else if(c.present){
        if(c.ok){if(!gate.complete(true))fault("callback");else{++mac_ok;emission.complete(c.ms);}}
        else if(!operational||!gate.delivery_lost())fault("callback");
        else{
#if defined(FCL_TX)
            endpoint.end();pending=Response{};latest=gp::Frame{};neutral_gate.clear();reconnect.failed(now);previous_phase=Phase::closed;
#endif
            // RX retains its binding until independent watchdog service has
            // actually reached safe output; a failed delivery is not ARM.
        }
    }
    if(!gate.tick(now))fault("callback_timeout");
    if(radio_ready&&!channel_ok())fault("channel");bool overflow=false;auto n=inbox.drain(batch,overflow);now=millis();
#if defined(FCL_TX)
    if(overflow)fault("queue_overflow");endpoint.tick(now);auto was=endpoint.phase();for(std::size_t j=0;j<n;++j){if(halted){endpoint.diagnostics().add_unexamined(n-j);break;}Response r;const auto generation_before=endpoint.generation();if(endpoint.receive(now,batch[j].ms,batch[j].wire.data(),batch[j].length,batch[j].source,r)){if(!observe_tx_generation(logs,obs_boot,now,generation_before,endpoint,batch[j].wire))fault("generation_evidence");if(!halted)queue_response(r);}}if(was!=Phase::ready&&endpoint.phase()==Phase::ready){if(!capture_window.binding())fault("capture_binding");slots=Slots{};slots.start(now);paused=false;}
    if(endpoint.internal_fault())fault("tx_internal_crypto");
    if(!halted)input_poll(now);
#else
    auto phase_before=endpoint.phase();if(halted){endpoint.diagnostics().add_unexamined(n);report.count=0;report.stop=false;report.response=Response{};}else endpoint.step_into(now,batch.data(),n,overflow,report);auto& result=report;inbox.publish(endpoint.stamp());check_rx_terminal();if(!halted)queue_response(result.response);
    if(phase_before!=endpoint.phase()){if(endpoint.phase()==Phase::ready){if(!capture_window.binding())fault("capture_binding");slots=Slots{};slots.start(now);priority=true;local_snapshot("ready");}else if(endpoint.phase()==Phase::confirm)local_snapshot("pre_ready");}
    if(result.stop){const uint32_t safe=result.stop_safe_ms;auto latency=uint32_t(safe-(now-result.stop_latency));trace.add(get(result.stop_wire.data()+44,4),1,now-result.stop_latency,'B',&result.stop_wire);logs.add("FC_STOP rx_ms=%lu safe_ms=%lu latency=%lu\n",(unsigned long)(now-result.stop_latency),(unsigned long)safe,(unsigned long)latency);if(latency>50)fault("stop_deadline");}
    for(std::size_t j=0;j<result.count;++j){const auto& a=result.accepted[j];trace.add(a.seq,1,a.ms,'R',&a.wire);last_input=a.frame;last_input_ms=a.ms;last_input_generation=a.generation;last_input_valid=!halted;}
    if(overflow)fault("queue_overflow");update_control_output(millis());
#endif
    if(n||overflow){std::size_t remaining=0;const auto ingress=inbox.ingress(remaining);if(!ingress.accounted(endpoint.diagnostics(),remaining)||ingress.dropped)fault("ingress_accounting");}
    now=millis();char cmd[48]{};if(line(cmd)){
#if defined(FCL_RX)
    command(cmd,now);check_rx_terminal();
#else
    command(cmd,now);
#endif
    }
    if(capture_pending){
#if defined(FCL_RX)
        if(!vco_busy.load()){
#endif
            endpoint.operational(false);logs.strict=true;logs.enabled=true;capture_pending=false;
            logs.add("FCF_MODE CAPTURE_ONLY\n");
#if defined(FCL_RX)
        }
#endif
    }
    service_boundary();now=millis();
    if(operational&&!halted){
#if defined(FCL_TX)
        if(previous_phase!=Phase::closed&&endpoint.phase()==Phase::closed){pending=Response{};neutral_gate.clear();reconnect.failed(now);}
        previous_phase=endpoint.phase();
        State remote;if(endpoint.monitor(now,remote))reconnect.connected();
        if(endpoint.phase()==Phase::closed&&!gate.busy&&!pending.present&&!collecting&&calibrated&&!endpoint.history_exhausted()){
            gp::Frame f{};const bool valid=fresh_sample(f,now)&&!f.buttons&&f.axes[0]==0&&f.axes[1]==0&&f.axes[2]==0&&f.axes[3]==0;
            if(neutral_gate.observe(now,valid)&&reconnect.due(now)){
                Wire w{};if(!endpoint.begin(now,true,w))fault("autonomous_tx_begin");
                else{Response r;r.present=true;r.wire=w;queue_response(r);previous_phase=endpoint.phase();neutral_gate.clear();}
            }
        }else if(endpoint.phase()!=Phase::closed)neutral_gate.clear();
        if(endpoint.history_exhausted()&&endpoint.phase()==Phase::closed&&uint32_t(now-last_live)>=1000){last_live=now;logs.add("FCF_LINK HISTORY_EXHAUSTED deliberate_reset_required\n");}
#else
        if(previous_phase!=Phase::closed&&endpoint.phase()==Phase::closed){pending=Response{};last_input_valid=false;reconnect.failed(now);}
        previous_phase=endpoint.phase();
        if(endpoint.phase()==Phase::ready)reconnect.connected();
        const auto st=endpoint.state();
        if(endpoint.phase()==Phase::closed&&!gate.busy&&!pending.present&&!endpoint.history_exhausted()&&st.mode!=fc::Mode::FAULT_LATCHED&&!st.session&&!st.virtual_enable&&!st.effective_throttle&&!st.effective_steer&&reconnect.due(now)){
            if(!endpoint.begin(now,true))fault("autonomous_rx_begin");
            else previous_phase=endpoint.phase();
        }
        inbox.publish(endpoint.stamp());
#endif
    }
    if(logs.fault)fault("trace_or_log_overflow");
    if(!halted&&pending.present&&!gate.busy){auto w=pending.wire;pending=Response{};if(!endpoint.handshake_send_allowed(millis(),Kind(w[3]))){if(!(operational&&endpoint.phase()==Phase::closed))fault("handshake_send_expired");}else send_wire(w,millis());}
#if defined(FCL_TX)
    if(!halted&&boundary_command!=BoundaryCommand::close)tx_slot(now);
    if(endpoint.internal_fault())fault("tx_internal_crypto");
#else
    if(endpoint.phase()==Phase::ready&&!halted&&boundary_command!=BoundaryCommand::close){if(slots.due(now))priority=true;if(priority&&!gate.busy&&!pending.present){Wire w{};bool ok=endpoint.telemetry(now,w);inbox.publish(endpoint.stamp());check_rx_terminal();if(!halted&&ok){priority=false;send_wire(w,millis());}else if(!(operational&&endpoint.phase()==Phase::closed))fault("state_invalid");}}
#endif
    if(!operational&&!capture_pending&&!halted&&endpoint.phase()==Phase::ready&&uint32_t(now-last_live)>=200){
#if defined(FCL_TX)
        constexpr unsigned live_records=2;
#else
        constexpr unsigned live_records=3;
#endif
        if(logs.begin_group(live_records,5)){
#if defined(FCL_TX)
        logs.add("FC_TX ms=%lu valid=%u axes=%d,%d,%d,%d buttons=%04X slot=%llu\n",(unsigned long)now,unsigned(latest.flags==3),latest.axes[0],latest.axes[1],latest.axes[2],latest.axes[3],unsigned(latest.buttons),(unsigned long long)slots.scheduled);State s;bool known=endpoint.monitor(now,s);state_log("FC_TX_STATE",s,known,known?endpoint.generation():0,now);
#else
        auto f=endpoint.state();bool valid=last_input_valid&&f.last_seq==last_input.seq&&uint32_t(now-last_input_ms)<450&&f.mode!=fc::Mode::FAILSAFE_STOP&&f.mode!=fc::Mode::FAULT_LATCHED;logs.add("FC_RX_INPUT ms=%lu valid=%u axes=%d,%d,%d,%d buttons=%04X last_seq=%lu\n",(unsigned long)now,unsigned(valid),valid?last_input.axes[0]:0,valid?last_input.axes[1]:0,valid?last_input.axes[2]:0,valid?last_input.axes[3]:0,valid?unsigned(last_input.buttons):0,(unsigned long)f.last_seq);state_log("FC_RX_STATE",endpoint.snapshot(),true,f.generation,now);local_snapshot("heartbeat");
#endif
        if(logs.commit_group())last_live=now;else fault("live_group");
        }
    }
    try_status();
    if(endpoint.diagnostics().drop||endpoint.diagnostics().saturated||emission.overflow)fault("obs_overflow");
    if(trace.overflow||logs.fault)fault("trace_or_log_overflow");
    if(!operational&&!capture_pending){trace.pump();obs_pump();logs.pump(Serial);}
#if defined(FCL_TX)
    else if(operational)logs.pump(Serial);
#endif
#if defined(FCL_RX)
    rx_tick();
    if(operational)publish_vco(millis());
#endif
    delay(1);
}
