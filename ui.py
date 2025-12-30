try:
    import Tkinter as tk  # Python 2
except ImportError:
    import tkinter as tk  # Python 3

import threading
import os
import re
import string

# --- Engine logic ---

PROGRAM_DIRS = [r"C:\Program Files", r"C:\Program Files (x86)", r"C:\Windows", r"C:\ProgramData"]
cancel_requested = False


def is_binary(path):
    try:
        with open(path, "rb") as f:
            chunk = f.read(1024)
            return "\x00" in chunk
    except:
        return True


def get_available_drives():
    drives = []
    for letter in string.ascii_uppercase:
        drive = f"{letter}:\\"
        if os.path.exists(drive):
            drives.append(drive)
    return drives


def read_lines_safe(path):
    encodings = ["utf-8-sig", "utf-16", "mbcs"]
    for enc in encodings:
        try:
            with open(path, "r", encoding=enc) as f:
                return f.readlines()
        except:
            continue
    return None  # failed to read


def search_drive(
    search_text=None,
    search_numbers=False,
    root_drive="C:\\",
    include_programs=False,
    exact_match=False,
    filetypes=None,
    progress_cb=None,
    result_cb=None,
):
    global cancel_requested
    results = []
    search_text = search_text.lower()

    for root, dirs, files in os.walk(root_drive):
        if cancel_requested:
            break

        if not include_programs:
            for d in PROGRAM_DIRS:
                if root.startswith(d):
                    dirs[:] = []
                    continue

        if progress_cb:
            progress_cb(root)

        for name in files:
            if cancel_requested:
                break
            path = os.path.join(root, name)

            if filetypes:
                ext = os.path.splitext(name)[1][1:].lower()  # get extension without dot
                if ext not in filetypes:
                    continue  # skip this file

            try:
                # Override binary detection for .txt files
                if path.lower().endswith(".txt"):
                    is_bin = False
                else:
                    is_bin = is_binary(path)

                if is_bin:
                    continue

                lines = read_lines_safe(path)
                if not lines:
                    continue  # skip unreadable files

                for i, line in enumerate(lines):
                    if cancel_requested:
                        break

                    matched = False  # initialize

                    line_lower = line.lower()
                    term_lower = search_text.lower()

                    if search_text and not search_numbers:
                        if exact_match:
                            matched = bool(re.search(r'\b%s\b' % re.escape(term_lower), line_lower))
                        else:
                            matched = term_lower in line_lower

                    elif search_numbers:
                        # \b ensures the number is not part of a longer number
                        pattern = r"(?<![0-9A-Za-z\.\-])\d{8}(?![0-9A-Za-z\.\-])"
                        if re.search(pattern, line):
                            matched = True

                    if matched:
                        result = "%s (line %d): %s" % (path, i+1, line.strip())
                        results.append(result)
                        if result_cb:
                            result_cb(result)

            except:
                pass

    return results


# --- Tkinter UI ---


class SearchApp:
    def __init__(self, root):
        self.root = root
        root.title("Drive Search")

        # In your __init__ or UI setup
        self.drive_var = tk.StringVar()
        available_drives = get_available_drives()
        if available_drives:
            self.drive_var.set(available_drives[0])  # default to first drive
        self.drive_menu = tk.OptionMenu(root, self.drive_var, *available_drives)
        tk.Label(root, text="Select Drive:").pack()
        self.drive_menu.pack()

        self.search_label = tk.Label(root, text="Search for:")
        self.search_label.pack()
        self.search_entry = tk.Entry(root, width=50)
        self.search_entry.pack()

        self.include_var = tk.IntVar()
        self.checkbox = tk.Checkbutton(
            root, text="Include installed programs (slower)", variable=self.include_var
        )
        self.checkbox.pack()

        self.exact_var = tk.IntVar()
        tk.Checkbutton(root, text="Exact / Whole Word", variable=self.exact_var).pack()

        self.number_var = tk.IntVar()
        self.number_checkbox = tk.Checkbutton(
            root, text="Search for 8-digit numbers", variable=self.number_var
        )
        self.number_checkbox.pack()
        self.number_var.trace_add("write", self.toggle_search_text)

        tk.Label(root, text="File types (comma separated, e.g., txt,log):").pack()
        self.filetypes_entry = tk.Entry(root)
        self.filetypes_entry.pack()

        self.progress_label = tk.Label(root, text="Ready")
        self.progress_label.pack()

        self.results_box = tk.Text(root, height=20, width=140)
        self.results_box.pack()

        self.search_button = tk.Button(root, text="Search", command=self.start_search)
        self.search_button.pack(side=tk.LEFT, padx=5, pady=5)

        self.stop_button = tk.Button(root, text="Stop", command=self.stop_search)
        self.stop_button.pack(side=tk.LEFT, padx=5, pady=5)

    def start_search(self):
        global cancel_requested
        cancel_requested = False
        self.results_box.delete(1.0, tk.END)
        self.progress_label.config(text="Starting scan...")
        self.thread = threading.Thread(target=self.run_search)
        self.thread.start()

    def stop_search(self):
        global cancel_requested
        cancel_requested = True
        self.progress_label.config(text="Stopping...")

    def toggle_search_text(self, *args):
        if self.number_var.get():
            self.search_entry.config(state=tk.DISABLED)
            self.exact_var.set(0)
            self.filetypes_entry.config(state=tk.DISABLED)
        else:
            self.search_entry.config(state=tk.NORMAL)
            self.filetypes_entry.config(state=tk.NORMAL)

    def run_search(self):
        def progress_cb(path):
            self.progress_label.config(text="Scanning: " + path)
            self.root.update_idletasks()

        def result_cb(result):
            print("Result callback called:", result)
            self.results_box.insert(tk.END, result + "\n")
            self.results_box.see(tk.END)
            self.root.update_idletasks()

        filetypes = [
            ft.strip().lower()
            for ft in self.filetypes_entry.get().split(",")
            if ft.strip()
        ]

        selected_drive = self.drive_var.get()
        search_numbers = bool(self.number_var.get())

        search_drive(
            search_text=self.search_entry.get(),
            search_numbers=search_numbers,
            root_drive=selected_drive,
            include_programs=bool(self.include_var.get()),
            exact_match=bool(self.exact_var.get()),
            filetypes=filetypes,
            result_cb=result_cb,
            progress_cb=progress_cb,
        )

        if cancel_requested:
            self.progress_label.config(text="Scan canceled")
        else:
            self.progress_label.config(text="Scan completed")


# --- Main ---

if __name__ == "__main__":
    root = tk.Tk()
    app = SearchApp(root)
    root.mainloop()
