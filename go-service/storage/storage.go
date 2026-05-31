package storage

import (
	"errors"
	"fmt"
	"io"
	"mime/multipart"
	"os"
	"path/filepath"
	"strings"
)

type FileStorage struct {
	uploadDir string
	resultDir string
}

func New(uploadDir, resultDir string) (*FileStorage, error) {
	if err := os.MkdirAll(uploadDir, 0755); err != nil {
		return nil, fmt.Errorf("failed to create upload dir: %w", err)
	}
	if err := os.MkdirAll(resultDir, 0755); err != nil {
		return nil, fmt.Errorf("failed to create result dir: %w", err)
	}
	return &FileStorage{
		uploadDir: uploadDir,
		resultDir: resultDir,
	}, nil
}

func (s *FileStorage) SaveUploadedFile(file *multipart.FileHeader, taskID string) (string, int64, error) {
	ext := filepath.Ext(file.Filename)
	if ext != ".txt" && ext != ".dat" {
		return "", 0, errors.New("only .txt and .dat files are supported")
	}

	safeFilename := fmt.Sprintf("%s_%s", taskID, sanitizeFilename(file.Filename))
	filepath := filepath.Join(s.uploadDir, safeFilename)

	src, err := file.Open()
	if err != nil {
		return "", 0, fmt.Errorf("failed to open uploaded file: %w", err)
	}
	defer src.Close()

	dst, err := os.Create(filepath)
	if err != nil {
		return "", 0, fmt.Errorf("failed to create destination file: %w", err)
	}
	defer dst.Close()

	size, err := io.Copy(dst, src)
	if err != nil {
		return "", 0, fmt.Errorf("failed to save file: %w", err)
	}

	return filepath, size, nil
}

func (s *FileStorage) FileExists(filepath string) bool {
	_, err := os.Stat(filepath)
	return err == nil
}

func (s *FileStorage) GetResultPath(taskID string) string {
	return filepath.Join(s.resultDir, fmt.Sprintf("%s_result.json", taskID))
}

func (s *FileStorage) GetAnalysisPath(taskID string) string {
	return filepath.Join(s.resultDir, fmt.Sprintf("%s_analysis.txt", taskID))
}

func sanitizeFilename(filename string) string {
	name := strings.TrimSuffix(filename, filepath.Ext(filename))
	name = strings.ReplaceAll(name, " ", "_")
	name = strings.ReplaceAll(name, "/", "_")
	name = strings.ReplaceAll(name, "\\", "_")
	return name + filepath.Ext(filename)
}
