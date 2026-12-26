package main

import (
	"crypto/rand"
	"encoding/hex"
	"os"
	"path/filepath"
	"regexp"
	"runtime"
	"strconv"
	"testing"
	"time"
)

func TestSystemNotification(t *testing.T) {
	if os.Getenv("WTA_NATIVE_TEST") != "1" {
		t.Skip("requires a desktop session")
	}
	root = t.TempDir()
	cfg = Config{App: "wta-ci-notification", Name: "WebToApp Test", Version: 1}
	executable, _ = os.Executable()
	if err := registerApp(); err != nil {
		t.Fatal(err)
	}
	if err := notify(Message{ID: 1, Title: "Test", Body: "Native notification"}); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(filepath.Dir(executable)); err != nil {
		t.Fatal(err)
	}
}

func TestDeploymentBackgroundDelivery(t *testing.T) {
	app := os.Getenv("WTA_PILOT_APP")
	if app == "" {
		t.Skip("production smoke test requires an operator-owned test app")
	}
	if !regexp.MustCompile("^([a-f0-9]{8}|[a-f0-9]{16})$").MatchString(app) {
		t.Fatal("invalid app ID")
	}
	ver, err := strconv.Atoi(os.Getenv("WTA_PILOT_VERSION"))
	if err != nil || ver < 1 {
		t.Fatal("invalid build version")
	}
	root = t.TempDir()
	cfg = Config{App: app, Name: "WebToApp Cloud QA", Origin: "https://shiaho.sbs", Version: ver}
	executable, _ = os.Executable()
	key := make([]byte, 32)
	if _, err := rand.Read(key); err != nil {
		t.Fatal(err)
	}
	token = hex.EncodeToString(key)
	if err := registerApp(); err != nil {
		t.Fatal(err)
	}
	state := map[string]any{"platform": runtime.GOOS, "version": ver}
	if err := call("check-in", state, nil); err != nil {
		t.Fatal(err)
	}
	if err := call("subscription", map[string]bool{"enabled": true}, nil); err != nil {
		t.Fatal(err)
	}
	defer call("subscription", map[string]bool{"enabled": false}, nil)
	if err := save(filepath.Join(root, "notifications"), []byte(executable), 0600); err != nil {
		t.Fatal(err)
	}
	var sent struct{ Queued int }
	if err := call("test-notification", struct{}{}, &sent); err != nil {
		t.Fatal(err)
	}
	go listen()
	defer os.Remove(filepath.Join(root, "notifications"))
	for stop := time.Now().Add(120 * time.Second); time.Now().Before(stop); {
		var result struct {
			Messages []struct {
				ID        int
				Displayed bool
			}
		}
		if err := call("check-in", state, &result); err != nil {
			t.Fatal(err)
		}
		for _, m := range result.Messages {
			if m.ID == sent.Queued && m.Displayed {
				return
			}
		}
		time.Sleep(2 * time.Second)
	}
	t.Fatal("production notification was not acknowledged by the native client")
}
