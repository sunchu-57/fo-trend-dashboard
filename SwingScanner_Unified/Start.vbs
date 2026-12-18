Option Explicit
Dim sh, folder, arg, rc, fs, link, name, start
Set sh=CreateObject("WScript.Shell")
Set fs=CreateObject("Scripting.FileSystemObject")
folder=fs.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory=folder
arg=""
If WScript.Arguments.Count>0 Then
 If WScript.Arguments(0)="chart" Then arg="--chart"
 If WScript.Arguments(0)="install" Then arg="--install"
End If
On Error Resume Next
For Each name In Array("SwingScanner","NSE Chart")
 Set link=sh.CreateShortcut(sh.SpecialFolders("Desktop") & "\" & name & ".lnk")
 link.TargetPath=sh.ExpandEnvironmentStrings("%SystemRoot%\System32\wscript.exe")
 start=Chr(34) & WScript.ScriptFullName & Chr(34)
 If name="NSE Chart" Then start=start & " chart"
 link.Arguments=start
 link.WorkingDirectory=folder
 link.Save
Next
On Error GoTo 0
If WScript.Arguments.Count>0 Then
 If WScript.Arguments(0)="shortcuts" Then WScript.Quit 0
End If
rc=sh.Run("cmd.exe /d /c Start.cmd " & arg & " >> startup.log 2>&1",0,True)
If rc<>0 Then
 MsgBox "SwingScanner could not start. See the end of startup.log.",48,"SwingScanner"
 sh.Run "notepad.exe startup.log"
End If
