#include <Arduino.h>
#include <cstring>
#include "gp_board.h"
#include "gp_trace.h"
#include "radio.h"
using namespace gp;
static Receiver rx;
static Trace trace;
static uint32_t session=0,last_print=0,mac_started=0,ack_sent=0,ack_skipped=0,ack_error=0,mac_ok=0,mac_fail=0,old_events=0;
static bool ready=false,used=false,active=false,mac_pending=false,fault=false;
static void invalidate_display(){rx.display.flags=0;rx.display.buttons=0;for(auto& v:rx.display.axes)v=0;}
static void stop_fault(const char* why){fault=true;active=false;trace.enabled=false;invalidate_display();Serial.printf("GP_STOP role=RX reason=%s axes=0,0,0,0 buttons=0000 flags=0\n",why);}
static const char* state_name(){return rx.state==State::ok?"OK":rx.state==State::stale?"STALE":"WAITING";}
static void summary(){
    Serial.printf("GP_RX_SUMMARY session=%08lX accepted=%lu rejected=%lu last_seq=%lu losses=%lu ack_sent=%lu ack_skipped=%lu ack_error=%lu mac_ok=%lu mac_fail=%lu old_events=%lu drops=%lu pending=%u fault=%u trace_overflow=%lu\n",
        (unsigned long)session,(unsigned long)rx.accepted,(unsigned long)rx.rejected,(unsigned long)rx.last_seq,(unsigned long)rx.losses,(unsigned long)ack_sent,(unsigned long)ack_skipped,(unsigned long)ack_error,(unsigned long)mac_ok,(unsigned long)mac_fail,(unsigned long)old_events,(unsigned long)gp_radio::drops(),unsigned(mac_pending),unsigned(fault),(unsigned long)trace.overflow);
}
static void loss(uint32_t now){
    if(rx.tick(now)){Serial.printf("GP_STALE session=%08lX seq=%lu last_valid_ms=%lu now_ms=%lu age_ms=%lu axes=0,0,0,0 buttons=0000 flags=0\n",(unsigned long)session,(unsigned long)rx.last_seq,(unsigned long)rx.last_ms,(unsigned long)now,(unsigned long)(now-rx.last_ms));}
}
void setup(){
    Serial.begin(115200);ready=valid_map(gp_board::map)&&gp_radio::init();
    Serial.printf("ROLE=RX GP_INPUT_V1 ready=%u build=%s sdk=%s axes=%u buttons=%u\n",unsigned(ready),GP_BUILD_SHA,ESP.getSdkVersion(),unsigned(gp_board::map.axes),unsigned(gp_board::map.buttons));
}
static void command(const char* line,uint32_t now){
    uint32_t id=0;
    if(!strcmp(line,"info")){Serial.printf("ROLE=RX GP_INPUT_V1 ready=%u build=%s sdk=%s channel_ok=%u encrypted=%u axes=%u buttons=%u\n",unsigned(ready&&!fault),GP_BUILD_SHA,ESP.getSdkVersion(),unsigned(ready&&gp_radio::channel_ok()),unsigned(ready),unsigned(gp_board::map.axes),unsigned(gp_board::map.buttons));
        for(unsigned i=0;i<gp_board::map.axes;++i)Serial.printf("AXIS index=%u label=%s\n",i,gp_board::axis_label[i]);
        for(unsigned i=0;i<gp_board::map.buttons;++i)Serial.printf("BUTTON bit=%u label=%s\n",i,gp_board::button_label[i]);
        return;}
    if(!strcmp(line,"status")){summary();return;}
    if(!strcmp(line,"dump")&&!active&&!mac_pending){trace.dump("RX");return;}
    if(!ready||fault)return;
    if(!used&&gp_radio::parse_start(line,id)){
        session=id;used=true;active=true;rx=Receiver{};trace.capture();Serial.printf("GP_START role=RX session=%08lX ms=%lu\n",(unsigned long)session,(unsigned long)now);return;}
    if(active&&!strcmp(line,"capture")){trace.capture();Serial.printf("GP_CAPTURE role=RX last_seq=%lu\n",(unsigned long)rx.last_seq);return;}
    if(active&&!strcmp(line,"end")){active=false;trace.enabled=false;invalidate_display();Serial.printf("GP_END role=RX axes=0,0,0,0 buttons=0000 flags=0 ms=%lu\n",(unsigned long)now);return;}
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
        }else if(active){
            now=millis();
            if(uint32_t(now-e.ms)>=stale_ms){++old_events;continue;}
            if(rx.state==State::ok&&uint32_t(e.ms-rx.last_ms)>=stale_ms)loss(now);
            const State prev=rx.state;Frame a{};
            if(rx.accept(e.bytes,e.length,e.peer,gp_radio::peer(),session,gp_board::map,e.ms,a)!=Result::ok)continue;
            if(prev!=State::ok)Serial.printf("GP_RECOVER session=%08lX seq=%lu ms=%lu\n",(unsigned long)session,(unsigned long)a.seq,(unsigned long)e.ms);
            trace.add(rx.display,e.ms,'R');
            if(mac_pending){++ack_skipped;continue;}
            Wire w{};encode(a,w);
            if(gp_radio::send(w)){++ack_sent;mac_pending=true;mac_started=now;}else ++ack_error;
        }
    }
    now=millis();
    if(mac_pending&&uint32_t(now-mac_started)>=500){stop_fault("missing_send_callback");return;}
    if(active)loss(now);
    if(active&&uint32_t(now-last_print)>=200){last_print=now;print_frame("RX",state_name(),rx.display,now);Serial.printf(" accepted=%lu rejected=%lu\n",(unsigned long)rx.accepted,(unsigned long)rx.rejected);}
    delay(1);
}
