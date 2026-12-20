#include <unistd.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <time.h>
#include <string.h>
#define BYTES (1920*1080*4)
#define N 4
typedef struct { _Atomic uint64_t ticket; uint64_t when; unsigned char pixels[BYTES]; } Slot;
typedef struct { _Atomic uint64_t head; Slot slots[N]; } Ring;
static uint64_t now60(void){return clock_gettime_nsec_np(CLOCK_MONOTONIC);}
static const char *channel(void){
 const char *n=getenv("RW_CHANNEL");
 return n && n[0]=='/' && !strncmp(n,"/rw60-",6) && strlen(n)<30 && !strchr(n+1,'/') ? n:NULL;
}
static Ring *open60(int create){
 const char *n=channel(); if(!n)return NULL;
 int fd=shm_open(n,O_RDWR|(create?(O_CREAT|O_EXCL):0),0600);
 if(fd<0)return NULL;
 struct stat st; Ring *p=MAP_FAILED;
 if((!create||!ftruncate(fd,sizeof(Ring)))&&!fstat(fd,&st)&&st.st_uid==geteuid()&&!(st.st_mode&077)&&st.st_size>=sizeof(Ring)&&st.st_size<sizeof(Ring)+getpagesize())
  p=mmap(NULL,sizeof(Ring),PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);
 close(fd); if(p==MAP_FAILED){if(create)shm_unlink(n);return NULL;} return p;
}
