"""
Module which analyses files and change referenced files by replacing their path
according to given parameters
Actually it is bullshit because these parameters are hardcoded but let's pretend it's like
this
Currently the repather can analyse Maya scenes, Nuke Scripts and Vrak text files.
It analyses the files recursively from the working directory
Use Reversion System to unlock and publish files if needed (for now this behavior is
hardcoded)
Usage:
    >> python -m repather
TODO: add command line options
TODO: Make it work with Versa
TODO: Make it work with Burrow
"""
import sys
import os
import shutil
import getpass
import subprocess
import time
import logging

logger = logging.getLogger("repather")

MAYAPY = {
    "2018": r"C:\software\Autodesk\Maya2018\bin\mayapy.exe"
}

NUKE = {
    "10.5v5": r"C:\software\TheFoundry\Nuke\10.5v5\Nuke10.5.exe"
}


processes = []  # type: list[subprocess.Popen]
MAX_PROCESSES = 3


def run_repath_maya(file_path, maya_version="2018"):
    import repath_maya
    from smks_studio.flow.common.dcc_scripts.maya.script_executor import run_script_with_mayapy
    if len(processes) >= MAX_PROCESSES:
        processes.pop(0).wait(240)
        time.sleep(0.1)
    logger.info("Exec maya repath on {}".format(file_path))
    processes.append(run_script_with_mayapy(MAYAPY[maya_version], repath_maya.__file__,
                                            [file_path, "P:", "M:"]))
    time.sleep(0.1)
    return processes[-1]


def run_repath_nuke(file_path):
    import repath_nuke
    from smks_studio.flow.common.dcc_scripts.nuke.script_executor import run_script_with_nuke
    if len(processes) >= 4:
        processes.pop(0).wait()
        time.sleep(0.1)
    logger.info("Exec nuke repath on {}".format(file_path))
    processes.append(run_script_with_nuke(NUKE["10.5v5"], repath_nuke.__file__,
                                          [file_path, "P:", "M:"]))
    time.sleep(0.01)


def repath_text_file(file_path, to_replace="P:", replacing="M:"):
    """
    analyse text file file_path and modify all paths according to parameters
    """
    import codecs
    import re
    import tempfile
    logger.info("Exec text repath on {}".format(file_path))

    if sys.platform == "win32":
        path_matcher = re.compile(r"([a-zA-Z]:([\\/]+)|\$)"  # disk or env variable C:/$(machin)
                             r"(\w[\w&=\-. \[\]]*[\\/]+)+"  # path parts loul/coucou
                             r"\w[\w& =#\-]+[\w&.#\-\[\]%]*\w(\.\w+)?")  # filename VALID=coucou.txt
    else:
        raise NotImplementedError("Replacer for {} was not implemented".format(sys.platform))

    ext = os.path.splitext(file_path)[-1]
    tmp_file = tempfile.NamedTemporaryFile(suffix=ext, delete=False).name
    with codecs.open(file_path, "r", "latin1") as src,\
            codecs.open(tmp_file, "w", "latin1") as dst:
        for line in src:
            # if path separator --> avoid regex execution if not needed
            if '/' in line or '\\' in line:
                replacements = []
                for match in path_matcher.finditer(line):
                    path = match.group()
                    replacements.append((path, path.replace(to_replace, replacing)))
                for old_path, new_path in replacements:
                    line = line.replace(old_path, new_path)
            dst.write(line)
    shutil.move(tmp_file, file_path)  # replace file once it's fulfilled
    time.sleep(0.01)


def skip_version_and_hidden_directory(directory_name):
    if "=" in directory_name:
        return False
    if directory_name.startswith('.'):
        return False
    return True


def walk_files(directory, skip_directory=skip_version_and_hidden_directory):
    """
    Generator which finds and returns all files recursively
    For each directory containing files it yields the directory path and its files
    :param (str) -> bool skip_directory: function taking a directory name and returns True if
    directory should not be traveled, False otherwise. If the parameter is None all directories
    are traveled. By default, it skips hidden directories (starting with '.')
    and versioned ones (with '=')
    :param str directory:
    :rtype: typing.Generator[tuple[str, list[str]]]
    """
    items_queues = [directory]  # type: list[str]
    exception = None
    while items_queues:
        root = items_queues.pop(0)
        try:
            root_children = os.scandir(root)
        except OSError:
            logger.exception("Cannot access to {}".format(root), exc_info=True)
            continue
        files = []
        for child in root_children:  # type: os.DirEntry
            path = child.path
            name = child.name
            if child.is_dir():
                if not skip_directory or not skip_directory(name):
                    items_queues.append(path)
            else:
                files.append(name)
        if files:
            try:
                yield root, files
            except Exception as e:
                exception = e
                items_queues = []
    if exception:
        raise exception


def repath_file(file_path, rvs_client):
    ext = os.path.splitext(file_path)[-1]

    if ext not in (".ma", ".vrak", ".nk"):
        return

    # ensure file is editable
    if rvs_client.is_versioned(file_path):
        locker, is_you = rvs_client.get_locker(file_path)
        if locker and not is_you:
            rvs_client.steal(file_path)

    if ext == ".ma":
        run_repath_maya(file_path)
    elif ext == ".vrak":
        repath_text_file(file_path)
    elif ext == ".nk":
        run_repath_nuke(file_path)

    # publish only assets, let shots scenes be locked to notify
    # which scenes have been modified
    if 'banks' in file_path:
        if rvs_client.is_versioned(file_path):
            if rvs_client.can_publish(file_path)[0]:
                logger.info("Publish {}".format(file_path))
                rvs_client.publish(file_path, "REPATH", True)


def main(working_dir):
    import time
    from smks_studio.utils.file import file_modification_date
    from kabaret.flow.value_store import MemoryValueStore
    from kabaret.flow.object import Root
    from smks_studio.flow.common.file.reversion_file import ReversionSystem
    i = 0

    logger.setLevel(logging.INFO)
    handler = logging.FileHandler("{}_{}.log".format(getpass.getuser().lower(), int(time.time())))
    logger.addHandler(handler)
    handler = logging.StreamHandler(sys.stdout)
    logger.addHandler(handler)

    # fake Kabaret Root to get VersioningSystem without connecting to a KabaretSession
    # NOTE: should we use a KabaretSession to get flow information ?
    root = Root(MemoryValueStore())

    # TODO: make it work with Versa
    rvs_client = ReversionSystem(root, "reversion")

    for root, files in walk_files(working_dir):
        logger.info("Walking on {}".format(root))
        for file in files:
            if '=' in file:  # skip version file VALID=yolo.ma
                continue
            if '.0' in file:  # skip incremented files yolo.001.ma
                continue
            file_path = os.path.abspath(os.path.join(root, file))
            repath_file(file_path, rvs_client)
            i += 1


if __name__ == '__main__':
    main(".")
