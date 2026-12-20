#include <stdio.h>
#include <errno.h>
#include <string.h>
#include <stdlib.h>
#include <unistd.h>
#include <math.h>
#include "Processing.NDI.Lib.h"

int main(int argc,char **argv){
 if(!NDIlib_initialize())return 2;
 const char *group=getenv("RW_NDI_GROUP");
 // Dedicated programme sender. Resolve profiles locally, never trust raw sizes.
 if(argc==3 && !strcmp(argv[1],"--program")){
  int hd=!strcmp(argv[2],"1080p60");
  if(!hd && strcmp(argv[2],"720p30"))return 7;
  int w=hd?1920:1280,h=hd?1080:720;
  NDIlib_send_create_t config={.p_ndi_name="REWIND PGM",.p_groups=group,.clock_video=false};
  NDIlib_send_instance_t tx=NDIlib_send_create(&config);
  if(!tx)return 6;
  // Alternate buffers until the next async submission releases the previous one.
  static uint8_t data[2][1920*1080*4];
  int slot=0;
  const char *opt=getenv("RW_NDI_ASYNC");
  int async=opt && !strcmp(opt,"1");
  NDIlib_video_frame_v2_t v={.xres=w,.yres=h,.FourCC=NDIlib_FourCC_video_type_BGRX,.frame_rate_N=hd?60:30,.frame_rate_D=1,.frame_format_type=NDIlib_frame_format_type_progressive,.timecode=NDIlib_send_timecode_synthesize,.p_data=data[0],.line_stride_in_bytes=w*4};
  size_t size=(size_t)w*h*4,got;
  int failed=0;
  for(;;){
   got=0;
   while(got<size){
    ssize_t count=read(STDIN_FILENO,data[slot]+got,size-got);
    if(count<0 && errno==EINTR)continue;
    if(count<=0){failed=count<0 || got!=0;break;}
    got+=(size_t)count;
   }
   if(got!=size)break;
   v.p_data=data[slot];
   if(async){
    NDIlib_send_send_video_async_v2(tx,&v);
    slot^=1;
   }else NDIlib_send_send_video_v2(tx,&v);
  }
  if(async)NDIlib_send_send_video_async_v2(tx,NULL);

  NDIlib_send_destroy(tx);
  NDIlib_destroy();
  return failed?8:0;
 }
#ifdef RW_TEST
 if(argc==2 && group){
  NDIlib_send_create_t config={.p_ndi_name="REWIND TEST",.p_groups=group,.clock_video=true};
  NDIlib_send_instance_t tx=NDIlib_send_create(&config);
  if(!tx)return 6;
  static unsigned int data[720][1280];
  NDIlib_video_frame_v2_t v={.xres=1280,.yres=720,.FourCC=NDIlib_FourCC_video_type_BGRX,.frame_rate_N=30,.frame_rate_D=1,.frame_format_type=NDIlib_frame_format_type_progressive,.timecode=NDIlib_send_timecode_synthesize,.p_data=(uint8_t*)data,.line_stride_in_bytes=5120};
  for(int i=0;i<600;i++){
   for(int y=0;y<720;y++)for(int x=0;x<1280;x++)data[y][x]=0xff000000|(((x+i*5)%1280<640)?0xff0000:0xff00);
   NDIlib_send_send_video_v2(tx,&v);
  }
  NDIlib_send_destroy(tx);return 0;
 }
#endif
 NDIlib_find_create_t opts={.show_local_sources=true,.p_groups=group};
 NDIlib_find_instance_t finder=NDIlib_find_create_v2(&opts);
 if(!finder)return 3;
 usleep(1800000);
 uint32_t count=0;
 const NDIlib_source_t *sources=NDIlib_find_get_current_sources(finder,&count);
 NDIlib_recv_instance_t rx=NULL;
 for(uint32_t i=0;i<count;i++){
  const char *name=sources[i].p_ndi_name;
  if(!name||strlen(name)>512||strpbrk(name,"\r\n"))continue;
  if(argc==1)puts(name);
  else if(argc==4&&!strcmp(argv[1],name)){
   NDIlib_recv_create_v3_t config={.source_to_connect_to=sources[i],.color_format=NDIlib_recv_color_format_BGRX_BGRA,.bandwidth=NDIlib_recv_bandwidth_highest,.allow_video_fields=false};
   rx=NDIlib_recv_create_v3(&config);break;
  }
 }
 NDIlib_find_destroy(finder);
 if(!rx)return argc==1?0:4;
 int w=0,h=0;
 if(sscanf(argv[2],"%dx%d",&w,&h)!=2)return 5;
 double rate=atof(argv[3]);if(strchr(argv[3],'/'))rate/=1001.;
 for(;;){
  NDIlib_video_frame_v2_t f={0};
  if(NDIlib_recv_capture_v3(rx,&f,NULL,NULL,500)!=NDIlib_frame_type_video)continue;
  if(!f.p_data || f.xres!=w || f.yres!=h || f.line_stride_in_bytes<w*4 || f.frame_rate_D<=0 || fabs((double)f.frame_rate_N/f.frame_rate_D-rate)>.01 ||
     (f.FourCC!=NDIlib_FourCC_video_type_BGRX && f.FourCC!=NDIlib_FourCC_video_type_BGRA) || f.frame_format_type!=NDIlib_frame_format_type_progressive){
   NDIlib_recv_free_video_v2(rx,&f);break;
  }
  for(int y=0;y<h;y++)if(fwrite(f.p_data+(size_t)y*f.line_stride_in_bytes,4,w,stdout)!=w)return 7;
  NDIlib_recv_free_video_v2(rx,&f);
 }
 NDIlib_recv_destroy(rx);NDIlib_destroy();return 5;
}
