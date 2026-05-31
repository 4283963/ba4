package queue

import (
	"context"
	"log"
	"sync"
	"track-analysis/callback"
	"track-analysis/models"
)

type TaskQueue struct {
	tasks     chan *models.Task
	store     *models.TaskStore
	notifier  *callback.PythonNotifier
	wg        sync.WaitGroup
	ctx       context.Context
	cancel    context.CancelFunc
	workers   int
}

func New(store *models.TaskStore, notifier *callback.PythonNotifier, size int, workers int) *TaskQueue {
	ctx, cancel := context.WithCancel(context.Background())
	return &TaskQueue{
		tasks:    make(chan *models.Task, size),
		store:    store,
		notifier: notifier,
		ctx:      ctx,
		cancel:   cancel,
		workers:  workers,
	}
}

func (q *TaskQueue) Enqueue(task *models.Task) {
	task.Status = models.StatusQueued
	q.store.Add(task)
	q.tasks <- task
	log.Printf("Task %s enqueued for file: %s", task.ID, task.Filename)
}

func (q *TaskQueue) Start() {
	for i := 0; i < q.workers; i++ {
		q.wg.Add(1)
		go q.worker(i + 1)
	}
	log.Printf("Task queue started with %d workers", q.workers)
}

func (q *TaskQueue) Stop() {
	q.cancel()
	close(q.tasks)
	q.wg.Wait()
	log.Println("Task queue stopped")
}

func (q *TaskQueue) worker(id int) {
	defer q.wg.Done()
	log.Printf("Worker %d started", id)

	for {
		select {
		case <-q.ctx.Done():
			log.Printf("Worker %d stopping", id)
			return
		case task, ok := <-q.tasks:
			if !ok {
				log.Printf("Worker %d: channel closed", id)
				return
			}
			q.processTask(task)
		}
	}
}

func (q *TaskQueue) processTask(task *models.Task) {
	log.Printf("Processing task %s", task.ID)
	q.store.Update(task.ID, models.StatusProcessing, "Notifying Python analyzer")

	if err := q.notifier.Notify(task); err != nil {
		log.Printf("Failed to notify Python for task %s: %v", task.ID, err)
		q.store.Update(task.ID, models.StatusFailed, "Failed to notify analyzer: "+err.Error())
		return
	}

	log.Printf("Task %s: notification sent to Python analyzer", task.ID)
}
