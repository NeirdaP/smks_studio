import os


def find_resolve_executable():
    exec_path = [os.environ['PROGRAMFILES'], os.environ['PROGRAMFILES']]

    for data_path in exec_path:
        resolve_exe = os.path.join(data_path, "Blackmagic Design", "DaVinci Resolve", "Resolve.exe")
        if os.path.exists(resolve_exe):
            return resolve_exe

    raise RuntimeError("Cannot find Resolve data directory")


def find_resolve_data_directory():
    data_paths = [os.environ['PROGRAMDATA'], os.environ['APPDATA'], os.environ['LOCALAPPDATA']]

    for data_path in data_paths:
        script_api = os.path.join(
            data_path, "Blackmagic Design", "DaVinci Resolve", "Support", "Developer", "Scripting"
        )
        if os.path.exists(script_api):
            return os.path.join(data_path, "Blackmagic Design", "DaVinci Resolve")

    raise RuntimeError("Cannot find Resolve data directory")
