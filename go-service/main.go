package main

import (
	"context"
	"log"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"
	"track-analysis/callback"
	"track-analysis/config"
	"track-analysis/handler"
	"track-analysis/models"
	"track-analysis/queue"
	"track-analysis/storage"

	"github.com/gin-gonic/gin"
)

func main() {
	config.Load()

	store := models.NewTaskStore()

	fileStorage, err := storage.New(config.AppConfig.UploadDir, config.AppConfig.ResultDir)
	if err != nil {
		log.Fatalf("Failed to initialize storage: %v", err)
	}

	notifier := callback.NewPythonNotifier(config.AppConfig.PythonNotifyURL)

	taskQueue := queue.New(store, notifier, config.AppConfig.TaskQueueSize, 3)
	taskQueue.Start()
	defer taskQueue.Stop()

	h := handler.New(store, taskQueue, fileStorage)

	r := gin.Default()

	r.Use(func(c *gin.Context) {
		c.Writer.Header().Set("Access-Control-Allow-Origin", "*")
		c.Writer.Header().Set("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
		c.Writer.Header().Set("Access-Control-Allow-Headers", "Content-Type, Authorization")
		if c.Request.Method == "OPTIONS" {
			c.AbortWithStatus(204)
			return
		}
		c.Next()
	})

	api := r.Group("/api")
	{
		api.POST("/upload", h.UploadFile)
		api.GET("/task/:id", h.GetTaskStatus)
		api.GET("/tasks", h.ListTasks)
		api.POST("/task/callback", h.TaskCallback)
		api.GET("/task/:id/result", h.DownloadResult)
		api.GET("/task/:id/analysis", h.DownloadAnalysis)
		api.GET("/task/:id/stream", h.StreamResult)
		api.GET("/health", h.HealthCheck)
	}

	srv := &http.Server{
		Addr:    ":" + config.AppConfig.ServerPort,
		Handler: r,
	}

	go func() {
		log.Printf("Go server starting on port %s...", config.AppConfig.ServerPort)
		log.Printf("Upload directory: %s", config.AppConfig.UploadDir)
		log.Printf("Result directory: %s", config.AppConfig.ResultDir)
		log.Printf("Python notifier URL: %s", config.AppConfig.PythonNotifyURL)
		if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			log.Fatalf("Failed to start server: %v", err)
		}
	}()

	quit := make(chan os.Signal, 1)
	signal.Notify(quit, syscall.SIGINT, syscall.SIGTERM)
	<-quit
	log.Println("Shutting down server...")

	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	if err := srv.Shutdown(ctx); err != nil {
		log.Fatalf("Server forced to shutdown: %v", err)
	}

	log.Println("Server exited properly")
}
