#pragma once
#include "FreeRTOS.h"
extern sem_t jobs;
#define ulTaskNotifyTake(x,y) sem_wait(&jobs)
#define xTaskNotifyGive(t) sem_post(&jobs)
#ifdef POWER_TEST
#define pdMS_TO_TICKS(ms) (ms)
void vTaskDelay(unsigned ticks);
void vTaskDelete(void *task);
#else
#define vTaskDelete(t) abort()
#endif
int xTaskCreatePinnedToCore(void (*f)(void *),const char *name,unsigned size,void *arg,unsigned prio,TaskHandle_t *out,int core);
#define xTaskCreate(f,n,b,a,p,t) xTaskCreatePinnedToCore(f,n,b,a,p,t,1)
