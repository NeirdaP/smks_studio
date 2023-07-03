import functools
import subprocess

try:
    import win32gui, win32con
except ImportError:
    win32gui, win32con = None, None


def find_window(window_title, callback, hwnd, result):
    if win32gui.IsWindowVisible(hwnd):
        if window_title in win32gui.GetWindowText(hwnd):
            callback(hwnd, result)


def show_window(window_title):
    result = dict()

    def callback(hwnd, result_param):
        result_param[win32gui.GetWindowText(hwnd)] = win32gui.ShowWindow(
            hwnd, win32con.SW_SHOWNORMAL | win32con.SW_RESTORE
        )
        win32gui.SetActiveWindow(hwnd)
        win32gui.FlashWindow(hwnd, False)

    win32gui.EnumWindows(functools.partial(find_window, window_title, callback), result)
    return result


def run_show_window(window_title):
    from smks_studio.utils.python import get_python
    python = get_python()
    subprocess.run([
        python, "-c",
        "from %s import _run_show_window_script; _run_show_window_script(%r)"
        % (__name__, window_title)
    ])


def _run_show_window_script(window_title):
    from smks_studio.utils.python.install_env import install_python_environment
    install_python_environment()
    show_window(window_title)
