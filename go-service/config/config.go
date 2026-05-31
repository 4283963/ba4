package config

import (
	"os"
	"path/filepath"
)

type Config struct {
	ServerPort      string
	UploadDir       string
	ResultDir       string
	PythonNotifyURL string
	GoCallbackURL   string
	MaxUploadSize   int64
	TaskQueueSize   int
}

var AppConfig *Config

func Load() {
	baseDir, _ := filepath.Abs("..")

	AppConfig = &Config{
		ServerPort:      getEnv("SERVER_PORT", "8080"),
		UploadDir:       getEnv("UPLOAD_DIR", filepath.Join(baseDir, "shared", "uploads")),
		ResultDir:       getEnv("RESULT_DIR", filepath.Join(baseDir, "shared", "results")),
		PythonNotifyURL: getEnv("PYTHON_NOTIFY_URL", "http://localhost:8081/task"),
		GoCallbackURL:   getEnv("GO_CALLBACK_URL", "http://localhost:8080/api/task/callback"),
		MaxUploadSize:   1024 * 1024 * 1024,
		TaskQueueSize:   100,
	}
}

func getEnv(key, defaultValue string) string {
	if value, exists := os.LookupEnv(key); exists {
		return value
	}
	return defaultValue
}
