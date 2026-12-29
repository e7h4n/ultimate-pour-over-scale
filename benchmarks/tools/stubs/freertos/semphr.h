#include "FreeRTOS.h"
SemaphoreHandle_t xSemaphoreCreateBinary(void);
#define xSemaphoreTake(q,w) sem_wait(q)
#define xSemaphoreGive(q) sem_post(q)
