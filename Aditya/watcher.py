import os
import time
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import threading
from .ads import store_embeddings
from .share import get_abs_path


class ChangeHandler(FileSystemEventHandler):
    def __init__(self, callback, debounce=0.5):
        self.callback = callback
        self.debounce = debounce
        self._last = {}

    def _fire(self, path):
        path = os.path.abspath(path)
        now = time.monotonic()
        if now - self._last.get(path, 0) < self.debounce:
            return
        self._last[path] = now
        self.callback(path)

    def on_created(self, event):
        if not event.is_directory:
            self._fire(event.src_path)

    def on_modified(self, event):
        if not event.is_directory:
            self._fire(event.src_path)

    def on_moved(self, event):
        # editors that save via temp file + rename
        if not event.is_directory:
            self._fire(event.dest_path)


def watch(folder, callback, debounce=0.5):
    observer = Observer()
    observer.schedule(ChangeHandler(callback, debounce), folder, recursive=True)
    observer.start()
    print("Started watcher")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()


def func_callback(filename):
    threading.Thread(target=store_embeddings, args=(filename,)).start()


def start_watch():
    folder = get_abs_path()
    callback = func_callback
    watch(folder=folder, callback=callback)
