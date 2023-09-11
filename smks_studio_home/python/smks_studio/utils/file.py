"""
Utils to manipulate files and paths
"""

import fnmatch
import glob
import logging
import os
import re
import shutil
import stat
import sys

IMG_EXTS = ['.tiff', '.tif', '.exr', '.jpeg', '.jpg', '.png', '.tx', '.ico']
VID_EXTS = ['.mp4', '.avi', '.mov', '.mkv', '.webm']
AUD_EXTS = ['.mp3', '.wav', '.flac', '.aac']


REPLACE_IF_EXISTS = 1
UPDATE_IF_EXISTS = 2
RENAME_IF_EXISTS = 3
SKIP_IF_EXISTS = 4
ENV_VAR_MATCHER = None  # type: None|re.Pattern
PATH_MATCHER = None  # type: None|re.Pattern
FFMPEG_PATTERN_MATCHER = None  # type: None|re.Pattern

DRIVE_TO_SERVER = {
    "M:": "fs04.supamonks.lan",
    "P:": "supafileserver.supamonks.lan",
    "L:": "fs04.supamonks.lan",
    "I:": "supafileserver.supamonks.lan"
}

DRIVE_TO_SERVER_PATH = {
    "M:": "/data/SMKS_SITE/WORKING",
    "P:": "/data/SMKS_SITE/WORKING",
    "L:": "/data/SMKS_SITE/SUPALIB",
    "I:": "/data/SMKS_SITE/IT"
}

LOGGER = logging.getLogger("kabaret.smks_studio.file")


def touch(file):
    try:
        from pathlib import Path
    except ImportError:
        LOGGER.debug("Cannot touch file with {}:{}".format(sys.executable, sys.version))
    else:
        Path(file).touch()


def map_path_to_smks_server(path):
    for drive, server_path in DRIVE_TO_SERVER_PATH.items():
        if drive.startswith(drive):
            path = path.replace(drive, server_path, 1)
            break
    return path.replace("\\", "/")


def is_image(file):
    """
    Check if the given file is an image by checking the extension
    :param (str) file: File name with its extension
    :return: True if the file is an image
    :rtype: bool
    """
    return any(file[-6:].lower().endswith(ext) for ext in IMG_EXTS)


def is_video(file):
    return any(file[-6:].lower().endswith(ext) for ext in VID_EXTS)


def is_audio(file):
    return any(file[-6:].lower().endswith(ext) for ext in AUD_EXTS)


def _void_progress_visitor(progress, message, *args):
    return True


def _void_logger(message):
    pass


def url_to_path(url):
    try:
        import urllib.request as urllib
    except ImportError:
        import urllib
    return urllib.url2pathname(url.replace('file:', ''))


def file_creation_date(path):
    """
    http://stackoverflow.com/a/39501288/1709587
    """

    import os
    import platform

    if not os.path.exists(path):
        return 0
    if platform.system() == 'Windows':
        return os.path.getctime(path)
    else:
        stat = os.stat(path)
        try:
            return stat.st_birthtime  # Unix
        except AttributeError:
            return stat.st_ctime


def file_modification_date(path):
    """
    http://stackoverflow.com/a/39501288/1709587
    return time in seconds
    """

    import os
    import platform

    if not os.path.exists(path):
        return 0
    if platform.system() == 'Windows':
        return os.path.getmtime(path)
    else:
        stat = os.stat(path)
        return stat.st_mtime


def file_author(path):
    """
    http://stackoverflow.com/a/39501288/1709587
    """

    import os
    import platform

    if not os.path.exists(path):
        return ""
    if platform.system() == 'Windows':
        raise NotImplementedError("Not implemented for windows")
    else:
        import pwd
        stat = os.stat(path)
        return pwd.getpwuid(stat.st_uid).pw_name


def file_size(path):
    """
    http://stackoverflow.com/a/39501288/1709587
    return size in bytes
    """

    import os
    import platform

    if not os.path.exists(path):
        return 0
    if platform.system() == 'Windows':
        return os.path.getsize(path)
    else:
        stat = os.stat(path)
        return stat.st_size


def copy_file(source, destination, destination_name='',
              if_exists_behavior=REPLACE_IF_EXISTS, logger=None,
              ensure_dir_exists=True, skip_pattern=None,
              update_date=True):
    """
    Copy a source file into a folder

    :param (str) source: Source path
    :param (str) destination: Destination folder/file path
    :param (str) destination_name: Optional destination file name (otherwise it will take the source file name)
    :param (int) if_exists_behavior: REPLACE_IF_EXISTS, UPDATE_IF_EXISTS, RENAME_IF_EXISTS : Behavior if the folder already exists
    :param logger: Function that permit to treat messages
    :param ensure_dir_exists:
    :param (str) skip_pattern: fnmatch pattern which will skip file copy
    :param bool update_date: if True, the current date is set to the destination
    :return: Destination file
    """
    import shutil
    import os

    if logger is None:
        logger = _void_logger

    if os.path.isdir(destination):
        if not destination_name:
            destination_name = os.path.basename(source)
        destination_folder = destination
        destination = os.path.join(destination, destination_name)
    else:
        destination_folder = os.path.dirname(destination)
    tmp_file = ""

    do_it = False
    if os.path.exists(destination):
        if if_exists_behavior == REPLACE_IF_EXISTS:
            do_it = True
            os.remove(destination)
        elif if_exists_behavior == UPDATE_IF_EXISTS:
            if file_modification_date(source) - file_modification_date(destination) > 50:
                do_it = True
                tmp_file = destination + ".old"
                shutil.move(destination, tmp_file)
        elif if_exists_behavior == RENAME_IF_EXISTS:
            destination_name = "%d_" + destination_name
            i = 2
            while os.path.exists(os.path.join(destination_folder, destination_name % i)):
                i = i + 1
            do_it = True
    else:
        do_it = True

    if do_it:
        logger("Copying %s -> %s" % (os.path.abspath(source), os.path.abspath(destination)))
        if ensure_dir_exists:
            try:
                os.makedirs(destination_folder)
            except OSError:
                pass

        if not skip_pattern or not fnmatch.fnmatch(os.path.basename(source), skip_pattern):
            with open(destination, 'w'):
                pass
            shutil.copy2(source, destination)
            if update_date:
                touch(destination)
        if tmp_file and os.path.isfile(tmp_file):
            os.remove(tmp_file)
    else:
        logger("Skipping Copy of %s -> %s" % (os.path.abspath(source), os.path.abspath(destination)))
    return destination


def list_files_for_copy(
        source, destination_folder, if_exists_behavior=REPLACE_IF_EXISTS, skip_pattern=None
):
    to_copy = []

    if skip_pattern:
        skip_patterns = skip_pattern.split(',') if skip_pattern else []
        skip_match = lambda name: any(fnmatch.fnmatch(name, pattern) for pattern in skip_patterns)
    else:
        skip_match = lambda name: False

    for root, dirs, files in os.walk(source):
        for dir in dirs:
            if skip_match(dir):
                dirs.remove(dir)

        relative_dir = os.path.relpath(root, source)
        if relative_dir == '.':
            relative_dir = ''
            new_root = destination_folder
        else:
            new_root = os.path.join(destination_folder, relative_dir)

        do_it = False
        if if_exists_behavior != REPLACE_IF_EXISTS and os.path.exists(new_root):
            if if_exists_behavior == UPDATE_IF_EXISTS:
                do_it = True
            elif if_exists_behavior == RENAME_IF_EXISTS:
                new_root_name = relative_dir + "_%d" if relative_dir else "%d"
                i = 2
                while os.path.exists(os.path.join(destination_folder, new_root_name % i)):
                    i = i + 1
                do_it = True
        else:
            try:
                os.makedirs(new_root)
            except OSError:
                pass
            do_it = True
        if do_it:
            to_copy += [
                (os.path.join(root, file), os.path.join(new_root, file))
                for file in files
                if not skip_match(file)
            ]
    return to_copy


def copy_folder(
        source, destination_folder, destination_name=None,
        if_exists_behavior=REPLACE_IF_EXISTS,
        logger=None, include_pattern=None, skip_pattern=None, update_date=True,
        copy_visitor=None, copied_result=None
    ):
    """
    Copy a source folder with all its files to a destination folder

    :param (str) source: Source folder path
    :param (str) destination_folder: Destination folder path
    :param (str) destination_name: Optional additional folder
    :param (int) if_exists_behavior: Behavior if the folder already exists
    :param update_date: if True the current date is set to the new files
    :param logger: Logger
    :param skip_pattern: (NOT IMPLEMENTED) fnmatch pattern which will skip file copy
    :param (None|(float, str, str)->bool) copy_visitor: if not None, this function is called for each file to copy.
    The function should take as parameter, a progression (between 0 and 1), the source file and the destination file.
    this function should return a boolean, if it returns False, the given file will be skipped, you can use it to skip
    files or to override copy behavior
    :param (None|list) copied_result: if not None, this list is filled with copied files
    :return: Destination folder
    """
    import os

    if logger is None:
        logger = _void_logger

    if copy_visitor is None:
        copy_visitor = _void_progress_visitor

    if destination_name is not None:
        destination_folder = os.path.join(destination_folder, destination_name)

    to_copy = sorted(list_files_for_copy(source, destination_folder, if_exists_behavior=if_exists_behavior))
    errors = []
    include_matcher = None

    if include_pattern:
        include_pattern = ffmpeg_pattern_matcher().sub(r"(\\d+)", re.escape(include_pattern))
        include_pattern = re.sub(r"#+", r"(\\d+)", include_pattern)
        include_pattern = include_pattern.replace(r"\*", r"\w*")
        include_matcher = re.compile(include_pattern)

    if copied_result is None:
        copied_result = []

    for j, copy_files in enumerate(sorted(to_copy, key=lambda x: x[0])):
        src_file, dest_file = copy_files
        if not include_matcher or include_matcher.match(os.path.basename(src_file)):
            logger("Copy %s \nprogress:%s" % (src_file, str(100 * (j + 1) / len(to_copy))))
            if copy_visitor((j + 1) / len(to_copy), src_file, dest_file):
                try:
                    copy_file(
                        src_file, dest_file, if_exists_behavior=if_exists_behavior,
                        update_date=update_date
                    )
                except Exception as e:
                    errors.append((src_file, e))
                else:
                    copied_result.append(dest_file)
    shutil.copystat(source, destination_folder)

    if errors:
        raise RuntimeError("Following errors happened:\n * {}".format(
            "\n * ".join("{}:{}".format(file, error) for file, error in errors)
        ))

    try:
        os.utime(destination_folder)
    except OSError:
        pass

    return destination_folder


def targeted_search_n_replace(path, replacements, result_buffer, progress_visitor=None):
    """
    Create new content by replacing file content according to the given replacements
    replacements should be a dict indexed with file positions for efficient search (if you don't have this information
    you can use a dict with only one key (0 for example)

    :param path: source file
    :param replacements: dict of (file position, iterable replacements (old, new))
    :param result_buffer: destination content, iterable list of new content texts (more efficient than a huge string)
    :param progress_visitor: optional callable visitor which will be called for sending the current state
    of the progress. Must accept two parameter (progression and message)
    """
    import re
    import codecs

    if progress_visitor is None:
        progress_visitor = _void_progress_visitor

    replacements_regex = dict()
    for position, replacements_set in replacements.items():
        replacements_regex[position] = [(re.compile(r'(?<!\w)%s(?!\w)' % re.escape(paths[0])), paths[1])
                                        for paths in replacements_set]

    replacements = sorted(replacements_regex.items(), key=lambda item: item[0])
    replace_iterator = iter(zip(replacements, replacements[1:] + [None]))
    current_replacement, next_replacement = next(replace_iterator)

    step = 1
    end = len(replacements)

    current_buffer = []
    process = False
    with codecs.open(path, "rb", "latin1") as fp:
        while 1:
            data = fp.read(1)
            if not data:
                break
            if not ord(data):
                raise RuntimeError("Cannot decode %s" % path)
            try:
                data.encode('ascii')  # from binary to text
                if ord(data) < 30 or ord(data) > 170:
                    raise UnicodeError(data)
            except UnicodeError:
                current_text = ''.join(current_buffer)
                current_buffer = []
                process = True
            else:
                if '\n' in data:
                    lines = data.split('\n', 1)
                    current_buffer.append(lines[0] + '\n')
                    current_text = ''.join(current_buffer)
                    current_buffer = [lines[1]]
                    process = True
                else:
                    current_buffer.append(data)
                data = ''
            if process:
                for pattern, new_path in current_replacement[1]:
                    current_text = pattern.sub(new_path, current_text)

                while next_replacement and fp.tell() >= next_replacement[0]:
                    try:
                        current_replacement, next_replacement = next(replace_iterator)
                        step += 1
                    except StopIteration:
                        break

                    message = '\n'.join('%s -> %s' % replacement for replacement in current_replacement[1])
                    progress_visitor((step * 100) / end,  "Current replacement:\n%s" % message)
                    for pattern, new_path in current_replacement[1]:
                        current_text = pattern.sub(new_path, current_text)

                result_buffer.append(current_text)
                process = False
            if data:
                result_buffer.append(data)

        if current_buffer:
            current_text = ''.join(current_buffer).strip()
            for pattern, new_path in current_replacement[1]:
                current_text = pattern.sub(new_path, current_text)
            for current_replacement, next_replacement in replace_iterator:
                for pattern, new_path in current_replacement[1]:
                    current_text = pattern.sub(new_path, current_text)
            result_buffer.append(current_text)


def find_frame_range(path):

    import os
    import re

    matcher = seq_matcher()

    first, last = -1, -1
    base = os.path.basename(path)
    if not path.endswith('mov') and not path.endswith('avi'):
        directory = os.path.dirname(path)
        if not os.path.isdir(directory):
            return base, path, first, last
        match = matcher.search(path)
        if match:
            pattern = matcher.sub(r'.(\\d+).', base)
            base = base.split(match.group(), 1)[0]
            frame_finder = re.compile(pattern)

            for file in os.listdir(directory):
                match = frame_finder.match(file)
                if match:
                    frame = int(match.group(1))
                    if frame > last or last < 0:
                        last = frame
                    if frame < first or first < 0:
                        first = frame
    return base, path, first, last


SEQ_MATCHER = None


def seq_matcher():
    import re

    global SEQ_MATCHER
    if not SEQ_MATCHER:
        SEQ_MATCHER = re.compile(r'(\_|\.)(#+|%\dd|\d+)\.')
    return SEQ_MATCHER


def get_nuke_sequence_pattern(frame_path):
    matcher = seq_matcher()
    match = matcher.search(frame_path)
    if match:
        frame_str = match.group(2)
        return matcher.sub(r'%s%s.' % (match.group(1), '#' * len(frame_str)), frame_path)
    return frame_path


def get_wildcard_sequence_pattern(frame_path):
    """
    :return: a wildcard pattern which retrieve all frames/images similar to the given path

        .. code-block: python
            print(get_sequence_pattern("my/sequence/path/frame.001.png"))
            # result: my/sequence/path/frame.*.png

        see https://docs.python.org/3/library/fnmatch.html
    :rtype: str
    """
    matcher = seq_matcher()
    return matcher.sub(r'*.', frame_path)


def get_ffmpeg_sequence_pattern(frame_path):
    """
    This function make a pattern from a image path which can be used by ffmpeg
    to retrieve the sequence
    :return: a pattern path which retrieve all frames/images similar to the given path

        .. code-block: python
            print(get_sequence_pattern("my/sequence/path/frame.001.png"))
            # result: my/sequence/path/frame.%03d.png

    :rtype: str
    """
    matcher = seq_matcher()
    match = matcher.search(frame_path)
    if match:
        frame_str = match.group(2)
        return matcher.sub(r'%s%s.' % (match.group(1), '%%0%dd' % len(frame_str)), frame_path)
    return frame_path


def get_resolve_sequence_path(frame_path, first_frame, last_frame):
    """
    This function make a pattern from a image path which can be used by ffmpeg
    to retrieve the sequence
    :return: a pattern path which retrieve all frames/images similar to the given path

        .. code-block: python
            print(get_sequence_pattern("my/sequence/path/frame.001.png"))
            # result: my/sequence/path/frame.%03d.png

    :rtype: str
    """
    matcher = seq_matcher()
    match = matcher.search(frame_path)
    if match:
        return matcher.sub("{}{}.".format(match.group(1), "[{}-{}]".format(first_frame, last_frame)), frame_path)
    return frame_path


def ffmpeg_sequence_pattern_to_regex(ffmpeg_pattern):
    """
    Converts a ffmpeg sequence pattern into a regular expression
    Ex: frame.%04d.exr -> frame.[0-9]{4}.exr
    """
    return ffmpeg_pattern_matcher().sub(r"[0-9]{\1}", ffmpeg_pattern)


def get_sequence_glob_pattern(frame_path):
    matcher = seq_matcher()
    match = matcher.search(frame_path)
    if match:
        return matcher.sub(r'%s%s.' % (match.group(1), '*'), frame_path)
    return frame_path


def get_frame_id(frame_path):
    matcher = seq_matcher()
    match = matcher.search(frame_path)
    if match:
        return int(match.group(2))
    raise ValueError("Cannot find frame id")


def get_frame_id_and_padding(frame_path):
    matcher = seq_matcher()
    match = matcher.search(frame_path)
    if match:
        return int(match.group(2)), len(match.group(2))
    raise ValueError("Cannot find frame id")


def compute_frame_path(frame_pattern, frame_number):
    if '%0' in frame_pattern:
        return frame_pattern % int(frame_number)
    frame_number = str(frame_number)
    if '#' in frame_pattern:
        return re.sub(r'#+', frame_number, frame_pattern)
    if '*' in frame_pattern:
        return frame_pattern.replace('*', frame_number)
    raise ValueError("Cannot compute frame {} in pattern {}".format(frame_number, frame_pattern))


def find_frame_file(frame_pattern):
    directory = os.path.dirname(frame_pattern)
    if not os.path.isdir(directory):
        return None

    frame_pattern = os.path.basename(frame_pattern)
    if '%0' in frame_pattern:
        frame_pattern = ffmpeg_pattern_matcher().sub("*", frame_pattern)
    if '#' in frame_pattern:
        frame_pattern = re.sub(r'#+', "*", frame_pattern)
    for item in os.listdir(directory):
        if fnmatch.fnmatch(item, frame_pattern):
            return os.path.join(directory, item)
    return None


def get_app_data_folder(subfolder=''):
    import platform

    system = platform.system().lower()
    if 'win' in system:
        folders = [os.environ['APPDATA'], os.environ['PROGRAMDATA'], os.environ['LOCALAPPDATA']]
    else:
        folders = ['/usr/share', os.path.expanduser('~/.config'),
                   os.path.expanduser('~'), os.path.expanduser('~/.local/share')]
    for f in folders:
        folder = os.path.join(f, subfolder)
        if os.path.exists(folder):
            return folder

    folder = os.path.join(folders[0], subfolder)
    try:
        os.makedirs(folder)
    except OSError:
        pass
    return folder


def find_program_folder(sub_folder):
    """
    Seek the sub_folder into some folder intended for softwares.
    For now at supamonks it should into one of these:
    C:/software, C:/, D:/, Windows program folders, I:/bin

    :param sub_folder:
    :return: if a folder is found, return its path, empty string otherwise
    """
    import platform

    system = platform.system().lower()
    if 'win' in system:
        folders = [
            "C:\\software", "D:\\", "C:\\", os.environ["PROGRAMFILES"],
            os.environ["PROGRAMDATA"], os.environ["PROGRAMFILES(X86)"], "I:\\bin"
        ]
    else:
        raise NotImplementedError("Not implemented this OS")

    for f in folders:
        folder = os.path.join(f, sub_folder)
        if os.path.exists(folder):
            return folder
    return ""


def open_file_manager(filepath):
    import subprocess
    import platform

    system = platform.system().lower()

    path = os.path.abspath(filepath)
    while path and not os.path.exists(path):
        path = os.path.dirname(path)
        if path == os.path.dirname(path):
            path = ''
            break

    if 'win' in system:
        if os.path.isfile(path):
            args = ["explorer", '/select,%s' % path]
        else:
            args = ["explorer", path]
        return subprocess.Popen(args)
    else:
        raise NotImplementedError("Not implemented for other OS")


def make_smart_path(path, environ=None, path_key_suffix="_PATH"):
    """
    Replaces some parts of the path with matching environment variables (with $)

    Example:
    path = "P:/all_projects/YoloProject/my_asset.ma"
    env = {"PROJECTS_ROOT_PATH": "P:/all_projects", "PROJECT_BASENAME_PATH": "YoloProject"}
    smart_path = make_smart_path(path, env)
    print(smart_path)  >>> "$PROJECT_ROOT_PATH/$PROJECT_BASENAME_PATH/my_asset.ma"

    :param path:
    :param environ: Environment dict if None it will use current system environment (os.environ)
    :param path_key_suffix: Suffix of the environment variables to use for the reformatted path
    :return: Reformatted path
    :rtype: str
    """
    import logging
    if environ is None:
        environ = os.environ
    path = path.replace('\\', '/')
    # if we need relatif path with variables :
    # env_paths = []
    # for key, value in environ.items():
    #     if key.endswith(path_key_suffix) and os.path.isdir(value):
    #         env_paths.append((key, value))

    # for key, value in sorted(env_paths, key=lambda x: -len(x[1])):
    # path = path.replace(value.replace('\\', '/') + '/', "$%s/" % key)
    logging.getLogger("kabaret.smks_studio.file").debug(
        "WARNING: obsolete call of make_smart_path")
    return path


def resolve_smart_path(path, environ=None, path_key_suffix="_PATH"):
    """
    Resolve variables of the path using matching environment variable

    Example:
    path = "$PROJECTS_ROOT_PATH/$PROJECT_BASENAME_PATH/my_asset.ma"
    env = {"PROJECTS_ROOT_PATH": "P:/all_projects", "PROJECT_BASENAME_PATH": "YoloProject"}
    real_path = resolve_smart_path(path, env)
    print(smart_path)  >>> "P:/all_projects/YoloProject/my_asset.ma"

    :param path:
    :param environ: Environment dict if None it will use current system environment (os.environ)
    :param path_key_suffix: Suffix of the environment variables to use for the reformatted path.
    :return: Reformatted path
    :rtype: str
    """
    if environ is None:
        environ = os.environ
    path = path.replace('\\', '/')
    env_paths = []
    for key, value in environ.items():
        if key.endswith(path_key_suffix) and os.path.isdir(value):
            env_paths.append((key, value.replace('\\', '/')))

    for key, value in sorted(env_paths, key=lambda x: -len(x[1])):
        path = path.replace("$%s/" % key, value + '/')
    return path


def compute_smart_path(path, environ=None):
    import re
    global ENV_VAR_MATCHER

    if environ is None:
        environ = os.environ

    if not ENV_VAR_MATCHER:
        ENV_VAR_MATCHER = re.compile(r'\$([\w\d]+)(\\|/)')
    for match in ENV_VAR_MATCHER.findall(path):
        var_name = match[0]
        if var_name in environ:
            path = path.replace('$%s' % var_name, environ[var_name])
    return path


def path_matcher():
    global PATH_MATCHER

    if not PATH_MATCHER:
        PATH_MATCHER = re.compile(r"((http)?[a-zA-Z]:([\\/]+)|\$)"  # disk or env variable C:/$(machin) or http
                                  r"(\w[\w&=\-. \[\]~]*[\\/]+)+"  # path parts loul/coucou
                                  r"\w[\w& =#\-]+[\w&.#\-\[\]%]*\w(\.\w+)?")  # filename VALID=coucou.txt
    return PATH_MATCHER


def ffmpeg_pattern_matcher():
    global FFMPEG_PATTERN_MATCHER

    if not FFMPEG_PATTERN_MATCHER:
        FFMPEG_PATTERN_MATCHER = re.compile(r"%0(\d+)d")
    return FFMPEG_PATTERN_MATCHER


def replace_path(text, replacement):
    return path_matcher().sub(replacement, text)


def find_path(text):
    match = path_matcher().search(text)
    if match:
        return match.group()
    return match


def find_common_dirs(files, depth_lower_limit=3):
    """
    find common folders among given files, for example:
     * assets/textures/yolo/image1.png
     * assets/textures/toto/image2.png
     * assets/textures/foo/image3.png
    will return assets/textures

    :param files:
    :param depth_lower_limit: find common dirs which depth is at least depth_limit
        (ex: depth_lower_limit=3, P:/KABARET_PROJECTS/TED will not be returned but
        P:/KABARET_PROJECTS/TED/banks will be)
    :return:
    """
    import os
    dirs = []

    for file in files:
        if len(file) > 1:
            dirs.append(os.path.dirname(file))

    roots = set()
    for dir in dirs:
        current_root = ''
        for dir2 in dirs:
            if dir2 == dir:
                continue
            dir2_parts = dir2.split('/')
            dir2_root = dir2_parts[0]
            for part in dir2_parts[1:]:
                if not dir.startswith(dir2_root):
                    break
                dir2_root += '/%s' % part
            if dir2_root.count('/') <= depth_lower_limit:
                continue
            dir2_root = dir2_root.rsplit('/', 1)[0]

            if len(dir2_root) > len(current_root):
                current_root = dir2_root
        roots.add(current_root or os.path.dirname(dir))
    roots = sorted(list(roots), key=lambda x: len(x))

    commons = []
    for root in roots:
        ok = True
        for existing in commons:
            if existing + '/' in root:
                ok = False
                break
        if ok:
            commons.append(root)
    return commons


def get_user_folder(folder=""):
    try:
        user_path = os.environ["USERPROFILE"]
    except KeyError:
        user_path = os.path.expanduser('~')
    return os.path.join(user_path, folder)


def get_user_disk():
    try:
        user_path = os.environ["USERPROFILE"]
    except KeyError:
        user_path = os.path.expanduser('~')
    return os.path.splitdrive(user_path)[0]


def handle_rmtree_error(func, path, exc_info):
    """
    callback to pass to shutil.rmtree if a file failed to be removed
    it will try to remove it with other ways and if it fails, it will
    log a warning to "kabaret.smks_studio.file" logger
    """

    new_path = os.path.join(os.path.dirname(path), "__to_trash__")
    logger = logging.getLogger("kabaret.smks_studio.file")

    try:
        os.rename(path, new_path)
    except OSError as e:
        logger.debug("{}: {}".format(new_path, e))
    else:
        path = new_path
    try:
        os.remove(new_path)
    except OSError as e:
        logger.debug("{}: {}".format(new_path, e))
    else:
        return

    if os.path.exists(path):
        try:
            os.chmod(path, stat.S_IRWXU)
            os.remove(path)
        except OSError as e:
            logging.getLogger("kabaret.smks_studio.file").warning("{}: {}".format(path, e))
