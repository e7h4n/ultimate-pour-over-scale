// SPDX-License-Identifier: Apache-2.0
// Linux model of the two rendering tasks and the queues used by the scale.
#include <string.h>
#include "freertos/queue.h"
#include "freertos/task.h"
#include "freertos/semphr.h"

sem_t jobs;

struct Queue {
    pthread_mutex_t lock;
    sem_t items, slots;
    unsigned size, n, head, tail;
    char data[];
};

QueueHandle_t xQueueCreate(unsigned n, unsigned size)
{
    struct Queue *q = calloc(1, sizeof(*q) + (size_t)n * size);
    if (!q) return NULL;
    q->size = size;
    q->n = n;
    pthread_mutex_init(&q->lock, NULL);
    sem_init(&q->slots, 0, n);
    sem_init(&q->items, 0, 0);
    return q;
}

int xQueueSend(QueueHandle_t q, const void *v, int wait)
{
    if (wait ? sem_wait(&q->slots) : sem_trywait(&q->slots)) return 0;
    pthread_mutex_lock(&q->lock);
    memcpy(q->data + (q->tail++ % q->n) * q->size, v, q->size);
    pthread_mutex_unlock(&q->lock);
    sem_post(&q->items);
    return 1;
}

int xQueueReceive(QueueHandle_t q, void *v, int wait)
{
    if (wait ? sem_wait(&q->items) : sem_trywait(&q->items)) return 0;
    pthread_mutex_lock(&q->lock);
    memcpy(v, q->data + (q->head++ % q->n) * q->size, q->size);
    pthread_mutex_unlock(&q->lock);
    sem_post(&q->slots);
    return 1;
}

SemaphoreHandle_t xSemaphoreCreateBinary(void)
{
    static sem_t sem;
    return sem_init(&sem, 0, 0) == 0 ? &sem : NULL;
}

typedef struct {
    void (*fn)(void *);
    void *arg;
} task_t;

static void *launch(void *arg)
{
    const task_t task = *(task_t *)arg;
    free(arg);
    task.fn(task.arg);
    return NULL;
}

int xTaskCreatePinnedToCore(void (*fn)(void *), const char *name, unsigned size,
                            void *arg, unsigned prio, TaskHandle_t *out, int core)
{
    (void)name;
    (void)size;
    (void)prio;
    // The control task runs on the host main thread.
    if (core == 0) {
        if (out) *out = pthread_self();
        fn(arg);
        return pdPASS;
    }
    pthread_t thread;
    task_t *task = malloc(sizeof(*task));
    if (!task) return 0;
    *task = (task_t){fn, arg};
    if (pthread_create(&thread, NULL, launch, task)) {
        free(task);
        return 0;
    }
    if (out) *out = thread;
    return pdPASS;
}
