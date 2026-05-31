package handler

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"time"
	"track-analysis/models"
	"track-analysis/queue"
	"track-analysis/storage"

	"github.com/gin-gonic/gin"
	"github.com/google/uuid"
)

type Handler struct {
	store   *models.TaskStore
	queue   *queue.TaskQueue
	storage *storage.FileStorage
}

func New(store *models.TaskStore, q *queue.TaskQueue, s *storage.FileStorage) *Handler {
	return &Handler{
		store:   store,
		queue:   q,
		storage: s,
	}
}

type UploadResponse struct {
	TaskID string `json:"task_id"`
	Status string `json:"status"`
}

func (h *Handler) UploadFile(c *gin.Context) {
	file, err := c.FormFile("file")
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "No file uploaded: " + err.Error()})
		return
	}

	taskID := uuid.New().String()

	filepath, fileSize, err := h.storage.SaveUploadedFile(file, taskID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "Failed to save file: " + err.Error()})
		return
	}

	task := &models.Task{
		ID:        taskID,
		Filename:  file.Filename,
		Filepath:  filepath,
		FileSize:  fileSize,
		Status:    models.StatusPending,
		CreatedAt: time.Now(),
	}

	h.queue.Enqueue(task)

	c.JSON(http.StatusAccepted, UploadResponse{
		TaskID: taskID,
		Status: string(models.StatusQueued),
	})
}

func (h *Handler) GetTaskStatus(c *gin.Context) {
	taskID := c.Param("id")
	task, exists := h.store.Get(taskID)
	if !exists {
		c.JSON(http.StatusNotFound, gin.H{"error": "Task not found"})
		return
	}
	c.JSON(http.StatusOK, task)
}

func (h *Handler) ListTasks(c *gin.Context) {
	tasks := h.store.List()
	c.JSON(http.StatusOK, tasks)
}

func (h *Handler) TaskCallback(c *gin.Context) {
	var result models.Result
	if err := c.ShouldBindJSON(&result); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "Invalid result data: " + err.Error()})
		return
	}

	task, exists := h.store.Get(result.TaskID)
	if !exists {
		c.JSON(http.StatusNotFound, gin.H{"error": "Task not found"})
		return
	}

	result.ResultFile = h.storage.GetResultPath(result.TaskID)
	resultFile, err := os.Create(result.ResultFile)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "Failed to save result: " + err.Error()})
		return
	}
	defer resultFile.Close()

	jsonData, _ := json.MarshalIndent(result, "", "  ")
	resultFile.Write(jsonData)

	h.writeAnalysisReport(task, &result)

	h.store.UpdateWithResult(result.TaskID, &result)

	c.JSON(http.StatusOK, gin.H{"status": "success", "message": "Result recorded"})
}

func (h *Handler) writeAnalysisReport(task *models.Task, result *models.Result) {
	analysisPath := h.storage.GetAnalysisPath(task.ID)
	file, err := os.Create(analysisPath)
	if err != nil {
		return
	}
	defer file.Close()

	file.WriteString("==================================================\n")
	file.WriteString("高铁轨道几何状态不平顺度分析报告\n")
	file.WriteString("==================================================\n\n")
	file.WriteString("任务ID: " + task.ID + "\n")
	file.WriteString("文件名: " + task.Filename + "\n")
	file.WriteString("文件大小: " + formatFileSize(task.FileSize) + "\n")
	file.WriteString("创建时间: " + task.CreatedAt.Format("2006-01-02 15:04:05") + "\n")
	file.WriteString("分析耗时: " + formatDuration(result.AnalysisTimeSec) + "\n\n")

	file.WriteString("--------------------------------------------------\n")
	file.WriteString("统计结果\n")
	file.WriteString("--------------------------------------------------\n")
	file.WriteString("数据点数: " + formatInt(result.TotalPoints) + "\n")
	file.WriteString("平均值: " + formatFloat(result.Mean) + " mm\n")
	file.WriteString("方差: " + formatFloat(result.Variance) + " mm²\n")
	file.WriteString("标准差: " + formatFloat(result.StdDev) + " mm\n")
	file.WriteString("最大值: " + formatFloat(result.MaxValue) + " mm\n")
	file.WriteString("最小值: " + formatFloat(result.MinValue) + " mm\n")
	file.WriteString("主周期: " + formatFloat(result.DominantPeriod) + " 米\n\n")

	sinkCount := 0
	wearCount := 0
	level1Count := 0
	level2Count := 0
	level3Count := 0
	for _, bump := range result.MaxBumpPoints {
		if bump.DefectType == "轨道下沉" {
			sinkCount++
		} else if bump.DefectType == "钢轨磨损" {
			wearCount++
		}
		if bump.UrgencyLevel == "一级" {
			level1Count++
		} else if bump.UrgencyLevel == "二级" {
			level2Count++
		} else if bump.UrgencyLevel == "三级" {
			level3Count++
		}
	}

	file.WriteString("--------------------------------------------------\n")
	file.WriteString("缺陷统计摘要\n")
	file.WriteString("--------------------------------------------------\n")
	file.WriteString("缺陷类型统计:\n")
	file.WriteString("  轨道下沉: " + formatInt(sinkCount) + " 处 (需要捣固机)\n")
	file.WriteString("  钢轨磨损: " + formatInt(wearCount) + " 处 (需要打磨机)\n")
	file.WriteString("紧急程度统计:\n")
	file.WriteString("  一级 (立即处理): " + formatInt(level1Count) + " 处\n")
	file.WriteString("  二级 (计划内处理): " + formatInt(level2Count) + " 处\n")
	file.WriteString("  三级 (例行维护): " + formatInt(level3Count) + " 处\n\n")

	file.WriteString("--------------------------------------------------\n")
	file.WriteString("严重颠簸点详情 (Top " + formatInt(len(result.MaxBumpPoints)) + ")\n")
	file.WriteString("--------------------------------------------------\n")
	file.WriteString("位置(米)    振幅(mm)    缺陷类型    紧急程度    修补建议\n")
	for _, bump := range result.MaxBumpPoints {
		defectType := bump.DefectType
		if defectType == "" {
			defectType = "未分类"
		}
		urgency := bump.UrgencyLevel
		if urgency == "" {
			urgency = "-"
		}
		suggestion := bump.RepairSuggestion
		if suggestion == "" {
			suggestion = "-"
		}
		file.WriteString(formatFloat(bump.PositionMeters) + "    " +
			formatFloat(bump.AmplitudeMM) + "    " +
			defectType + "    " +
			urgency + "    " +
			suggestion + "\n")
	}
	file.WriteString("\n==================================================\n")
}

func (h *Handler) DownloadResult(c *gin.Context) {
	taskID := c.Param("id")
	resultPath := h.storage.GetResultPath(taskID)

	if _, err := os.Stat(resultPath); os.IsNotExist(err) {
		c.JSON(http.StatusNotFound, gin.H{"error": "Result not found"})
		return
	}

	c.FileAttachment(resultPath, filepath.Base(resultPath))
}

func (h *Handler) DownloadAnalysis(c *gin.Context) {
	taskID := c.Param("id")
	analysisPath := h.storage.GetAnalysisPath(taskID)

	if _, err := os.Stat(analysisPath); os.IsNotExist(err) {
		c.JSON(http.StatusNotFound, gin.H{"error": "Analysis report not found"})
		return
	}

	c.FileAttachment(analysisPath, filepath.Base(analysisPath))
}

func (h *Handler) HealthCheck(c *gin.Context) {
	c.JSON(http.StatusOK, gin.H{
		"status":  "ok",
		"service": "track-analysis-go",
		"time":    time.Now().Format(time.RFC3339),
	})
}

func (h *Handler) StreamResult(c *gin.Context) {
	taskID := c.Param("id")
	resultPath := h.storage.GetResultPath(taskID)

	file, err := os.Open(resultPath)
	if err != nil {
		c.JSON(http.StatusNotFound, gin.H{"error": "Result not found"})
		return
	}
	defer file.Close()

	c.Header("Content-Type", "application/json")
	io.Copy(c.Writer, file)
}

func formatFloat(f float64) string {
	if f < 10 {
		return fmt.Sprintf("%.4f", f)
	}
	return fmt.Sprintf("%.2f", f)
}

func formatInt(n int) string {
	return fmt.Sprintf("%d", n)
}

func formatFileSize(size int64) string {
	if size < 1024 {
		return fmt.Sprintf("%d B", size)
	} else if size < 1024*1024 {
		return fmt.Sprintf("%.2f KB", float64(size)/1024)
	} else if size < 1024*1024*1024 {
		return fmt.Sprintf("%.2f MB", float64(size)/(1024*1024))
	}
	return fmt.Sprintf("%.2f GB", float64(size)/(1024*1024*1024))
}

func formatDuration(sec float64) string {
	if sec < 60 {
		return fmt.Sprintf("%.2f 秒", sec)
	}
	return fmt.Sprintf("%.2f 分钟", sec/60)
}
