package models

import (
	"sync"
	"time"
)

type TaskStatus string

const (
	StatusPending    TaskStatus = "pending"
	StatusQueued     TaskStatus = "queued"
	StatusProcessing TaskStatus = "processing"
	StatusCompleted  TaskStatus = "completed"
	StatusFailed     TaskStatus = "failed"
)

type Task struct {
	ID         string     `json:"id"`
	Filename   string     `json:"filename"`
	Filepath   string     `json:"filepath"`
	FileSize   int64      `json:"file_size"`
	Status     TaskStatus `json:"status"`
	Message    string     `json:"message,omitempty"`
	CreatedAt  time.Time  `json:"created_at"`
	StartedAt  *time.Time `json:"started_at,omitempty"`
	FinishedAt *time.Time `json:"finished_at,omitempty"`
	Result     *Result    `json:"result,omitempty"`
}

type Result struct {
	TaskID           string      `json:"task_id"`
	TotalPoints      int         `json:"total_points"`
	Mean             float64     `json:"mean"`
	Variance         float64     `json:"variance"`
	StdDev           float64     `json:"std_dev"`
	MaxValue         float64     `json:"max_value"`
	MinValue         float64     `json:"min_value"`
	DominantPeriod   float64     `json:"dominant_period_meters"`
	MaxBumpPoints    []BumpPoint `json:"max_bump_points"`
	AnalysisTimeSec  float64     `json:"analysis_time_seconds"`
	ResultFile       string      `json:"result_file"`
}

type BumpPoint struct {
	PositionMeters    float64 `json:"position_meters"`
	AmplitudeMM       float64 `json:"amplitude_mm"`
	Severity          string  `json:"severity"`
	DefectType        string  `json:"defect_type"`
	UrgencyLevel      string  `json:"urgency_level"`
	RepairSuggestion  string  `json:"repair_suggestion"`
}

type TaskStore struct {
	tasks map[string]*Task
	mu    sync.RWMutex
}

func NewTaskStore() *TaskStore {
	return &TaskStore{
		tasks: make(map[string]*Task),
	}
}

func (s *TaskStore) Add(task *Task) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.tasks[task.ID] = task
}

func (s *TaskStore) Get(id string) (*Task, bool) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	task, exists := s.tasks[id]
	return task, exists
}

func (s *TaskStore) Update(id string, status TaskStatus, message string) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if task, exists := s.tasks[id]; exists {
		task.Status = status
		task.Message = message
		now := time.Now()
		if status == StatusProcessing {
			task.StartedAt = &now
		} else if status == StatusCompleted || status == StatusFailed {
			task.FinishedAt = &now
		}
	}
}

func (s *TaskStore) UpdateWithResult(id string, result *Result) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if task, exists := s.tasks[id]; exists {
		task.Result = result
		task.Status = StatusCompleted
		now := time.Now()
		task.FinishedAt = &now
	}
}

func (s *TaskStore) List() []*Task {
	s.mu.RLock()
	defer s.mu.RUnlock()
	list := make([]*Task, 0, len(s.tasks))
	for _, task := range s.tasks {
		list = append(list, task)
	}
	return list
}
