package callback

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"time"
	"track-analysis/models"
)

type PythonNotifier struct {
	notifyURL string
	client    *http.Client
}

func NewPythonNotifier(notifyURL string) *PythonNotifier {
	return &PythonNotifier{
		notifyURL: notifyURL,
		client: &http.Client{
			Timeout: 30 * time.Second,
		},
	}
}

type TaskNotification struct {
	TaskID   string `json:"task_id"`
	Filename string `json:"filename"`
	Filepath string `json:"filepath"`
	FileSize int64  `json:"file_size"`
	Callback string `json:"callback_url"`
}

func (n *PythonNotifier) Notify(task *models.Task) error {
	notification := TaskNotification{
		TaskID:   task.ID,
		Filename: task.Filename,
		Filepath: task.Filepath,
		FileSize: task.FileSize,
	}

	body, err := json.Marshal(notification)
	if err != nil {
		return fmt.Errorf("failed to marshal notification: %w", err)
	}

	req, err := http.NewRequest("POST", n.notifyURL, bytes.NewBuffer(body))
	if err != nil {
		return fmt.Errorf("failed to create request: %w", err)
	}
	req.Header.Set("Content-Type", "application/json")

	resp, err := n.client.Do(req)
	if err != nil {
		return fmt.Errorf("failed to send notification: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK && resp.StatusCode != http.StatusAccepted {
		return fmt.Errorf("python service returned status: %d", resp.StatusCode)
	}

	return nil
}
