"""Windows local notification poller. No mobile push, no content in notification."""
import argparse,subprocess,sys
import brain

def main():
    a=argparse.ArgumentParser();a.add_argument("--dry-run",action="store_true");args=a.parse_args()
    c=brain.connect()
    try:
        # Dry run never changes state or shows a notification.
        if args.dry_run:
            print("Local reminder poll available; due count:",len(brain.reminders(c)));return
        if sys.platform!="win32":raise RuntimeError("Windows notification runner requires Windows")
        # Serialize pollers so the GUI and task cannot claim the same due reminder.
        c.execute("BEGIN IMMEDIATE")
        pending=brain.reminders(c)
        if not pending:c.commit();return
        ids=[n["id"] for n in pending]
        # Fixed string only, no task names, no sensitive content.
        script="""
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$n=New-Object System.Windows.Forms.NotifyIcon
try {
 $n.Icon=[System.Drawing.SystemIcons]::Information
 $n.Visible=$true
 $n.BalloonTipTitle='Local Second Brain'
 $n.BalloonTipText='A local task is due. Open your private app to review it.'
 $n.ShowBalloonTip(7000)
 Start-Sleep -Seconds 8
} finally { $n.Visible=$false; $n.Dispose() }
"""
        try:
            subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",script],check=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
            c.executemany("UPDATE nodes SET reminded=1 WHERE id=?",[(id,) for id in ids]);c.commit()
            print("Local Windows notification requested; OS display not guaranteed.")
        except Exception:
            c.rollback();raise
    finally:c.close()
if __name__=="__main__":main()
