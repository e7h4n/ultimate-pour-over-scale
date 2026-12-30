#include "FreeRTOS.h"
QueueHandle_t xQueueCreate(unsigned n,unsigned size);
int xQueueReceive(QueueHandle_t q,void *v,int wait);
int xQueueSend(QueueHandle_t q,const void *v,int wait);
unsigned uxQueueSpacesAvailable(QueueHandle_t q);
void vQueueDelete(QueueHandle_t q);
