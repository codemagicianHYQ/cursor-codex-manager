' Silent open: no console window. Double-click this (or pin to taskbar).
' Tries py launcher / pythonw / python; writes data\launch_error.txt on failure.
Option Explicit
Dim sh, fso, root, cmd, errFile, rc
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = root
errFile = root & "\data\launch_error.txt"

If Not fso.FolderExists(root & "\data") Then
  fso.CreateFolder root & "\data"
End If

' Prefer py -3, then pythonw, then python
cmd = ""
If TryRun("py -3 launch.py") Then WScript.Quit 0
If TryRun("pythonw.exe launch.py") Then WScript.Quit 0
If TryRun("python.exe launch.py") Then WScript.Quit 0

WriteErr "找不到 py/pythonw/python。请先安装 Python 3.10+ 并勾选 Add to PATH，或在本目录运行: pip install -r requirements.txt"
MsgBox "启动失败，请查看 data\launch_error.txt", vbExclamation, "Cursor/Codex 管理器"
WScript.Quit 1

Function TryRun(cmdline)
  On Error Resume Next
  sh.Run cmdline, 0, False
  If Err.Number = 0 Then
    TryRun = True
  Else
    WriteErr "尝试失败: " & cmdline & " / Err=" & Err.Number & " " & Err.Description
    Err.Clear
    TryRun = False
  End If
  On Error GoTo 0
End Function

Sub WriteErr(msg)
  Dim ts
  Set ts = fso.OpenTextFile(errFile, 8, True)
  ts.WriteLine Now & "  " & msg
  ts.Close
End Sub
