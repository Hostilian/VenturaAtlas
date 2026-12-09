import tkinter as tk,tempfile
from pathlib import Path
import brain,desktop
with tempfile.TemporaryDirectory() as td:
 c=brain.connect(Path(td)/"test.sqlite3")
 a=brain.save(c,"Synthetic note","Test only");b=brain.save(c,"Synthetic task",kind="task")
 brain.link(c,a["id"],b["id"])
 root=tk.Tk();root.withdraw();app=desktop.App(root,c,notify=False);root.update()
 app.selected=a["id"];app.show();root.update()
 assert "Synthetic note" in app.details.get("1.0","end")
 assert len(app.graph_items)>=4
 root.destroy();c.close()
 print("Native Tk UI smoke passed (synthetic data)")
