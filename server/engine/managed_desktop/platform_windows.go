package main

import (
	"fmt"
	"os"
	"os/exec"
	"syscall"
	"unsafe"
)

func ps(script string, extra ...string) error {
	cmd := exec.Command("powershell.exe", "-NoProfile", "-NonInteractive", "-Command", "$ErrorActionPreference='Stop'; "+script)
	cmd.Env = append(os.Environ(), "WTA_ID="+cfg.App, "WTA_NAME="+cfg.Name, "WTA_BIN="+executable, "WTA_ROOT="+root)
	cmd.Env = append(cmd.Env, extra...)
	cmd.SysProcAttr = &syscall.SysProcAttr{HideWindow: true}
	out, err := cmd.CombinedOutput()
	if err != nil {
		return fmt.Errorf("Windows shell: %w: %s", err, out)
	}
	return nil
}
func registerApp() error {
	return ps(`$id='WebToApp.'+$env:WTA_ID
$key='HKCU:\Software\Classes\AppUserModelId\'+$id
New-Item $key -Force | Out-Null
New-ItemProperty $key DisplayName -Value $env:WTA_NAME -Force | Out-Null
New-ItemProperty $key IconUri -Value (Join-Path $env:WTA_ROOT 'icon.png') -Force | Out-Null
$uri='HKCU:\Software\Classes\wta-'+$env:WTA_ID
New-Item ($uri+'\shell\open\command') -Force | Out-Null
Set-ItemProperty $uri 'URL Protocol' ''
Set-Item ($uri+'\shell\open\command') ('"'+$env:WTA_BIN+'" inbox')
$dir=Join-Path ([Environment]::GetFolderPath('Programs')) $id
New-Item -Type Directory $dir -Force | Out-Null
$w=New-Object -ComObject WScript.Shell
foreach($entry in @('Open','Inbox','Enable notifications','Disable notifications','Uninstall')){
    $link=$w.CreateShortcut((Join-Path $dir ($entry+'.lnk')))
    $link.TargetPath=$env:WTA_BIN
    $link.Arguments=$entry.Split(' ')[0].ToLowerInvariant()
    $link.Description=$env:WTA_NAME
    $link.Save()
}`)
}
func enableStartup() error {
	return ps(`Set-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run' ('wta-'+$env:WTA_ID) ('"'+$env:WTA_BIN+'" listen')`)
}
func disableStartup() {
	ps(`Remove-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run' ('wta-'+$env:WTA_ID) -ErrorAction SilentlyContinue`)
}
func uninstall() error {
	return ps(`Remove-Item ('HKCU:\Software\Classes\AppUserModelId\WebToApp.'+$env:WTA_ID),('HKCU:\Software\Classes\wta-'+$env:WTA_ID),(Join-Path ([Environment]::GetFolderPath('Programs')) ('WebToApp.'+$env:WTA_ID)) -Recurse -Force -ErrorAction SilentlyContinue
Start-Process powershell.exe -WindowStyle Hidden -ArgumentList '-NoProfile','-Command','Start-Sleep 3; Remove-Item -LiteralPath $env:WTA_ROOT -Recurse -Force'`)
}
func agentLock() (func(), error) {
	name, _ := syscall.UTF16PtrFromString(fmt.Sprintf("Local\\WebToApp.%s.%d", cfg.App, cfg.Version))
	kernel := syscall.NewLazyDLL("kernel32.dll")
	handle, _, err := kernel.NewProc("CreateMutexW").Call(0, 0, uintptr(unsafe.Pointer(name)))
	if handle == 0 || err == syscall.Errno(183) {
		if handle != 0 {
			syscall.CloseHandle(syscall.Handle(handle))
		}
		return nil, err
	}
	return func() { syscall.CloseHandle(syscall.Handle(handle)) }, nil
}
func openBrowser(target string) error { return ps("Start-Process $env:WTA_OPEN", "WTA_OPEN="+target) }
func notify(m Message) error {
	return ps(`[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime]|Out-Null
[Windows.Data.Xml.Dom.XmlDocument,Windows.Data.Xml.Dom.XmlDocument,ContentType=WindowsRuntime]|Out-Null
$doc=New-Object Windows.Data.Xml.Dom.XmlDocument
$doc.LoadXml('<toast activationType="protocol"><visual><binding template="ToastGeneric"><text></text><text></text></binding></visual></toast>')
$doc.DocumentElement.SetAttribute('launch','wta-'+$env:WTA_ID+'://inbox')
$text=$doc.GetElementsByTagName('text')
$text.Item(0).AppendChild($doc.CreateTextNode($env:WTA_TITLE))|Out-Null
$text.Item(1).AppendChild($doc.CreateTextNode($env:WTA_BODY))|Out-Null
$n=[Windows.UI.Notifications.ToastNotification]::new($doc)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('WebToApp.'+$env:WTA_ID).Show($n)`, "WTA_TITLE="+m.Title, "WTA_BODY="+m.Body)
}
