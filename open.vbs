' Silent open: no console window. Double-click this (or pin to taskbar).
' Tries py launcher / pythonw / python; writes data\launch_error.txt on failure.
' Keep strings ASCII-only: WScript may misparse UTF-8 Chinese as broken quotes.
Option Explicit
Dim sh, fso, root, errFile
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = root
errFile = root & "\data\launch_error.txt"

If Not fso.FolderExists(root & "\data") Then
  fso.CreateFolder root & "\data"
End If

If TryRun("py -3 launch.py") Then WScript.Quit 0
If TryRun("pythonw.exe launch.py") Then WScript.Quit 0
If TryRun("python.exe launch.py") Then WScript.Quit 0

WriteErr "No py/pythonw/python found. Install Python 3.10+ with PATH, then: pip install -r requirements.txt"
MsgBox "Launch failed. See data\launch_error.txt", vbExclamation, "Cursor Codex Manager"
WScript.Quit 1

Function TryRun(cmdline)
  On Error Resume Next
  sh.Run cmdline, 0, False
  If Err.Number = 0 Then
    TryRun = True
  Else
    WriteErr "Try failed: " & cmdline & " / Err=" & Err.Number & " " & Err.Description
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
