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


def copy_file(source, destination_folder, destination_name='', force=True, logger=lambda message: None):
    import shutil
    import os

    if not destination_name:
        destination_name = os.path.basename(source)
    destination = os.path.join(destination_folder, destination_name)
    do_it = False
    if force or not os.path.exists(destination):
        do_it = True
    elif file_modification_date(source) > file_modification_date(destination):
        do_it = True

    if do_it:
        logger("Copying %s -> %s" % (os.path.abspath(source), os.path.abspath(destination)))
        shutil.copyfile(source, destination)
    else:
        pass
        logger("Skipping Copy of %s -> %s" % (os.path.abspath(source), os.path.abspath(destination)))
    return destination


def copy_folder(source, destination_folder, destination_name='', force=True, logger=lambda message: None):
    import os

    if not destination_name:
        destination_name = os.path.basename(source)
    destination_folder = os.path.join(destination_folder, destination_name)
    for root, dirs, files in os.walk(source):
        new_root = os.path.join(destination_folder, os.path.relpath(root, source))
        logger("Copying %s -> %s (%d files)" % (os.path.abspath(root), os.path.abspath(new_root), len(files)))
        logger("\tRoot: %s, Relative Dir: %s" % (os.path.abspath(root), os.path.relpath(root, source)))
        try:
            os.makedirs(new_root)
        except OSError as e:
            pass
        for file in files:
            copy_file(os.path.join(root, file), new_root, file, force, logger)
    return destination_folder


def targeted_search_n_replace(path, replacements, content_buffer):
    import re
    replacements_regex = dict()
    for position, replacements_set in replacements.items():
        replacements_regex[position] = [(re.compile(r'(?<!\w)' + paths[0] + r'(?!\w)'), paths[1]) for paths in replacements_set]
    replacements = sorted(replacements_regex.items(), key=lambda item: item[0])
    replace_iterator = iter(zip(replacements, replacements[1:] + [None]))
    current_replacement, next_replacement = replace_iterator.next()

    current_content = []
    process = False

    with open(path, "rb") as fp:
        while 1:
            data = fp.read(1)
            if not data:
                break
            try:
                data.encode('ascii')  # from binary to text
                if ord(data) < 30 or ord(data) > 170:
                    raise UnicodeError(data)
            except UnicodeError:
                current_text = ''.join(current_content)
                current_content = []
                process = True
            else:
                if '\n' in data:
                    lines = data.split('\n', 1)
                    current_content.append(lines[0] + '\n')
                    current_text = ''.join(current_content)
                    current_content = [lines[1]]
                    process = True
                else:
                    current_content.append(data)
                data = ''
            if process:
                for pattern, new_path in current_replacement[1]:
                    try:
                        current_text = pattern.sub(new_path, current_text)
                    except Exception:
                        raise
                while next_replacement and fp.tell() >= next_replacement[0]:
                    try:
                        current_replacement, next_replacement = replace_iterator.next()
                    except StopIteration:
                        break
                    yield fp.tell(), current_replacement
                    for pattern, new_path in current_replacement[1]:
                        current_text = current_text.replace(pattern, new_path)
                content_buffer.append(current_text)
                process = False
            if data:
                content_buffer.append(data)

        if current_content:
            current_text = ''.join(current_content).strip()
            for pattern, new_path in current_replacement[1]:
                current_text = current_text.replace(pattern, new_path)
            for current_replacement, next_replacement in replace_iterator:
                for pattern, new_path in current_replacement[1]:
                    current_text = current_text.replace(pattern, new_path)
            content_buffer.append(current_text)

