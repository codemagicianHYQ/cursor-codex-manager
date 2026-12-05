' Silent open: no console. Double-click or pin to taskbar.
' Prefer Python that has streamlit; wait for launch.py exit code.
' ASCII-only strings for WScript.
Option Explicit
Dim sh, fso, root, errFile, code
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = root
errFile = root & "\data\launch_error.txt"

If Not fso.FolderExists(root & "\data") Then
  fso.CreateFolder root & "\data"
End If

' Truncate previous error log
On Error Resume Next
If fso.FileExists(errFile) Then fso.DeleteFile errFile, True
On Error GoTo 0

' 1) Known good env (veighna has streamlit)
If TryRunWait("""D:\Tools\veighna_studio\pythonw.exe"" launch.py") Then WScript.Quit 0
If TryRunWait("""D:\Tools\veighna_studio\python.exe"" launch.py") Then WScript.Quit 0

' 2) PATH pythonw / python
If TryRunWait("pythonw.exe launch.py") Then WScript.Quit 0
If TryRunWait("python.exe launch.py") Then WScript.Quit 0

' 3) py launcher last (often points at bare Python312)
If TryRunWait("py -3 launch.py") Then WScript.Quit 0

WriteErr "No working Python+streamlit. Install deps: pip install -r requirements.txt"
MsgBox "Launch failed. See data\launch_error.txt", vbExclamation, "Cursor Codex Manager"
WScript.Quit 1

Function TryRunWait(cmdline)
  On Error Resume Next
  Err.Clear
  code = sh.Run(cmdline, 0, True)
  If Err.Number <> 0 Then
    WriteErr "Try failed: " & cmdline & " / Err=" & Err.Number & " " & Err.Description
    Err.Clear
    TryRunWait = False
    On Error GoTo 0
    Exit Function
  End If
  On Error GoTo 0
  If code = 0 Then
    TryRunWait = True
  Else
    WriteErr "Launch exit " & code & ": " & cmdline & " (see data\streamlit.log)"
    TryRunWait = False
  End If
End Function

Sub WriteErr(msg)
  Dim ts
  Set ts = fso.OpenTextFile(errFile, 8, True)
  ts.WriteLine Now & "  " & msg
  ts.Close
End Sub
