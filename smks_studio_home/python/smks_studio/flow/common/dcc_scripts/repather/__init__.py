import sys
import os
import shutil
import getpass
import subprocess
import time
import logging

logger = logging.getLogger("repather")

MAYAPY = {
    2018: r"C:\software\Autodesk\Maya2018\bin\mayapy.exe"
}

NUKE = {
    "10.5v5": r"C:\software\TheFoundry\Nuke\10.5v5\Nuke10.5.exe"
}


processes = []  # type: list[subprocess.Popen]


def run_repath_maya(file_path):
    import repath_maya
    from smks_studio.flow.common.dcc_scripts.maya.script_executor import run_script_with_mayapy
    if len(processes) > 2:
        processes.pop(0).wait(240)
        time.sleep(0.1)
    logger.info("Exec maya repath on {}".format(file_path))
    processes.append(run_script_with_mayapy(MAYAPY[2018], repath_maya.__file__,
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


def repath_text_file(file_path):
    """
    :param replacements: dict of (file position, iterable replacements (old, new))
    """
    import codecs
    import re
    import tempfile
    logger.info("Exec text repath on {}".format(file_path))

    if sys.platform == "win32":
        matcher = re.compile(r"([a-zA-Z]:([\\/]+)|\$)"
                             r"(\w[\w&=\-. \[\]]*[\\/]+)+"
                             r"\w[\w& =#\-]+[\w&.#\-\[\]%]*\w(\.\w+)?")
    else:
        raise NotImplementedError("Replacer for {} was not implemented".format(sys.platform))

    ext = os.path.splitext(file_path)[-1]
    tmp_file = tempfile.NamedTemporaryFile(suffix=ext, delete=False).name
    with codecs.open(file_path, "r", "latin1") as src,\
            codecs.open(tmp_file, "w", "latin1") as dst:
        for line in src:
            if '/' in line or '\\' in line:
                replacements = []
                for match in matcher.finditer(line):
                    path = match.group()
                    replacements.append((path, path.replace('P:', 'M:')))
                for old_path, new_path in replacements:
                    line = line.replace(old_path, new_path)
            dst.write(line)
    shutil.move(tmp_file, file_path)
    time.sleep(0.01)


def walk_files(directory):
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
                if ".rvs" in name or "=" in name:
                    continue
                if name.startswith('.'):
                    continue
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


def main(working_dir):
    import time
    from smks_studio.utils.file import file_modification_date
    from kabaret.flow.value_store import MemoryValueStore
    from kabaret.flow.object import Root
    from smks_studio.flow.common.file.reversion_file import ReversionSystem
    i = 0

    logger.setLevel(logging.INFO)
    handler = logging.FileHandler("%s_%s.log" % (getpass.getuser(), int(time.time())))
    logger.addHandler(handler)
    handler = logging.StreamHandler(sys.stdout)
    logger.addHandler(handler)

    # TODO: make it work with Versa
    root = Root(MemoryValueStore())
    rvs_client = ReversionSystem(root, "reversion")

    for root, files in walk_files(working_dir):
        logger.info("Walking on {}".format(root))
        for file in files:
            if '=' in file:
                continue
            if '.0' in file:
                continue
            file_path = os.path.abspath(os.path.join(root, file))
            ext = os.path.splitext(file)[-1]
            if ext in (".ma", ".vrak", ".nk"):
                if time.time() - file_modification_date(file_path) < 800000:
                    continue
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
                if 'banks' in file_path:
                    if rvs_client.is_versioned(file_path):
                        if rvs_client.can_publish(file_path)[0]:
                            logger.info("Publish {}".format(file_path))
                            rvs_client.publish(file_path, "REPATH", True)
            i += 1


if __name__ == '__main__':
    main(".")
