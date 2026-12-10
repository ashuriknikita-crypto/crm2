import os
import threading
import webbrowser

from backend import create_app

app = create_app()


def open_browser():
    webbrowser.open_new("http://127.0.0.1:5000")


if __name__ == "__main__":
    if not app.debug or os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        threading.Timer(2.0, open_browser).start()
    app.run(host="127.0.0.1", port=5000, debug=True)