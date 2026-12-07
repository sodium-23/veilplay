import base64
import json
import os
import shutil
import subprocess
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from textual import work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    ListItem,
    ListView,
    Select,
    Switch,
)

# Disguised data file inside ~/.cache
DATA_FILE = Path.home() / ".cache" / ".font_metrics.dat"
VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".webm", ".mov", ".flv", ".m4v", ".ts"}
SKIP_DIRS = {"venv", "node_modules", "__pycache__", "Trash"}

PLAYERS = [("mpv", "mpv"), ("vlc", "vlc"), ("ffplay", "ffplay")]
EXT_OPTIONS = [("All Formats", "all")] + [(ext, ext) for ext in sorted(VIDEO_EXTS)]
SORT_OPTIONS = [
    ("Newest First", "newest"),
    ("Largest First", "largest"),
    ("Smallest First", "smallest"),
    ("Name (A-Z)", "name"),
]


def format_size(size_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


def load_data() -> dict:
    default = {"player": "mpv", "stealth": True, "auto_close": False, "history": []}
    if not DATA_FILE.exists():
        return default
    try:
        raw = base64.b64decode(DATA_FILE.read_bytes()).decode("utf-8")
        return {**default, **json.loads(raw)}
    except Exception:
        return default


def save_data(data: dict) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    encoded = base64.b64encode(json.dumps(data).encode("utf-8"))
    DATA_FILE.write_bytes(encoded)


class MediaApp(App):
    CSS = """
    Screen { layout: vertical; }
    #top-bar { height: 3; padding: 0 1; align: left middle; background: $boost; }
    #top-bar Label { margin: 0 1; }
    #player-select { width: 14; }
    #wipe-btn { margin-left: 2; }

    #filter-bar { height: 3; padding: 0 1; align: left middle; background: $surface; }
    #search-input { width: 1fr; margin-right: 1; }
    #ext-select { width: 18; margin-right: 1; }
    #sort-select { width: 20; margin-right: 1; }

    #main-area { height: 1fr; }
    #library-pane { width: 68%; border: solid $primary; padding: 0 1; }
    #history-pane { width: 32%; border: solid $secondary; padding: 0 1; }
    #library-header { height: 3; align: left middle; }
    #back-btn { margin-right: 1; display: none; }
    .pane-title { text-style: bold; color: $accent; }
    #status { height: 1; padding: 0 1; background: $surface; color: $text-muted; }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("b", "go_back", "Back to Folders"),
        ("r", "rescan", "Rescan"),
        ("w", "wipe_history", "Panic Wipe"),
    ]

    def __init__(self):
        super().__init__()
        self.data = load_data()
        self.videos: list[dict] = []
        self.current_folder: str | None = None  # None = Folder View, str = Video View

    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)

        with Horizontal(id="top-bar"):
            yield Label("Player:")
            yield Select(PLAYERS, value=self.data["player"], id="player-select", allow_blank=False)
            yield Label("Stealth:")
            yield Switch(value=self.data["stealth"], id="stealth-switch")
            yield Label("Auto-Exit:")
            yield Switch(value=self.data["auto_close"], id="autoclose-switch")
            yield Button("Wipe History", variant="error", id="wipe-btn")

        with Horizontal(id="filter-bar"):
            yield Input(placeholder="Search folders or videos...", id="search-input")
            yield Select(EXT_OPTIONS, value="all", id="ext-select", allow_blank=False)
            yield Select(SORT_OPTIONS, value="newest", id="sort-select", allow_blank=False)
            yield Button("Rescan", variant="primary", id="rescan-btn")

        with Horizontal(id="main-area"):
            with Vertical(id="library-pane"):
                with Horizontal(id="library-header"):
                    yield Button("← Back", id="back-btn", variant="default")
                    yield Label("Video Folders (Click a folder to open)", id="library-title", classes="pane-title")
                yield DataTable(id="video-table", cursor_type="row")

            with Vertical(id="history-pane"):
                yield Label("Recent History", classes="pane-title")
                yield ListView(id="history-list")

        yield Label("Scanning home folder...", id="status")
        yield Footer()

    def on_mount(self) -> None:
        self.refresh_history_ui()
        self.scan_videos()

    def set_status(self, text: str) -> None:
        self.query_one("#status", Label).update(text)

    @work(exclusive=True, thread=True)
    def scan_videos(self) -> None:
        self.call_from_thread(self.set_status, "Scanning home folder for videos...")
        found = []
        home = str(Path.home())

        for root, dirs, files in os.walk(home):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in SKIP_DIRS]
            for f in files:
                ext = os.path.splitext(f)[1].lower()
                if ext in VIDEO_EXTS:
                    full_path = os.path.join(root, f)
                    try:
                        stat = os.stat(full_path)
                        found.append({
                            "name": f,
                            "ext": ext,
                            "size": stat.st_size,
                            "mtime": stat.st_mtime,
                            "path": full_path,
                            "folder": root,
                        })
                    except OSError:
                        continue

        self.videos = found
        self.call_from_thread(self.update_table)
        folder_count = len({v["folder"] for v in found})
        self.call_from_thread(
            self.set_status,
            f"Scan complete: {len(found)} videos across {folder_count} folders.",
        )

    def update_table(self) -> None:
        query = self.query_one("#search-input", Input).value.strip().lower()
        ext_filter = str(self.query_one("#ext-select", Select).value)
        sort_by = str(self.query_one("#sort-select", Select).value)

        table = self.query_one("#video-table", DataTable)
        back_btn = self.query_one("#back-btn", Button)
        title = self.query_one("#library-title", Label)

        table.clear(columns=True)

        if self.current_folder is None:
            # --- FOLDER VIEW ---
            back_btn.styles.display = "none"
            title.update("Video Folders (Click a folder to open)")
            table.add_columns("Folder", "Videos", "Total Size", "Latest", "Location")

            grouped: dict[str, list[dict]] = defaultdict(list)
            for v in self.videos:
                if ext_filter == "all" or v["ext"] == ext_filter:
                    grouped[v["folder"]].append(v)

            folder_rows = []
            home = str(Path.home())
            for folder_path, vids in grouped.items():
                folder_name = os.path.basename(folder_path) or folder_path
                if query and query not in folder_name.lower() and query not in folder_path.lower():
                    continue
                folder_rows.append({
                    "name": folder_name,
                    "path": folder_path,
                    "short_path": folder_path.replace(home, "~", 1),
                    "count": len(vids),
                    "size": sum(v["size"] for v in vids),
                    "mtime": max(v["mtime"] for v in vids),
                })

            if sort_by == "newest":
                folder_rows.sort(key=lambda r: r["mtime"], reverse=True)
            elif sort_by == "largest":
                folder_rows.sort(key=lambda r: r["size"], reverse=True)
            elif sort_by == "smallest":
                folder_rows.sort(key=lambda r: r["size"])
            elif sort_by == "name":
                folder_rows.sort(key=lambda r: r["name"].lower())

            for r in folder_rows:
                date_str = datetime.fromtimestamp(r["mtime"]).strftime("%Y-%m-%d")
                table.add_row(
                    f"📁 {r['name']}",
                    str(r["count"]),
                    format_size(r["size"]),
                    date_str,
                    r["short_path"],
                    key=r["path"],
                )
        else:
            # --- VIDEO VIEW (Inside a folder) ---
            back_btn.styles.display = "block"
            folder_name = os.path.basename(self.current_folder) or self.current_folder
            title.update(f"📁 {folder_name} (Click a video to play)")
            table.add_columns("Video", "Ext", "Size", "Modified")

            filtered = [
                v for v in self.videos
                if v["folder"] == self.current_folder
                and (ext_filter == "all" or v["ext"] == ext_filter)
                and (not query or query in v["name"].lower())
            ]

            if sort_by == "newest":
                filtered.sort(key=lambda v: v["mtime"], reverse=True)
            elif sort_by == "largest":
                filtered.sort(key=lambda v: v["size"], reverse=True)
            elif sort_by == "smallest":
                filtered.sort(key=lambda v: v["size"])
            elif sort_by == "name":
                filtered.sort(key=lambda v: v["name"].lower())

            for v in filtered:
                date_str = datetime.fromtimestamp(v["mtime"]).strftime("%Y-%m-%d")
                table.add_row(
                    v["name"],
                    v["ext"],
                    format_size(v["size"]),
                    date_str,
                    key=v["path"],
                )

    def refresh_history_ui(self) -> None:
        lv = self.query_one("#history-list", ListView)
        lv.clear()
        for path in reversed(self.data["history"][-15:]):
            item = ListItem(Label(os.path.basename(path)))
            item.video_path = path
            lv.append(item)

    def play_video(self, path: str) -> None:
        player = self.data["player"]
        if not os.path.isfile(path):
            self.set_status(f"Missing file: {path}")
            return
        if not shutil.which(player):
            self.set_status(f"Player '{player}' is not installed.")
            return

        if path in self.data["history"]:
            self.data["history"].remove(path)
        self.data["history"].append(path)
        save_data(self.data)
        self.refresh_history_ui()

        cmd = [player]
        if self.data["stealth"] and player == "mpv":
            cmd.append("--no-resume-playback")
        cmd.append(path)

        subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
        self.set_status(f"Playing with {player}: {os.path.basename(path)}")

        if self.data["auto_close"]:
            self.exit()

    # --- Event Handlers ---
    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "search-input":
            self.update_table()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "player-select":
            self.data["player"] = str(event.value)
            save_data(self.data)
            self.set_status(f"Player set to {self.data['player']}")
        elif event.select.id in ("ext-select", "sort-select"):
            self.update_table()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if not event.row_key.value:
            return
        key = str(event.row_key.value)
        if self.current_folder is None:
            # Open the clicked folder
            self.current_folder = key
            self.query_one("#search-input", Input).value = ""
            self.update_table()
        else:
            # Play the clicked video
            self.play_video(key)

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        path = getattr(event.item, "video_path", None)
        if path:
            self.play_video(path)

    def on_switch_changed(self, event: Switch.Changed) -> None:
        if event.switch.id == "stealth-switch":
            self.data["stealth"] = event.value
            self.set_status(f"Stealth mode: {'ON' if event.value else 'OFF'}")
        elif event.switch.id == "autoclose-switch":
            self.data["auto_close"] = event.value
            self.set_status(f"Auto-exit: {'ON' if event.value else 'OFF'}")
        save_data(self.data)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "wipe-btn":
            self.action_wipe_history()
        elif event.button.id == "rescan-btn":
            self.action_rescan()
        elif event.button.id == "back-btn":
            self.action_go_back()

    def action_go_back(self) -> None:
        if self.current_folder is not None:
            self.current_folder = None
            self.query_one("#search-input", Input).value = ""
            self.update_table()

    def action_rescan(self) -> None:
        self.scan_videos()

    def action_wipe_history(self) -> None:
        self.data["history"] = []
        if DATA_FILE.exists():
            DATA_FILE.unlink()
        self.refresh_history_ui()
        self.set_status("History wiped.")


if __name__ == "__main__":
    MediaApp().run()
