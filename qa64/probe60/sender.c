#include "ring.h"
int create60(void){Ring *p=open60(1);if(!p)return -1;munmap(p,sizeof(Ring));return 0;}
void remove60(void){if(channel())shm_unlink(channel());}
static Ring *ring;
static uint64_t next;
void *prepare60(void){
 if(!ring)ring=open60(0);
 if(!ring)return NULL;
 next=atomic_load(&ring->head)+1;
 Slot *s=&ring->slots[next%N];
 uint64_t v=atomic_load(&s->ticket);
 if(v==UINT64_MAX || !atomic_compare_exchange_strong(&s->ticket,&v,0))return NULL;
 return s->pixels;
}
void publish60(void){
 Slot *s=&ring->slots[next%N];s->when=now60();
 atomic_store(&s->ticket,next);atomic_store(&ring->head,next);
}
