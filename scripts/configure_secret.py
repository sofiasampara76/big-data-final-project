"""Interactive masked prompt: validate an OpenAlex key and save it only in Databricks."""
from __future__ import annotations

import json
import os
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["PATH"] = str(ROOT / ".tools") + os.pathsep + os.environ.get("PATH", "")

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import ResourceAlreadyExists

from research_trends.openalex import OpenAlexClient

window = tk.Tk()
window.title("Research Landscape - OpenAlex key")
window.geometry("570x270")
window.resizable(False, False)
window.configure(bg="#f5f7fa")
tk.Label(window, text="Connect OpenAlex to the project", font=("Segoe UI", 16, "bold"),
         bg="#f5f7fa", fg="#173b46").pack(pady=(22, 8))
tk.Label(window, text="The key is masked, validated, and saved directly to Databricks.\nIt is never saved in a local file or printed in a log.",
         font=("Segoe UI", 10), bg="#f5f7fa").pack()
entry = tk.Entry(window, show="*", width=58, font=("Segoe UI", 11))
entry.pack(pady=16)
status = tk.StringVar(value="Workspace: dbc-ba2c09c8-8774.cloud.databricks.com")
tk.Label(window, textvariable=status, bg="#f5f7fa", font=("Segoe UI", 9)).pack()


def save():
    key = entry.get().strip()
    if not key:
        return
    button.configure(state="disabled")
    status.set("Validating and saving securely...")

    def work():
        try:
            client = OpenAlexClient(key)
            try:
                client.get("/works", {"per_page": 1, "select": "id"})
            finally:
                client.close()
            workspace = WorkspaceClient(profile="research-trends")
            try:
                workspace.secrets.create_scope("research-trends")
            except ResourceAlreadyExists:
                pass
            workspace.secrets.put_secret("research-trends", "openalex-api-key", string_value=key)
            (ROOT / ".tools").mkdir(exist_ok=True)
            (ROOT / ".tools" / "secret_setup_status.json").write_text(
                json.dumps({"saved": True, "scope": "research-trends", "key_name": "openalex-api-key"}))
            window.after(0, lambda: finish())
        except Exception:
            window.after(0, lambda: fail())

    threading.Thread(target=work, daemon=True).start()


def finish():
    entry.delete(0, "end")
    messagebox.showinfo("Saved", "The verified key is saved in the Databricks project secret scope.")
    window.destroy()


def fail():
    status.set("Could not validate/save. Check the key and Databricks sign-in, then retry.")
    button.configure(state="normal")


button = tk.Button(window, text="Validate and save to Databricks", command=save,
                   bg="#167b78", fg="white", font=("Segoe UI", 10), padx=15, pady=6)
button.pack(pady=12)
entry.focus_set()
window.mainloop()
