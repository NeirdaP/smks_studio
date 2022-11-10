import os


def find_resolve_executable():
    exec_path = [os.environ['PROGRAMFILES'], os.environ['PROGRAMFILES(X86)']]

    for data_path in exec_path:
        resolve_exe = os.path.join(data_path, "Blackmagic Design", "DaVinci Resolve", "Resolve.exe")
        if os.path.exists(resolve_exe):
            return resolve_exe

    raise RuntimeError("Cannot find Resolve data directory")


def find_resolve_data_directory(sub_item=""):
    data_paths = [os.environ['PROGRAMDATA'], os.environ['APPDATA'], os.environ['LOCALAPPDATA']]

    for data_path in data_paths:
        resolve_path = os.path.join(
            data_path, "Blackmagic Design", "DaVinci Resolve", sub_item
        )
        if os.path.exists(resolve_path):
            return resolve_path

    raise RuntimeError("Cannot find Resolve data directory")
