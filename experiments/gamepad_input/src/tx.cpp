#include <Arduino.h>
#include <cstring>
#include "gp_board.h"
#include "gp_input.h"
#include "gp_trace.h"
#include "radio.h"
using namespace gp;
static Calibration cal[4];
static Debounce buttons[16];
static Pending pending;
static Trace trace;
static Frame latest{};
static uint16_t raw[4]{};
static uint32_t session=0,seq=0,last_slot=0,last_buttons=0,last_sample=0,last_print=0,mac_started=0,pending_seq=0;
static uint32_t skipped=0,attempted=0,send_error=0,mac_ok=0,mac_fail=0,matched=0,ack_rejected=0,ack_timeout=0,invalid_sample=0,paused_slots=0;
static bool ready=false,active=false,used=false,paused=false,collect=false,calibrated=false,mac_pending=false,fault=false,raw_valid=false,button_valid=false;
static void stop_fault(const char* why){fault=true;active=false;trace.enabled=false;Serial.printf("GP_STOP role=TX reason=%s\n",why);}
static void summary(){
    Serial.printf("GP_TX_SUMMARY session=%08lX scheduled=%lu skipped=%lu attempted=%lu send_error=%lu mac_ok=%lu mac_fail=%lu ack_unique=%lu ack_rejected=%lu ack_timeout=%lu invalid_sample=%lu intentional_pause=%lu drops=%lu pending=%u mac_pending=%u fault=%u trace_overflow=%lu\n",
    (unsigned long)session,(unsigned long)seq,(unsigned long)skipped,(unsigned long)attempted,(unsigned long)send_error,(unsigned long)mac_ok,(unsigned long)mac_fail,(unsigned long)matched,(unsigned long)ack_rejected,(unsigned long)ack_timeout,(unsigned long)invalid_sample,(unsigned long)paused_slots,(unsigned long)gp_radio::drops(),unsigned(pending.active()),unsigned(mac_pending),unsigned(fault),(unsigned long)trace.overflow);
}
void setup(){
    Serial.begin(115200);
    ready=valid_map(gp_board::map)&&gp_board::init()&&gp_radio::init();
    Serial.printf("ROLE=TX GP_INPUT_V1 ready=%u build=%s sdk=%s axes=%u buttons=%u\n",unsigned(ready),GP_BUILD_SHA,ESP.getSdkVersion(),unsigned(gp_board::map.axes),unsigned(gp_board::map.buttons));
}
static void command(const char* line,uint32_t now){
    uint32_t id=0;
    if(!strcmp(line,"info")){
        Serial.printf("ROLE=TX GP_INPUT_V1 ready=%u build=%s sdk=%s channel_ok=%u encrypted=%u axes=%u buttons=%u\n",unsigned(ready&&!fault),GP_BUILD_SHA,ESP.getSdkVersion(),unsigned(ready&&gp_radio::channel_ok()),unsigned(ready),unsigned(gp_board::map.axes),unsigned(gp_board::map.buttons));
        return;
    }
    if(!strcmp(line,"status")){summary();return;}
    if(!strcmp(line,"dump")&&!active&&!mac_pending&&!pending.active()){trace.dump("TX");return;}
    if(!ready||fault)return;
    if(!used&&!strcmp(line,"cal center")){
        calibrated=false;collect=false;
        bool ok=gp_board::read_raw(raw);
        if(ok)for(unsigned i=0;i<gp_board::map.axes;++i)ok=cal[i].set_center(raw[i])&&ok;
        collect=ok;Serial.printf("CAL_CENTER ok=%u raw=%u,%u,%u,%u\n",unsigned(ok),raw[0],raw[1],raw[2],raw[3]);return;
    }
    if(!used&&!strcmp(line,"cal finish")){
        if(!collect){Serial.println("CAL_ERROR no_center");return;}
        bool ok=true;
        for(unsigned i=0;i<gp_board::map.axes;++i)ok=cal[i].finish()&&ok;
        calibrated=ok;collect=false;
        for(unsigned i=0;i<gp_board::map.axes;++i)Serial.printf("CAL axis=%u label=%s low=%u center=%u high=%u complete=%u\n",i,gp_board::axis_label[i],cal[i].low,cal[i].center,cal[i].high,unsigned(cal[i].complete));
        Serial.printf("CAL_RESULT ok=%u\n",unsigned(ok));return;
    }
    if(!used&&gp_radio::parse_start(line,id)){
        if(!calibrated){Serial.println("START_BLOCKED calibration");return;}
        session=id;used=true;active=true;paused=false;last_slot=now;latest=Frame{};trace.capture();
        Serial.printf("GP_START role=TX session=%08lX ms=%lu\n",(unsigned long)session,(unsigned long)now);return;
    }
    if(active&&!strcmp(line,"capture")){trace.capture();Serial.printf("GP_CAPTURE role=TX next_seq=%lu\n",(unsigned long)(seq+1));return;}
    if(active&&!strcmp(line,"pause")){paused=true;Serial.printf("GP_PAUSE ms=%lu\n",(unsigned long)now);return;}
    if(active&&!strcmp(line,"resume")){paused=false;Serial.printf("GP_RESUME ms=%lu\n",(unsigned long)now);return;}
    if(active&&!strcmp(line,"end")){active=false;trace.enabled=false;Serial.printf("GP_END role=TX ms=%lu\n",(unsigned long)now);return;}
    Serial.println("GP_COMMAND_BLOCKED");
}
void loop(){
    uint32_t now=millis();char line[48]{};
    if(gp_radio::command(line))command(line,now);
    if(!ready||fault){delay(1);return;}
    if(gp_radio::drops()||!gp_radio::channel_ok()){stop_fault("radio_queue_or_channel");return;}
    gp_radio::Event e{};
    for(unsigned i=0;i<32&&gp_radio::pop(e);++i){
        if(e.send){
            if(!mac_pending||std::memcmp(e.peer,gp_radio::peer(),6)){stop_fault("unexpected_send_callback");return;}
            mac_pending=false;if(e.success)++mac_ok;else ++mac_fail;
        }else if(used){
            uint32_t rtt=0;
            auto result=pending.accept(e.bytes,e.length,e.peer,gp_radio::peer(),e.ms,rtt);
            if(result==Result::ok){++matched;trace.match(pending_seq,rtt);}
            else {++ack_rejected;if(result==Result::late)++ack_timeout;}
        }
    }
    now=millis();
    if(mac_pending&&uint32_t(now-mac_started)>=500){stop_fault("missing_send_callback");return;}
    if(pending.expire(now))++ack_timeout;
    if(uint32_t(now-last_buttons)>=5){
        last_buttons=now;uint16_t bits=0;button_valid=gp_board::read_pressed(bits);
        if(button_valid)for(unsigned i=0;i<gp_board::map.buttons;++i)buttons[i].sample((bits&(uint16_t(1u)<<i))!=0,now);
    }
    if(uint32_t(now-last_sample)>=period_ms){
        last_sample=now;raw_valid=gp_board::read_raw(raw);
        if(collect){if(!raw_valid){collect=false;calibrated=false;Serial.println("CAL_ERROR sample");}
        else for(unsigned i=0;i<gp_board::map.axes;++i)if(!cal[i].observe(raw[i])){collect=false;calibrated=false;Serial.println("CAL_ERROR range");break;}}
    }
    if(active&&uint32_t(now-last_slot)>=period_ms){
        uint32_t due=(now-last_slot)/period_ms;
        if(due>0xffffffffu-seq){stop_fault("sequence_exhausted");return;}
        last_slot+=due*period_ms;
        // Missed periods count as skipped, never burst or hide denominator.
        if(due>1){seq+=due-1;skipped+=due-1;if(paused)paused_slots+=due-1;}
        ++seq;Frame f{};f.kind=Kind::input;f.session=session;f.seq=seq;f.axis_count=gp_board::map.axes;f.button_count=gp_board::map.buttons;
        // Fresh sample for this slot; never substitute cached values after a failed read.
        raw_valid=gp_board::read_raw(raw);
        bool valid=calibrated&&raw_valid&&button_valid;
        for(unsigned i=0;i<gp_board::map.axes;++i)valid=cal[i].normalize(raw[i],gp_board::axis_invert[i],f.axes[i])&&valid;
        for(unsigned i=0;i<gp_board::map.buttons;++i){
            valid=buttons[i].valid()&&valid;
            if(buttons[i].pressed())f.buttons|=uint16_t(1u<<i);
        }
        if(!valid){f.flags=0;f.buttons=0;for(auto& x:f.axes)x=0;++invalid_sample;}
        else f.flags=3;
        latest=f;
        if(paused||!valid||pending.active()||mac_pending){++skipped;if(paused)++paused_slots;trace.add(f,now,paused?'P':!valid?'I':'K',raw);}
        else{
            ++attempted;Wire w{};encode(f,w);
            if(gp_radio::send(w)){
                pending.arm(f,now);pending_seq=seq;mac_pending=true;mac_started=now;trace.add(f,now,'S',raw);
            }else{++send_error;trace.add(f,now,'E',raw);}
        }
    }
    if(uint32_t(now-last_print)>=200){last_print=now;
        if(active){print_frame("TX",paused?"PAUSED":latest.flags==3?"OK":"INVALID",latest,now);
            Serial.printf(" raw=%u,%u,%u,%u ack_unique=%lu\n",raw[0],raw[1],raw[2],raw[3],(unsigned long)matched);}
    }
    delay(1);
}
