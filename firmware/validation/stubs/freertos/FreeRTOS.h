#pragma once
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <pthread.h>
#include <semaphore.h>
#define configASSERT(x) assert(x)
#define portMAX_DELAY -1
#define pdTRUE 1
#define pdPASS 1
#define uxTaskPriorityGet(x) 5
typedef sem_t *SemaphoreHandle_t;
typedef pthread_t TaskHandle_t;
typedef struct Queue *QueueHandle_t;
