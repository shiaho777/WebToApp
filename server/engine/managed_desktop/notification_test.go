package main

import (
	"os"
	"path/filepath"
	"testing"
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
