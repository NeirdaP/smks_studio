
import os, sys
import getpass
import shutil

import reversion3.client


def wild_import(py_filename, raise_on_fail=True):
    path, name = os.path.split(py_filename)
    py_name = str(name.split('.',1)[0])
    if path in sys.path:
        try:
            mod = __import__(py_name)
        except:
            if raise_on_fail:
                raise
            mod = None
    else:
        sys.path.insert(0, path)
        try:
            mod = __import__(py_name)
        except:
            if raise_on_fail:
                raise
            mod = None
        if sys.path[0] == path:
            sys.path.pop(0)
    return mod

def me(messager):
    return getpass.getuser()

def get_rvs(path, messager):
    rvs_client = reversion3.client.Client(user=me(messager))
    rvs_client.set_path(path)
    return rvs_client

def get_locked(path, messager):
    '''Returns (bool:locked, str_or_None:by_login, bool:is_reversionned)'''
    rvs = get_rvs(path, messager)
    if not rvs.is_reversionned:
        return False, None, False

    locker = rvs.get_locker(force_read=True)
    return locker is not None, locker, True


def ensure_reversionned(path, messager):
    '''
    Add path to reversion if not yet done.
    If added to reversion, the HEAD version is also validated.
    '''
    rvs = get_rvs(path, messager)
    if rvs.is_reversionned:
        return
    messager('Adding path to reversion: %r' % (path,))
    rvs.add_to_reversion()
    messager('Validating HEAD revision...')
    msg, ok = rvs.validate_version(rvs.HEAD)
    if not ok:
        raise Exception('Error adding to reversion (set VALID to HEAD): %s' % (msg,))
    else:
        messager('Validated.')
    
    import time
    messager('++++++ SLEEPING TO LET THE SERVER KOOL DOWN +++++')
    time.sleep(1)
    messager('Ok, slept enough...')

def get_at_version(path, version, messager):
    '''
    Returns the given reversionned path at the given version.
    Path should not contain a version.
    It is not checked as reversionned.
    '''
    messager('Getting path at version: %s, %s' % (path, version))
    d, b = os.path.split(path)
    return '/'.join((d, '%s=%s' % (version, b)))


def get_in_repo(path, messager):
    '''
    Returns the given path in the repository
    '''
    messager('Converting path to repo path: %s' % (path,))
    return path.replace('\\', '/').replace('/WORK/', '/SYSTEM/RVS/REPO/')


def ensure_dir_exists(path, add_to_reversion, messager):
    if os.path.exists(path):
        if not os.path.isdir(path):
            msg = 'Directory path exists but is not a directory: %r' % (path,)
            messager(msg)
            raise Exception(msg)
        messager('Directory Exists: %r' % (path,))
        return
    
    messager('Creating Directory %r' % (path,))
    os.makedirs(path)


def ensure_file_exists(path, add_to_reversion, messager):
    messager('Ensure File Exists: %r' % (path,))
    if os.path.exists(path):
        messager('File already exists: %r' % (path,))
        if add_to_reversion:
            ensure_reversionned(path, messager)
        return False
    
    dirname = os.path.dirname(path)
    if not os.path.exists(dirname):
        messager('Creating folder for %r' % (path,))
        os.makedirs(dirname)
    
    messager('Creating file %r' % (path,))
    with open(path, 'w') as fh:
        fh.write('# %r File initialization: %r' % (__name__, path))
    
    if add_to_reversion:
        ensure_reversionned(path, messager)
    return True


def ensure_file_content(path, content, add_to_reversion, force=False):
    if not os.path.exists(path):
        dirname = os.path.dirname(path)
        if not os.path.exists(dirname):
            os.makedirs(dirname)

    write = False
    if force:
        write = True
    else:
        try:
            with open(path) as fh:
                if not fh.readline():
                    raise Exception("Empty File")
        except Exception:
            write = True

    if write:
        with open(path, 'w') as fh:
            fh.write(content)

    if add_to_reversion:
        ensure_reversionned(path, lambda message: '')

    
def can_write(path, create_parent, messager):
    '''
    Return bool, why_str
    The why_str contains a user readable reason why bool is False, and None if bool is True.
    
    If the create_parent argument is True and the parent folder does not exists, it is created. 
    '''
    if not os.path.exists(path):
        dirname = os.path.dirname(path)
        if os.path.exists(dirname):
            return True, None
        if create_parent:
            os.makedirs(dirname)
            return True, None
        return False, 'Parent directory does not exists.'
    locked, locker, is_rvsed = get_locked(path, messager)
    if not locked:
        return True, None
    allowed = locker == me(messager)
    return allowed, allowed and None or ('Locked by '+locker)

def save_to_file(path, lines, messager):
    messager('Saving Content to file %r' % (path,))
    allowed, why = can_write(path, create_parent=True, messager=messager)
    if not allowed:
        raise Exception('Could not write to file %r: %s' % (path, why))
    
    with open(path, 'w') as fh:
        fh.write('\n'.join(lines))


def publish_file(path, message, also_validate, messager):
    '''
    Returns error_message, succeeded
    '''
    if also_validate:
        message += '\nversion=VALIDATE'
        
    messager('Publishing File %r' % (path,))
    rvs = get_rvs(path, messager)
    
    if not rvs.is_reversionned:
        messager('Cannot publish unreversionned file %r' % (path,))
        try:
            ensure_reversionned(path, messager)
        except Exception as err:
            return 'Error Adding to reversion for first publish: %s' % (err,), False
        else:
            return None, True
    msg, ok = rvs.publish(message)
    return msg, ok


def copy_file_and_publish(src, dst, publish_message, also_validate, messager):
    '''Returns True if the file was copied and published successfully.'''
    messager('Copy %r -> %r' % (src, dst))
    allowed, why = can_write(dst, create_parent=True, messager=messager)
    if not allowed:
        messager('Cannot copy: '+why)
        return False
    shutil.copyfile(src, dst)
    msg, ok = publish_file(dst, publish_message, also_validate, messager)
    if not ok:
        messager('ERROR: '+msg)
        return False
    return True


def trash_file(path, messager):
    messager('Publishing File %r' % (path,))
    rvs = get_rvs(path, messager)

    if not rvs.is_reversionned:
        messager('Cannot publish unreversionned file %r' % (path,))
        try:
            ensure_reversionned(path, messager)
        except Exception as err:
            return 'Error Adding to reversion for first publish: %s' % (err,), False
        else:
            return None, True
    msg, ok = rvs.trash()
    return msg, ok


def filter_func(client, _versions):
    return [v for v in _versions if not client.is_dynamic_versions(v)]


def get_user_versions(path, messager):
    '''
    Returns a list of existing versions on the given named.
    If user_only, the automatic version (CURR, WORK,...) will 
    not be part of the returned list.
    '''
    client = get_rvs(path, messager)
    if not client.is_reversionned:
        return []
    
    entries = client.get_entries(public_only=True, progress=None)
    versions = []

    for e in entries:
        versions.extend(filter_func(client, e.vers))
    return versions


def ensure_folder_usable(path):
    import time
    import datetime

    sleep_time = 0
    max_time = 5
    error = None
    check_file = os.path.join(path, '.' + os.path.basename(path))
    while sleep_time < max_time:
        try:
            with open(check_file, 'w') as fp:
                fp.write(datetime.datetime.now().isoformat().replace('T', ' '))
        except (OSError, IOError) as e:
            time.sleep(0.5)
            sleep_time = sleep_time + 0.5
            error = e
        else:
            break
    if not os.path.isfile(check_file):
        raise RuntimeError("Cannot use %r: %s" % (path, str(error)))


def ensure_folder_version_exists(path, version, messager):
    '''
    Ensures path is under reversion and has a version 'version'
    
    Grab empty the folder and publish it with version 'version' if
    the version does not exists yet.
    
    If vesion is a string containing 'version:', it considered
    as the publish message to create the version.

    (NB: the version will be validated if you use "VALIDATE" in the publish message)

    '''
    import time

    # the folder must exists before ensuring rvs:
    if not os.path.exists(path):
        messager('Creating Folder: %s' % (path,))
        os.makedirs(path)
    ensure_reversionned(path, messager)

    messager("Waiting for server acknowledgement")
    time.sleep(1)

    versions = []
    if 'version:' in version:
        rev_message = version
        for version in version.split('version:')[1:]:
            versions.append(version.split('\n')[0].strip().replace(' ', '_'))
    else:
        rev_message = 'Organ created version:%s' % (version,)
        versions.append(version)

    client = get_rvs(path, messager)

    existing_versions = get_user_versions(path, messager)
    if any(version not in existing_versions for version in versions):
        err_msg, ok = client.grab_empty()
        if not ok:
            raise Exception('Error while Grabbing revision %r (empty=%r) of %r:\n%s' %
                            (
                                None, True, path, err_msg
                            )
                            )
        time.sleep(0.5)
        err_msg, ok = client.publish(rev_message)
        if not ok:
            raise Exception(err_msg)

    time.sleep(0.5)
    for version in versions:
        version_path = get_at_version(path, version, messager)
        ensure_folder_usable(version_path)

    versionned_path = get_at_version(path, versions[0], messager)

    while not os.path.exists(versionned_path):
        time.sleep(1)
    return versionned_path


def get_version_message(path, version, messager):
    '''
    Returns the publish message of the revision pointed by 'version'.
    If the version cannot be found, an empty string is returned.
    '''
    rvs = get_rvs(path, messager)
    if not rvs.is_reversionned:
        return ''
    rev_name = rvs.get_version_revision(version)
    try:
        message = rvs._get_revision_data(rev_name, 'message') # this should be public :/
    except Exception as err:
        messager('Warning: error getting revision message: %s' % (err,))
        message = ''
    messager('=> Message for version %r is: %s' % (version, message))
    return message


def set_version_on_version(path, to_set, on_version, messager):
    rvs = get_rvs(path, messager)
    if not rvs.is_reversionned:
        msg = 'Error adding version to not reversionned path: %s' % (path,)
        messager(msg)
        raise Exception(msg)
    
    rev_name = rvs.get_version_revision(on_version)
    if rev_name is None:
        msg = 'Error adding version %r on version %r: %r version does not exists.' % (to_set, on_version, on_version)
        messager(msg)
        raise Exception(msg)
    
    err_msg, ok = rvs.set_version(to_set, rev_name)
    if not ok:
        raise Exception(err_msg)
    return rvs.get_version_revision_path(to_set)


def exec_hook(script_path, locals_variable=None):
    _globals = globals().copy()
    _globals.update({"__file__": script_path})
    _globals.update({"__path__": dir(script_path)})
    _locals = locals().copy()
    if isinstance(locals_variable, dict):
        _locals.update(locals_variable)

    exec(open(script_path).read(), locals(), _globals)
