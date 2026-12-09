"""Native Tk desktop application: private notes, tasks, search, graph and reminders."""
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog,filedialog
import math,sys
import brain,knowledge,search_index

class App:
    def __init__(self,root,c,notify=True):
        self.root=root;self.c=c;self.notify=notify;self.selected=None;self.ids=[];self.graph_items={}
        root.title(brain.PROFILE["title"]+" - Local Second Brain");root.geometry("1120x730");root.minsize(760,540)
        root.option_add("*Font",("Segoe UI",10));root.configure(bg="#f5f7f8")
        style=ttk.Style(root);style.theme_use("clam");style.configure("TFrame",background="#f5f7f8");style.configure("TLabel",background="#f5f7f8",foreground="#20282e");style.configure("TButton",padding=(10,7));style.configure("Treeview",rowheight=30);style.configure("Title.TLabel",font=("Segoe UI",21,"bold"));style.configure("Muted.TLabel",foreground="#52606b")
        outer=ttk.Frame(root,padding=18);outer.pack(fill="both",expand=True)
        ttk.Label(outer,text=brain.PROFILE["title"],style="Title.TLabel").pack(anchor="w")
        self.info=tk.StringVar();ttk.Label(outer,textvariable=self.info,style="Muted.TLabel").pack(anchor="w",pady=(3,14))
        bar=ttk.Frame(outer);bar.pack(fill="x",pady=(0,12))
        for label,cb in [("Refresh source",self.refresh_source),("Index docs",self.index_docs),("New note",lambda:self.edit("note")),("New task",lambda:self.edit("task")),("Edit selected",self.edit_selected),("Link nodes",self.link),("Backup",self.backup)]:
            ttk.Button(bar,text=label,command=cb).pack(side="left",padx=(0,5))
        split=ttk.Panedwindow(outer,orient="horizontal");split.pack(fill="both",expand=True)
        left=ttk.Frame(split,padding=(0,0,10,0));right=ttk.Frame(split,padding=(10,0,0,0));split.add(left,weight=2);split.add(right,weight=3)
        self.q=tk.StringVar();self.kind=tk.StringVar(value="all")
        entry=ttk.Entry(left,textvariable=self.q);entry.pack(fill="x");entry.bind("<KeyRelease>",lambda e:self.refresh())
        ttk.Combobox(left,textvariable=self.kind,values=["all","note","task",brain.PROFILE["source_kind"],"category","document","collection"],state="readonly").pack(fill="x",pady=6);self.kind.trace_add("write",lambda *a:self.refresh())
        self.tree=ttk.Treeview(left,columns=("kind","status"),show="tree headings",selectmode="browse")
        self.tree.heading("#0",text="Title");self.tree.heading("kind",text="Type");self.tree.heading("status",text="Status")
        self.tree.column("#0",width=230);self.tree.column("kind",width=85);self.tree.column("status",width=95)
        scroll=ttk.Scrollbar(left,orient="vertical",command=self.tree.yview);self.tree.configure(yscrollcommand=scroll.set);scroll.pack(side="right",fill="y");self.tree.pack(fill="both",expand=True)
        self.tree.bind("<<TreeviewSelect>>",self.select)
        tabs=ttk.Notebook(right);tabs.pack(fill="both",expand=True)
        details=ttk.Frame(tabs,padding=10);graph_tab=ttk.Frame(tabs,padding=10);tabs.add(details,text="Details");tabs.add(graph_tab,text="Connections")
        self.details=tk.Text(details,wrap="word",relief="flat",padx=12,pady=12,font=("Segoe UI",11),background="#ffffff",foreground="#20282e");self.details.pack(fill="both",expand=True);self.details.configure(state="disabled")
        ttk.Label(graph_tab,text="Selected node and up to 24 related nodes within two links. Click a node to explore.",style="Muted.TLabel").pack(anchor="w")
        self.canvas=tk.Canvas(graph_tab,background="#ffffff",highlightthickness=1,highlightbackground="#dce3e6");self.canvas.pack(fill="both",expand=True,pady=8);self.canvas.bind("<Configure>",lambda e:self.draw());self.canvas.bind("<Button-1>",self.graph_click)
        self.refresh();entry.focus_set()
        if notify:root.after(2000,self.check_reminders)
    def refresh(self):
        previous=self.selected
        self.tree.delete(*self.tree.get_children())
        kind="" if self.kind.get()=="all" else self.kind.get()
        data=search_index.ranked(self.c,self.q.get(),kind,100) if self.q.get().strip() else brain.search(self.c,"",kind,500)
        self.ids=[n["id"] for n in data]
        for n in data:self.tree.insert("","end",iid=n["id"],text=n["title"],values=(n["kind"],n["status"]))
        self.info.set("Local only | "+str(len(data))+" shown | "+", ".join(f"{k}: {v}" for k,v in sorted(brain.count(self.c).items())))
        if previous in self.ids:self.tree.selection_set(previous)
        elif self.ids:self.tree.selection_set(self.ids[0])
        else:self.selected=None;self.show()
    def select(self,event=None):
        sel=self.tree.selection()
        if sel:self.selected=sel[0];self.show()
    def show(self):
        n=brain.get(self.c,self.selected) if self.selected else None
        self.details.configure(state="normal");self.details.delete("1.0","end")
        if n:
            self.details.insert("end",n["title"]+"\n\n"+n["body"]+"\n\nType: "+n["kind"]+"\nStatus: "+n["status"]+"\nSource: "+n["source"]+"\nSource date: "+n["source_date"]+"\nDue (UTC): "+str(n["due"] or "not scheduled")+"\n")
        else:self.details.insert("end","Select a record or create a note.")
        self.details.configure(state="disabled");self.draw()
    def draw(self):
        cv=self.canvas;cv.delete("all");self.graph_items={}
        if not self.selected:return
        try:g=knowledge.neighborhood(self.c,self.selected,depth=2,limit=25)
        except ValueError:return
        w=max(cv.winfo_width(),280);h=max(cv.winfo_height(),250);cx=w/2;cy=h/2
        ns=[n for n in g["nodes"] if n["id"]!=self.selected];pts={self.selected:(cx,cy)}
        for i,n in enumerate(ns):
            a=2*math.pi*i/max(1,len(ns))-math.pi/2
            pts[n["id"]]=(cx+max(60,cx-62)*math.cos(a),cy+max(60,cy-45)*math.sin(a))
        for e in g["edges"]:
            if e["a"] in pts and e["b"] in pts:cv.create_line(*pts[e["a"]],*pts[e["b"]],fill="#b1bec4",width=1)
        for n in g["nodes"]:
            x,y=pts[n["id"]];center=n["id"]==self.selected;r=13 if center else 8
            item=cv.create_oval(x-r,y-r,x+r,y+r,fill="#176b58" if center else "#758b99",outline="")
            self.graph_items[item]=n["id"]
            item=cv.create_text(x,y+r+10,text=n["title"][:24]+("..." if len(n["title"])>24 else ""),font=("Segoe UI",9),fill="#253139",width=105)
            self.graph_items[item]=n["id"]
    def graph_click(self,event):
        found=self.canvas.find_overlapping(event.x-4,event.y-4,event.x+4,event.y+4)
        for item in reversed(found):
            if item in self.graph_items:
                self.selected=self.graph_items[item]
                self.q.set("");self.kind.set("all");self.refresh()
                if self.selected in self.ids:self.tree.selection_set(self.selected)
                self.show();break
    def refresh_source(self):
        try:
            result=brain.snapshot(self.c);self.refresh();messagebox.showinfo("Snapshot refreshed",f"{result['records']} records imported. Source unchanged.")
        except Exception as e:messagebox.showerror("Refresh failed",str(e))
    def index_docs(self):
        try:
            result=knowledge.index_documents(self.c);self.refresh();messagebox.showinfo("Local documents",f"{result['documents']} indexed. No source changes.")
        except Exception as e:messagebox.showerror("Index failed",str(e))
    def edit_selected(self):
        n=brain.get(self.c,self.selected) if self.selected else None
        if not n or n["source"]!="local":return messagebox.showinfo("Read-only","Imported source records are read-only. Create a linked local note instead.")
        self.edit(n["kind"],n)
    def edit(self,kind,n=None):
        win=tk.Toplevel(self.root);win.title("Edit "+kind);win.geometry("570x430");win.transient(self.root);win.grab_set()
        f=ttk.Frame(win,padding=16);f.pack(fill="both",expand=True)
        title=tk.StringVar(value=n["title"] if n else "");due=tk.StringVar(value=(n["due"] or "") if n else "");status=tk.StringVar(value=n["status"] if n else "open")
        ttk.Label(f,text="Title").pack(anchor="w");ttk.Entry(f,textvariable=title).pack(fill="x",pady=5)
        ttk.Label(f,text="Notes").pack(anchor="w");body=tk.Text(f,height=8,wrap="word");body.pack(fill="both",expand=True);body.insert("1.0",n["body"] if n else "")
        if kind=="task":
            ttk.Label(f,text="Deadline with timezone (optional; ISO 8601)").pack(anchor="w",pady=(8,0));ttk.Entry(f,textvariable=due).pack(fill="x");ttk.Combobox(f,textvariable=status,values=["open","done"],state="readonly").pack(fill="x",pady=5)
        def submit():
            try:
                result=brain.save(self.c,title.get(),body.get("1.0","end-1c"),kind,due.get(),n["id"] if n else None,status.get());self.selected=result["id"];self.q.set("");self.kind.set("all");self.refresh();win.destroy()
            except ValueError as e:messagebox.showerror("Check input",str(e),parent=win)
        ttk.Button(f,text="Save locally",command=submit).pack(anchor="e",pady=8)
    def link(self):
        if not self.selected:return
        current=self.selected;choices=brain.search(self.c,limit=500);win=tk.Toplevel(self.root);win.title("Link selected record");win.geometry("540x440");win.transient(self.root);win.grab_set()
        f=ttk.Frame(win,padding=12);f.pack(fill="both",expand=True);lst=tk.Listbox(f,exportselection=False);lst.pack(fill="both",expand=True)
        options=[n for n in choices if n["id"]!=current]
        for n in options:lst.insert("end",n["title"]+" ["+n["kind"]+"]")
        rel=tk.StringVar(value="related");ttk.Entry(f,textvariable=rel).pack(fill="x",pady=8)
        def submit():
            if not lst.curselection():return
            brain.link(self.c,current,options[lst.curselection()[0]]["id"],rel.get());win.destroy();self.show()
        ttk.Button(f,text="Create connection",command=submit).pack(anchor="e")
    def backup(self):
        dest=filedialog.asksaveasfilename(defaultextension=".sqlite3",filetypes=[("SQLite backup","*.sqlite3")])
        if dest:
            try:brain.backup(self.c,dest);messagebox.showinfo("Backup","Local backup created. Store privately.")
            except Exception as e:messagebox.showerror("Backup failed",str(e))
    def check_reminders(self):
        pending=brain.reminders(self.c)
        if pending:
            messagebox.showinfo("Local reminder",f"{len(pending)} local task(s) due. Open the Tasks view to review.",parent=self.root)
            for n in pending:brain.mark_reminded(self.c,n["id"])
        self.root.after(60000,self.check_reminders)

if __name__=="__main__":
    c=brain.connect()
    try:
        root=tk.Tk();App(root,c,notify="--scheduled-reminders" not in sys.argv);root.mainloop()
    finally:c.close()
