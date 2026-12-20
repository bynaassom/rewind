#include <obs-module.h>
#include <util/platform.h>
#include <pthread.h>
#include "ring.h"
OBS_DECLARE_MODULE()
typedef struct {obs_source_t *source; pthread_t thread; atomic_bool stop;} Source;
static const char *label(void *unused){return "REWIND Replay (Lab)";}
static void *run(void *arg){
 Source *src=arg;
 struct obs_source_frame *frame=obs_source_frame_create(VIDEO_FORMAT_BGRA,1920,1080);
 Ring *p=NULL; uint64_t last=0,seen=0,retry=0; bool black=false;
 while(!atomic_load(&src->stop)){
  uint64_t now=now60();
  if(!p && now>=retry){p=open60(0);retry=now+50000000;}
  uint64_t top=p?atomic_load(&p->head):0;
  if(top>last){
   uint64_t seq=(!last || top-last>=N)?top:last+1;
   Slot *s=&p->slots[seq%N];
   if(atomic_load(&s->ticket)==seq){
    uint64_t ts=s->when;
    if(ts<=now && now-ts<100000000){
     memcpy(frame->data[0],s->pixels,BYTES);
     atomic_thread_fence(memory_order_seq_cst);
     if(atomic_load(&s->ticket)!=seq)continue;
     frame->timestamp=os_gettime_ns();obs_source_output_video(src->source,frame);
     seen=now60();black=false;
    }
    last=seq;
   }
  }
  if(!black && now>=seen && now-seen>150000000){
   for(int i=0;i<1920*1080;i++)((uint32_t*)frame->data[0])[i]=0xff000000;
   frame->timestamp=os_gettime_ns();obs_source_output_video(src->source,frame);black=true;
  }
  if(p && black && now>=retry){munmap(p,sizeof(Ring));p=NULL;last=0;}
  usleep(1000);
 }
 if(p)munmap(p,sizeof(Ring));
 obs_source_frame_destroy(frame);return NULL;
}
static void *create(obs_data_t *settings,obs_source_t *source){
 Source *s=bzalloc(sizeof(*s));s->source=source;atomic_init(&s->stop,false);
 if(pthread_create(&s->thread,NULL,run,s)){bfree(s);return NULL;}return s;
}
static void destroy(void *arg){Source *s=arg;atomic_store(&s->stop,true);pthread_join(s->thread,NULL);bfree(s);}
static struct obs_source_info info={.id="rewind_lab60",.type=OBS_SOURCE_TYPE_INPUT,.output_flags=OBS_SOURCE_ASYNC_VIDEO,.get_name=label,.create=create,.destroy=destroy};
bool obs_module_load(void){obs_register_source(&info);return true;}
