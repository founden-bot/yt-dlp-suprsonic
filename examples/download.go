// Download a YouTube video in Go, with the standard library:
//
//	go run download.go "https://www.youtube.com/watch?v=jNQXAC9IVRw" 1080 mp4
package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"time"
)

type file struct {
	Status      string  `json:"status"`
	JobID       string  `json:"job_id"`
	RetryAfter  float64 `json:"retry_after_seconds"`
	DownloadURL string  `json:"download_url"`
	Filename    string  `json:"filename"`
	Quality     string  `json:"quality"`
}

func call(body map[string]string) (*file, error) {
	sent, _ := json.Marshal(body)
	request, err := http.NewRequest("POST", "https://suprsonic.ai/v1/video/download", bytes.NewReader(sent))
	if err != nil {
		return nil, err
	}
	request.Header.Set("Authorization", "Bearer "+os.Getenv("SUPRSONIC_API_KEY"))
	request.Header.Set("Content-Type", "application/json")
	response, err := (&http.Client{Timeout: 3 * time.Minute}).Do(request)
	if err != nil {
		return nil, err
	}
	defer response.Body.Close()
	var answer struct {
		Success bool
		Data    *file
		Error   struct{ Message string }
	}
	if err := json.NewDecoder(response.Body).Decode(&answer); err != nil {
		return nil, fmt.Errorf("HTTP %d: %w", response.StatusCode, err)
	}
	if !answer.Success {
		return nil, errors.New(answer.Error.Message)
	}
	return answer.Data, nil
}

func download(url, quality, format string) (*file, error) {
	found, err := call(map[string]string{"url": url, "quality": quality, "format": format})
	for err == nil && found.Status == "processing" { // a long video: asking again is free
		time.Sleep(time.Duration(found.RetryAfter * float64(time.Second)))
		found, err = call(map[string]string{"job_id": found.JobID})
	}
	if err != nil {
		return nil, err
	}
	response, err := http.Get(found.DownloadURL)
	if err != nil {
		return nil, err
	}
	defer response.Body.Close()
	if response.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("the file answered HTTP %d", response.StatusCode)
	}
	saved, err := os.Create(found.Filename)
	if err != nil {
		return nil, err
	}
	defer saved.Close()
	_, err = io.Copy(saved, response.Body)
	return found, err
}

func main() {
	asked := append(os.Args[1:], "", "", "")
	quality, format := "720", "mp4"
	if asked[1] != "" {
		quality = asked[1]
	}
	if asked[2] != "" {
		format = asked[2]
	}
	found, err := download(asked[0], quality, format)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(found.Filename, found.Quality)
}
