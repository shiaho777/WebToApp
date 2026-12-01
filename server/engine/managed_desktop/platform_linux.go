package main

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
)

func linuxLocations() (string, string) {
	data := os.Getenv("XDG_DATA_HOME")
	if data == "" {
		home, _ := os.UserHomeDir()
		data = filepath.Join(home, ".local", "share")
	}
	config, _ := os.UserConfigDir()
	return filepath.Join(data, "applications", "wta-"+cfg.App+".desktop"), filepath.Join(config, "autostart", "wta-"+cfg.App+".desktop")
}
func desktop(path, command string) error {
	if err := os.MkdirAll(filepath.Dir(path), 0700); err != nil {
		return err
	}
	name := strings.NewReplacer("\n", " ", "\r", " ", "\\", "\\\\").Replace(cfg.Name)
	binary := strconv.Quote(strings.ReplaceAll(executable, "%", "%%"))
	data := "[Desktop Entry]\nType=Application\nName=" + name + "\nIcon=" + filepath.Join(root, "icon.png") + "\nExec=" + binary + " " + command + "\nTerminal=false\n"
	if command == "open" {
		data += "Actions=Inbox;Enable;Disable;Uninstall;\n"
		for _, a := range []string{"Inbox", "Enable", "Disable", "Uninstall"} {
			label := map[string]string{"Inbox": "Message center", "Enable": "Enable notifications", "Disable": "Disable notifications", "Uninstall": "Uninstall"}[a]
			data += "\n[Desktop Action " + a + "]\nName=" + label + "\nExec=" + binary + " " + strings.ToLower(a) + "\n"
		}
	}
	return save(path, []byte(data), 0700)
}
func registerApp() error   { app, _ := linuxLocations(); return desktop(app, "open") }
func enableStartup() error { _, start := linuxLocations(); return desktop(start, "listen") }
func disableStartup()      { _, start := linuxLocations(); os.Remove(start) }
func uninstall() error     { app, _ := linuxLocations(); os.Remove(app); return os.RemoveAll(root) }
func agentLock() (func(), error) {
	lock, err := os.OpenFile(filepath.Join(root, "agent-"+strconv.Itoa(cfg.Version)+".lock"), os.O_CREATE|os.O_RDWR, 0600)
	if err != nil {
		return nil, err
	}
	if err = syscall.Flock(int(lock.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		lock.Close()
		return nil, err
	}
	return func() { lock.Close() }, nil
}
func openBrowser(target string) error { return exec.Command("xdg-open", target).Start() }
func notify(m Message) error {
	args := []string{"--app-name", cfg.Name, "--icon", filepath.Join(root, "icon.png"), "--hint", "string:desktop-entry:wta-" + cfg.App, "--expire-time", "15000"}
	help, _ := exec.Command("notify-send", "--help").Output()
	caps, _ := exec.Command("gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications", "--object-path", "/org/freedesktop/Notifications", "--method", "org.freedesktop.Notifications.GetCapabilities").Output()
	if !strings.Contains(string(help), "--action") || !strings.Contains(string(caps), "'actions'") {
		return exec.Command("notify-send", append(args, "--", m.Title, m.Body)...).Run()
	}
	cmd := exec.Command("notify-send", append(args, "--print-id", "--action=default=Open", "--", m.Title, m.Body)...)
	out, err := cmd.Output()
	fields := strings.Fields(string(out))
	if len(fields) == 0 {
		return fmt.Errorf("notification server returned no ID: %v", err)
	}
	id, parseErr := strconv.Atoi(fields[0])
	if parseErr != nil || id <= 0 {
		return fmt.Errorf("notification server rejected message: %v", err)
	}
	if len(fields) > 1 && fields[1] == "default" {
		call("receipt", map[string]any{"notice": m.ID, "state": "opened"}, nil)
		openApp(true)
	}
	return nil
}
