package main

import (
	"bytes"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"runtime"
	"strconv"
	"strings"
	"time"
)

type Config struct {
	App, Name, Origin string
	Version           int
}
type Message struct {
	ID          int
	Title, Body string
}
type Batch struct {
	Messages []Message
	Enabled  bool
}

var cfg Config
var root, executable, token string
var network = &http.Client{Timeout: 60 * time.Second, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}

func save(path string, data []byte, mode os.FileMode) error {
	tmp, err := os.CreateTemp(filepath.Dir(path), ".install-")
	if err != nil {
		return err
	}
	defer os.Remove(tmp.Name())
	if _, err = tmp.Write(data); err == nil {
		err = tmp.Chmod(mode)
	}
	closeErr := tmp.Close()
	if err != nil {
		return err
	}
	if closeErr != nil {
		return closeErr
	}
	return os.Rename(tmp.Name(), path)
}

func setup() error {
	src, err := os.Executable()
	if err != nil {
		return err
	}
	data, err := os.ReadFile(filepath.Join(filepath.Dir(src), "app.json"))
	if err != nil {
		return err
	}
	if err = json.Unmarshal(data, &cfg); err != nil {
		return err
	}
	origin, err := url.Parse(cfg.Origin)
	if err != nil || origin.Scheme != "https" || origin.Host == "" || origin.User != nil || !regexp.MustCompile("^[a-zA-Z0-9_-]{4,64}$").MatchString(cfg.App) || cfg.Version < 1 {
		return errors.New("invalid application configuration")
	}
	home, err := os.UserConfigDir()
	if err != nil {
		return err
	}
	root = filepath.Join(home, "WebToApp", cfg.App)
	dir := filepath.Join(root, strconv.Itoa(cfg.Version))
	if err = os.MkdirAll(dir, 0700); err != nil {
		return err
	}
	executable = filepath.Join(dir, filepath.Base(src))
	if executable != src {
		if _, err := os.Stat(executable); errors.Is(err, os.ErrNotExist) {
			binary, err := os.ReadFile(src)
			if err != nil {
				return err
			}
			if err = save(executable, binary, 0700); err != nil {
				return err
			}
		}
		if err = save(filepath.Join(dir, "app.json"), data, 0600); err != nil {
			return err
		}
		if icon, err := os.ReadFile(filepath.Join(filepath.Dir(src), "icon.png")); err == nil {
			if err = save(filepath.Join(root, "icon.png"), icon, 0600); err != nil {
				return err
			}
		}
	}
	key := filepath.Join(root, "installation")
	if _, err := os.Stat(key); errors.Is(err, os.ErrNotExist) {
		raw := make([]byte, 32)
		if _, err = rand.Read(raw); err != nil {
			return err
		}
		f, err := os.OpenFile(key, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
		if err == nil {
			_, err = f.WriteString(hex.EncodeToString(raw))
			f.Close()
			if err != nil {
				return err
			}
		} else if !errors.Is(err, os.ErrExist) {
			return err
		}
	}
	raw, err := os.ReadFile(key)
	if err != nil {
		return err
	}
	token = string(raw)
	if len(token) != 64 {
		return errors.New("invalid installation credential")
	}
	return nil
}

func call(path string, body any, output any) error {
	data, err := json.Marshal(body)
	if err != nil {
		return err
	}
	req, err := http.NewRequest("POST", cfg.Origin+"/api/apps/"+cfg.App+"/runtime/"+path, bytes.NewReader(data))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Authorization", "Bearer "+token)
	res, err := network.Do(req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	if res.StatusCode/100 != 2 {
		return fmt.Errorf("service returned %d", res.StatusCode)
	}
	if output != nil {
		return json.NewDecoder(io.LimitReader(res.Body, 1<<20)).Decode(output)
	}
	return nil
}

func openApp(panel bool) error {
	target := fmt.Sprintf("%s/a/%s/runtime?platform=%s&version=%d", cfg.Origin, cfg.App, runtime.GOOS, cfg.Version)
	if panel {
		target += "&panel=1"
	}
	return openBrowser(target + "#installation=" + token)
}

func listen() error {
	lock, err := agentLock()
	if err != nil {
		return nil
	}
	defer lock()
	for {
		flag, err := os.ReadFile(filepath.Join(root, "notifications"))
		if err != nil || string(flag) != executable {
			return nil
		}
		var batch Batch
		if err = call("listen", struct{}{}, &batch); err != nil {
			time.Sleep(30 * time.Second)
			continue
		}
		if !batch.Enabled {
			return nil
		}
		for _, msg := range batch.Messages {
			if err = notify(msg); err == nil {
				call("receipt", map[string]any{"notice": msg.ID, "state": "displayed"}, nil)
			}
		}
		time.Sleep(time.Second)
	}
}

func run() error {
	if err := setup(); err != nil {
		return err
	}
	command := "open"
	if len(os.Args) > 1 {
		command = os.Args[1]
	}
	if command == "listen" {
		return listen()
	}
	if command == "uninstall" || command == "disable" {
		os.Remove(filepath.Join(root, "notifications"))
		disableStartup()
		err := call("subscription", map[string]bool{"enabled": false}, nil)
		if command == "uninstall" {
			return uninstall()
		}
		return err
	}
	if err := registerApp(); err != nil {
		return err
	}
	if command == "enable" {
		if err := call("check-in", map[string]any{"version": cfg.Version, "platform": runtime.GOOS}, nil); err != nil {
			return err
		}
		if err := call("subscription", map[string]bool{"enabled": true}, nil); err != nil {
			return err
		}
		if err := save(filepath.Join(root, "notifications"), []byte(executable), 0600); err != nil {
			return err
		}
		if err := enableStartup(); err != nil {
			return err
		}
	}
	if _, err := os.Stat(filepath.Join(root, "notifications")); err == nil {
		save(filepath.Join(root, "notifications"), []byte(executable), 0600)
		enableStartup()
		process := exec.Command(executable, "listen")
		if err := process.Start(); err == nil {
			process.Process.Release()
		}
	}
	return openApp(command == "inbox" || command == "enable" || strings.HasPrefix(command, "wta-"))
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
