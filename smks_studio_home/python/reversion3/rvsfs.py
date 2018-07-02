'''


'''


from __future__ import with_statement

import StringIO
import contextlib
import errno
import glob
import logging
import logging.handlers
import os
import re
import shutil
import sys
import threading
import time
import traceback

import pwd  # @UnresolvedImport on windows

from _fuse import FUSE, fuse_get_context, FuseOSError, Operations


#=========================
#
#    RvsItem
#
#=========================


class RvsItem(object):
    '''
    RvsItem file tree:
    
        /parent_path
            /file.txt
            /.rvs
                /file.txt
                    /_CMDS_
                        /Grab
                        /Publish
                        ...
                    /lock
                        /locker1_login
                        /locker2_login
                        /locker3_login
                    /revisions
                        /timestamp_r_login1
                            /revision=timestamp_r_login1
                            /file.txt
                        /timestamp_r_login2
                            /revision=timestamp_r_login2
                            /file.txt
                        /timestamp_w_login1
                            /revision=timestamp_w_login1
                            /file.txt
                    /versions
                        /WORK -> ../../revisions/timestamp_w_login1
                        /VALID -> ../../revisions/timestamp_r_login2
                        /WORK_login1 -> ../../revisions/timestamp_w_login1

    '''
    
    VALID = 'VALID'
    HEAD = 'HEAD'
    WORK = 'WORK'
    
    CMDS_FOLDER = '_CMDS_'
    LOCK_FOLDER = 'locks'

    _auto_version_cap = re.compile('version:(\w+)')

    class RvsError(Exception):
        pass
    
    class LockError(RvsError):
        pass

    def __init__(self, login, dir, base):
        super(RvsItem, self).__init__()
        
        self.USER_WORK = self.WORK+'_'+login
        
        self.login = login
        self.dir = os.path.abspath(dir)
        self.base = base
        
        self.is_folder = os.path.isdir('%s/%s' % (self.dir, self.base))
        
        self.rvs_base = '%s/.rvs/%s' % (self.dir,self.base)
        self.locks_dir = '%s/locks' % (self.rvs_base)
        self.lock_file = '%s/%s' % (self.locks_dir, self.login)
        self.revisions_dir = '%s/%s' % (self.rvs_base, 'revisions')
        self.versions_dir = '%s/%s' % (self.rvs_base, 'versions')
    
    def _set_revision_data(self, rev_path, **datas):
        for name, content in datas.items():
            data_file = '%s/%s.rvs' % (rev_path, name)
            with open(data_file, 'w') as fh:
                fh.write(content)

    def _set_revision_infos(self, rev_path, **infos):
        info_files = [ '%s/%s' % (rev_path, '%s==%s' % (k, v)) for k, v in infos.items() ]
        for info_file in info_files:
            with open(info_file, 'w'):
                pass
    
    def _get_revision_info(self, rev, info_name, default=None):
        rev_path = '%s/%s' % (self.revisions_dir, rev)
        files = glob.glob1(rev_path, info_name+'==*')
        if not files:
            return default
        try:
            files[1]
        except IndexError:
            return files[0].split('==', 1)[-1]
        else:
            return [ f.split('==', 1)[-1] for f in files ]
    
    def _get_revision_owner(self, rev):
        return self._get_revision_info(rev, 'login')
    
    def _create_revision(self, rev_type):
        '''
        Creates a new unique revision of the given rev_type for the current user.
        Returns the name and the path of the created revision.
        '''
        # localize for speed:
        rev_dir = self.revisions_dir
        login = self.login
        timestamp = time.time()
        
        if not os.path.exists(rev_dir):
            os.makedirs(rev_dir)
        
        rev = '%s_%s_%s' % (timestamp, rev_type, login)
        rev_path = '%s/%s' % (rev_dir, rev)
        tries = 1
        subformat = '.%03i'
        while os.path.exists(rev_path):
            rev = '%s%s_%s_%s' % (timestamp, subformat%tries, rev_type, login)
            rev_path = '%s/%s' % (rev_dir, rev)
            tries += 1
            if tries > 999:
                raise self.RvsError('Unable to create revision %r for %r in %r' % (rev_type, login, rev_dir))
        
        infos = dict(
            revision=rev,
            timestamp=timestamp,
            revision_type=rev_type,
            login=login,
        )
        os.mkdir(rev_path)
        self._set_revision_infos(
            rev_path,
            revision=rev,
            timestamp=timestamp,
            revision_type=rev_type,
            login=login
        )
            
        return rev, rev_path

    def _update_version(self, version, revision):
        
        # construct and validate the path to revision relative from the version:
        vers_to_rev_path = '../revisions/%s' % (revision,)
        if not os.path.isdir('%s/%s' % (self.versions_dir, vers_to_rev_path)):
            raise self.RvsError("%r is not a valid revision name (revision %r not found)."%(revision, vers_to_rev_path))

        # unlink and re-link the version
        version_path = '%s/%s' % (self.versions_dir, version)
        if os.path.islink(version_path):
            os.unlink(version_path)
        elif os.path.exists(version_path):
            raise self.RvsError("%r is not a valid version name (a file exists: %r)."%(version, version_path))
        os.symlink(vers_to_rev_path, version_path) #@UndefinedVariable under windows

        # unlink and re-link the main accessor
        accessor_path = '%s/%s=%s' % (self.dir, version, self.base)
        acc_to_ver_path = './.rvs/%s/versions/%s/%s' % (self.base, version, self.base)
        if os.path.islink(accessor_path):
            os.unlink(accessor_path)
        elif os.path.exists(accessor_path):
            raise self.RvsError("cannot update the version accessor link (a file exists: %r)."%(accessor_path,))
        os.symlink(acc_to_ver_path, accessor_path) #@UndefinedVariable under windows
        
        # always ensure we have a main link:
        self._ensure_main_link()

    def _update_head(self, revision):
        # Maybe one day the PREV version will be back again and updated here...
        self._update_version(self.HEAD, revision)

    def _ensure_main_link(self):
        main_file = '%s/%s' % (self.dir, self.base)
        if not os.path.exists(main_file):
            os.symlink('./%s=%s' % (self.HEAD, self.base), main_file) #@UndefinedVariable under win
        
    def _get_revision_of_version(self, version):
        version_link = '%s/%s' % (self.versions_dir, version)
        rev = None
        if os.path.islink(version_link):
            rev = os.path.basename(os.readlink(version_link)) #@UndefinedVariable under windows
        return rev

    def add_to_reversion(self):
        # Rvs Tree:
        if not os.path.exists(self.dir+'/.rvs'):
            os.mkdir(self.dir+'/.rvs')
        if not os.path.exists(self.rvs_base):
            os.mkdir(self.rvs_base)
        if not os.path.exists(self.revisions_dir):
            os.mkdir(self.revisions_dir)
        if not os.path.exists(self.versions_dir):
            os.mkdir(self.versions_dir)
        if not os.path.exists(self.locks_dir):
            os.mkdir(self.locks_dir)
            
        cmd_dir = '%s/%s' % (self.rvs_base, self.CMDS_FOLDER)
        if not os.path.exists(cmd_dir):
            os.mkdir(cmd_dir)

        # Create templates for the commands:
        with open(cmd_dir+'/Publish', 'w') as w:
            w.write('Write your publication message here and save the file.\n')
        with open(cmd_dir+'/SetVersion', 'w') as w:
            w.write('Save this file with "version_name revision_name" to set a version on a revision.\n')
        with open(cmd_dir+'/RemoveVersion', 'w') as w:
            w.write('Save this file with "version_name" to remove a version.\n')
        with open(cmd_dir+'/GrabEmpty', 'w') as w:
            w.write('Save this file to grab an emptyr revision.\n')
        with open(cmd_dir+'/Steal', 'w') as w:
            w.write('Save this file with any content to steal the current working files.\n')
        with open(cmd_dir+'/TrashWork', 'w') as w:
            w.write('Save this file with any content to trash your working copy and release the lock.\nIf the saved content is "[FORCE]", the files will be trashed event if the locker is not you.\n')

        # Create the first revision from the real file
        rev, rev_path = self._create_revision('p')
        
        self._set_revision_data(rev_path, message="Initial revision created by %r.\n"%self.login)
                
        # Move the file in the revision
        main_file = '%s/%s' % (self.dir, self.base)
        rev_file = '%s/%s' % (rev_path, self.base)
        os.rename(main_file, rev_file)
        
        # now that the main file is moved, create a link to replace it
        # It points to the HEAD but the filesystem will use self.get_head_path() for
        # the symlink target
        self._ensure_main_link()
        
        # Now create the HEAD version:
        self._update_head(rev)

    def get_head_path(self):
        version = self.HEAD
        if self.has_lock():
            version = self.USER_WORK
            if os.path.exists('%s/%s/%s' % (self.versions_dir, self.USER_WORK, self.base)):
                version = self.USER_WORK

        return './.rvs/%s/versions/%s/%s' % (self.base, version, self.base)

    def has_lock(self):
        return os.path.exists(self.lock_file)

    def get_locker(self):
        lockers = os.listdir(self.locks_dir)
        return lockers and lockers[0] or None
        
    def get_lock(self):
        if self.has_lock():
            return
        locker = self.get_locker()
        if locker is not None:
            raise self.LockError('Could not acquire lock (%r got it).' % (locker,))
        
        with open(self.lock_file, 'w'):
            pass
    
    def steal_lock(self):
        if self.has_lock():
            raise self.LockError('Cannot steal if already have the lock.')
            
        lockers = os.listdir(self.locks_dir)
        if not lockers:
            raise self.LockError('Cannot steal if not locked.')
        
        with open(self.lock_file, 'w'):
            pass
        
        for locker in lockers:
            os.remove('%s/%s' % (self.locks_dir, locker))

    def drop_lock(self):
        if not self.has_lock():
            return
        os.unlink(self.lock_file)
        
    def grab_empty(self, why=None):
        '''
        Returns the path of the created revision file
        '''
        self.get_lock()
        
        rev, rev_path = self._create_revision('w')
        in_rev_path = '%s/%s' % (rev_path, self.base)
        if self.is_folder:
            os.mkdir(in_rev_path)
        else:
            with open(in_rev_path, 'w'):
                pass
        
        if why is not None:
            self._set_revision_infos(rev_path, grab_empty_by=why)
        self._update_version(self.WORK, rev)
        self._update_version(self.USER_WORK, rev)
        
        return in_rev_path

    def set_version(self, version, revision):
        self._update_version(version, revision)
        
    def remove_version(self, name):
        ver_path = '%s/%s' % (self.versions_dir, name)
        if os.path.islink(ver_path):
            os.remove(ver_path)
        
        main_accessor = '%s/%s=%s' % (self.dir, name, self.base)
        if os.path.islink(main_accessor):
            os.remove(main_accessor)

    def publish(self, message):
        '''
        Moves the WORK file to an new revision.
        The user must have the lock.
                
        The HEAD version is updated to point to the newly create revision.
        
        If the message contains 'VALIDATE', the VALID version will be set
        to the newly created revision.
        
        If the message contains 'version:XXXX', the version XXXX will
        be set to the newly created revision.
        
        '''
        if not self.has_lock():
            raise self.LockError('Cannot publish without lock (%r)' % (self.lock_file,))
        
        # create the new revision
        rev, rev_path = self._create_revision('p')
        
        # save the publication message in the new revision
        self._set_revision_data(rev_path, message=message)
                
        # add published_to info in the old work version
        work_path = '%s/%s' % (self.versions_dir, self.USER_WORK)
        self._set_revision_infos(work_path, published_to=rev)
        
        # move the work file to the new revision
        src =  '%s/%s' % (work_path, self.base)
        dst = '%s/%s' % (rev_path, self.base)
        shutil.move(src, dst)
        
        # Update the current version
        self._update_head(rev)
        
        # Update the VALID version if requested:
        if 'VALIDATE' in message:
            self._update_version(self.VALID, rev)
        
        # Update some other versions if requested:
        for match in self._auto_version_cap.finditer(message):
            self._update_version(match.group(1), rev)
        
        if 0:
            # Remove the WORK version
            self.remove_version(self.WORK)
            self.remove_version(self.USER_WORK)
        else:
            # We used to delete the WORK version when
            # publishing. This was leading to errors
            # if someone add the WORK open and hit save.
            # We now set the WORK on the HEAD so that
            # it always exists:
            self._update_version(self.WORK, rev)
            self._update_version(self.USER_WORK, rev)
            
        # Lose the lock:
        self.drop_lock()
        
        return rev

    def drop_working(self, force=False):
        '''
        Drop the current lock.
        The current working files will be overwritten when the current
        locker re-grabs the item.
        
        If force is not True, the user must have the lock.
        '''
        locker = self.get_locker()
        if locker is None:
            raise self.LockError('Cannot drop working if not locked.')
        if not force and not self.has_lock():
            raise self.LockError('Cannot drop working without having the lock (Use "[FORCE]").')
        
        # Remove the WORK version
        if 0:
            self.remove_version(self.WORK)
            self.remove_version(self.USER_WORK)
        else:
            # We used to delete the WORK version when
            # publishing. This was leading to errors
            # if someone add the WORK open and hit save.
            # We now set the WORK on the HEAD so that
            # it always exists:
            head_rev = self._get_revision_of_version(self.HEAD)
            self.set_version(self.WORK, head_rev)
            self.set_version(self.USER_WORK, head_rev)
        
        # Release the lock:
        self.drop_lock()

    def steal_working(self):
        '''
        Get the lock and the working content from the current locker.
        '''        
        work_rev = self._get_revision_of_version(self.WORK)
        work_rev_path = '%s/%s' % (self.revisions_dir, work_rev)
        
        locker = self.get_locker()
        owner = self._get_revision_owner(work_rev)
        if owner != locker:
            raise self.RvsError(
                'The locker (%r) is not the owner of the WORK (%r). Stealing Canceled.' % (
                    locker, owner
                )
            )
        
        # Steal the lock:
        self.steal_lock()
        
        if 0: #//
            # Ensure working_dir exists
            if not os.path.exists(self.working_dir):
                os.makedirs(self.working_dir)
                with open('%s/revision.rvs'%self.working_dir, 'w') as w:
                    w.write('%s/working'%self.user)
                    
        # create a new revision for the stolen file
        rev, rev_path = self._create_revision('w')

        # add stolen_to info in the old revision
        self._set_revision_infos(work_rev_path, stolen_to=rev)

        # add stolen_from info in the new revision
        self._set_revision_infos(rev_path, stolen_from=work_rev)

        # Steal the main file
        src_file =  '%s/%s' % (work_rev_path, self.base)
        in_rev_path = '%s/%s' % (rev_path, self.base)
        os.rename(src_file, in_rev_path)
        
        # Update the WORK version
        self._update_version(self.WORK, rev)
        self._update_version(self.USER_WORK, rev)
        
        return in_rev_path



#=========================
#
#    Commands
#
#=========================

class _BaseCmd(object):
    
    def __init__(self, user):
        self.name = self.__class__.__name__
        self.user = user 
        self.buff = StringIO.StringIO()
        self._empty = True
        
    def write(self, buf, offset):
        self.buff.seek(offset, 0)
        self.buff.write(buf)
        self._empty = False
    
    def empty(self):
        return self._empty
    
    def execute(self):
        content = self.buff.getvalue()
        self.buff.close()
        return self._execute(content)
    
    def _execute(self, content):
        raise NotImplementedError

class RvsCmd(_BaseCmd):
    
    NEEDS_LOCK = True
    NEEDS_LOCKABLE = False
    
    def __init__(self, user, dir, base):
        super(RvsCmd, self).__init__(user)
        self.rvs_item = RvsItem(user, dir, base)
        
    def allowed(self):
        '''
        Returns True if having the lock is not required to
        run thid cmd or if the user has the lock.
        '''
        if not self.NEEDS_LOCK and not self.NEEDS_LOCKABLE:
            return True
        
        has_lock = self.item.has_lock()
        if self.NEEDS_LOCKABLE:
            locker = self.item.get_locker()
            if has_lock:
                return False
            return (not locker and True or False)
        
        if self.NEEDS_LOCK:
            return has_lock
        
        return True

class PublishCmd(RvsCmd):
    
    NEEDS_LOCK = True
    
    def _execute(self, msg):
        rev = self.rvs_item.publish(msg)#//, check_lock=False)
        return ('\n# %s\n## Publish done by %s in revision %r'
                %
                (self.rvs_item.base, self.rvs_item.login, rev)
            )

class SetVersionCmd(RvsCmd):

    NEEDS_LOCK = False
    
    def _execute(self, ver_rev):
        ver, rev = [ i.strip() for i in ver_rev.strip().split() ]
        self.rvs_item.set_version(ver, rev)
        return ('\n# %s\n## Version %r set on rev %r by %s'
                %
                (self.rvs_item.base, ver, rev, self.rvs_item.login)
            )

class RemoveVersionCmd(RvsCmd):

    NEEDS_LOCK = False
    
    def _execute(self, version_name):
        version_name = version_name.strip()
        self.rvs_item.remove_version(version_name)
        return ('\n# %s\n## Version %r removed by %s'
                %
                (self.rvs_item.base, version_name, self.rvs_item.login)
            )

class TrashWorkCmd(RvsCmd):

    NEEDS_LOCK = False
    
    def _execute(self, option):
        force = False
        if option.strip() == '[FORCE]':
            force = True
        self.rvs_item.drop_working(force=force)
        return ('\n# %s\n## Working revision trashed by %s'
                %
                (self.rvs_item.base, self.rvs_item.login)
            )

class StealCmd(RvsCmd):

    def _execute(self, not_used_arg):
        self.rvs_item.steal_working()
        return ('\n# %s\n## Working revision stolen by %s'
                %
                (self.rvs_item.base, self.rvs_item.login)
            )

    def allowed(self):
        '''
        Returns True if the lock is owned by someone else.
        '''
        if self.item.has_lock():
            return False
        return self.item.get_locker() is not None

class GrabEmptyCmd(RvsCmd):
    
    NEEDS_LOCK = False
    NEEDS_LOCKABLE = True
    
    def _execute(self, not_used_arg):
        self.rvs_item.grab_empty('cmd_request')
        return ('\n# %s\n## Grabbed Empty versin for %s'
                %
                (self.rvs_item.base, self.rvs_item.login)
            )

#=========================
#
#    RVS Path
#
#=========================

class RvsPath(object):
    '''
        Utility objectslib to inspect and manipulate a rvs path
    '''
    CMDS = {
        'Publish': PublishCmd,
        'SetVersion': SetVersionCmd,
        'RemoveVersion': RemoveVersionCmd,
        'Steal': StealCmd,
        'TrashWork': TrashWorkCmd,
        'GrabEmpty': GrabEmptyCmd,
    }
    def __init__(self, path):
        super(RvsPath, self).__init__()
        self.path = path
        
        self.dir = None
        self.base = None
        self.sub_type = None
        self.revision = None
        self.version = None
        self.filename = None
        self.more = None

        self._is_reversionned = None

    def _ensure_splitted(self):
        if self.dir is not None:
            return
        try:
            self.dir, more = self.path.split('/.rvs/')
        except:
            # this is the path of a reversionned file
            self.dir, self.base = os.path.split(self.path)
            try:
                self.version, self.base = self.base.split('=', 1)
            except:
                pass
        else:
            # this is a path inside a reversionned file
            chunks = more.split('/')
            self.base = chunks.pop(0)
            self.sub_type = chunks.pop(0)
            if self.sub_type == 'versions':
                self.version = chunks.pop(0)
            elif self.sub_type == 'revisions':
                self.revision = chunks.pop(0)
            elif self.sub_type not in (RvsItem.LOCK_FOLDER, RvsItem.CMDS_FOLDER):
                print('\n/!\\WARNING/!\\\nAccess to unknown/forbidden path %r' % (self.path,))
                print(' base:', self.base)
                print(' sub_type:', self.sub_type)
                print(' chunks:', chunks)
            
            self.filename = chunks.pop(0)
            self.more = '/'.join(chunks)
    
    @classmethod
    def is_head_version_link(cls, path):
        base = os.path.basename(path)
        return base.startswith(RvsItem.HEAD+'=')

    def is_reversionned(self):
        if self._is_reversionned is None:
            path = os.path.abspath(self.path)
            nb = 0
            #print('  ???', path)
            while os.path.islink(path):
                path = os.path.abspath(os.path.join(os.path.dirname(path), os.readlink(path))) #@UndefinedVariable under windows
                #print('  -->', path)
                nb += 1
                if nb > 100:
                    raise Exception('Too many nested links under '+self.path)
                #print('  ???', path)
    
            #print('    is_reversionned?', self.path, path == self.path and '' or '(->'+path+')')
            self._is_reversionned = '/.rvs/' in path
        else:
            pass #print('    is_reversionned (in cache)', self.path)

        return self._is_reversionned
    
    def has_rvs(self):
        '''
        Returns True if a ./.rvs/<name> exists for this path
        '''
        path = os.path.abspath(self.path)
        #print('  HAS RVS?', path)
        dirname, basename = os.path.split(path)
        ret = os.path.exists(os.path.join(dirname, '.rvs', basename))
        #print('  >>', ret)
        return ret
    
    def is_version(self):
        return '=' in os.path.basename(self.path)
    
    def is_cmd(self):
        if not self.is_reversionned():
            return False
        self._ensure_splitted()
        return self.sub_type == RvsItem.CMDS_FOLDER
    
    def is_sub_content(self):
        if not self.is_reversionned():
            return False
        
        self._ensure_splitted()
        # if there is more, the path is under a reversionned folder
        return self.sub_type != RvsItem.CMDS_FOLDER and (self.more and True or False)
     
    def is_work(self):
        '''Returns True if the file is in a 'w' revision or a 'WORK*' version'''
    
        if not self.is_reversionned():
            return False
        
        if self.revision:
            return '_w_' in self.revsion
        if self.version:
            return self.version.startswith('WORK')
        return False
            
    def get_rvs(self, login):
        self._ensure_splitted()
        return RvsItem(login, self.dir, self.base)
    
    def create_cmd(self, login):
        if not self.is_cmd():
            raise RuntimeError('The path %r is not a RvsCmd!!!' % (self.path,))
        cmd_name = self.filename
        try:
            return self.CMDS[cmd_name](login, self.dir, self.base)
        except KeyError:
            raise KeyError('Cmd type not found: %r' % (cmd_name,))


ALL_OPS = set([
    'access',
    'chmod',
    'chown'
    'create',
    'flush',
    'fsync',
    'getattr',
    'getattrx',
    'link',
    'listxattr',
    'mkdir',
    'mknod',
    'open',
    'read',
    'readdir',
    'release',
    'rename',
    'rmdir',
    'statfs',
    'symlink',
    'truncate',
    'unlink',
    'utimens',
    'write',
])

READ_OPS = set([
    'access',
#    'chmod',
#    'chown'
#    'create',
    'flush',
#    'fsync',
#    'getattr',
#    'getattrx',
#    'link',
#    'listxattr',
#    'mkdir',
#    'mknod',
    'open',
#    'read', -> done in read...
    'readdir',
    'release',
#    'rename',
#    'rmdir',
#    'statfs',
#    'symlink',
#    'truncate',
#    'unlink',
#    'utimens',
#    'write',
])

WRITE_OPS = set([
    'access',
#    'chmod',
#    'chown'
    'create',
    'flush',
    'fsync',
#    'getattr',
#    'getattrx',
#    'link',
#    'listxattr',
    'mkdir',
    'mknod',
#    'open',
#    'read',
#    'readdir',
    'release',
    'rename',
#    'rmdir',
#    'statfs',
#    'symlink',
    'truncate',
    'unlink',
#    'utimens',
    'write',
])

TEST_OPS = set([
    'access',
    'chmod',
    'chown'
    'create',
    'flush',
    'fsync',
#    'getattr',
    'getattrx',
    'link',
    'listxattr',
    'mkdir',
    'mknod',
    'open',
#    'read',
#    'readdir',
    'release',
    'rename',
    'rmdir',
    'statfs',
    'symlink',
    'truncate',
    'unlink',
    'utimens',
#    'write',
])


USE_LOCK = True
class NOLOCK(object):
    def __enter__(self, *args, **kwargs):
        return
    def __exit__(self, *args, **kwargs):
        return
        

class RvsFs(Operations):

    _LOGIN_CACHE = {}

    _CMD_LOCK = USE_LOCK and threading.Lock() or NOLOCK()
    _OPEN_CMDS = {}
    
    _PATH_LOCK = USE_LOCK and threading.Lock() or NOLOCK()
    _PATH_REDIRECTIONS = {}
    
    _READ_LOCK = threading.Lock()
    
    def __init__(self, repo, logger, nothreads):
        self._nothreads = nothreads
        
        self._logged_ops = TEST_OPS
        self._logger = logger
        
        Operations.__init__(self)

        self.repo = repo
        self._activate_repo()
        
    def __call__(self, op, path, *args):
        path = '.'+path
        try:
            if op in self._logged_ops:
                self._logger.debug('[>OP %s] %s, %s', op, path, args)
                try:
                    ret = getattr(self, op)(path, *args)
                    self._logger.debug('[<OP %s] %s', op, repr(ret)[:100])
                    return ret
                except FuseOSError, e:
                    self._logger.exception('FuseOSError in op: %s, path: %s', op, path)
                    raise
            else:
                return super(RvsFs, self).__call__(op, path, *args)
        except FuseOSError:
            raise
        except OSError, e:
            self._logger.exception('Error calling %s(%r)', op, (path,)+args)
            raise
        
    def _activate_repo(self): 
        try:
            self._logger.info('Changing current directory to repo: %s', self.repo)
            os.chdir(self.repo)
        except OSError:
            self._logger.exception("can't enter repo path %r for underlying filesystem", self.repo)
            sys.exit(1)
        except Exception as err:
            self._logger.exception("can't enter repo path %r for underlying filesystem (%s)", self.repo, err)
            sys.exit(2)

    def add_path_redirect(self, path, redirected):
        with self._logger.section_logger('Adding path redirection') as logger:
            with self._PATH_LOCK:
                #print('<-PATH LOCK->')
                logger.debug(path)
                logger.debug(redirected)
                logger.debug('prev was: %s', self._PATH_REDIRECTIONS.get(path))
                
                self._PATH_REDIRECTIONS[path] = (redirected, None)
                
                logger.debug('now got %s', len(self._PATH_REDIRECTIONS))
        
    def forget_path_redirect(self, path):
        with self._PATH_LOCK:
            #print('<-PATH LOCK->')
            try:
                rd, fh = self._PATH_REDIRECTIONS.pop(path)
            except KeyError:
                pass
            else:
                self._logger.debug('Dropped path redirection for %s', path)
                self._logger.debug('(was: %r, fh: %r)', rd, fh)

    def redirect_path(self, path, file_info):
        with self._PATH_LOCK:
            #print('<-PATH LOCK->')
            try:
                redirected, fh = self._PATH_REDIRECTIONS[path]
            except KeyError:
                return path, file_info
            with self._logger.section_logger('Redirected path') as logger:
                logger.debug('got  : %s', path)
                logger.debug('using: %s', redirected)
                if fh is None:
                    logger.debug('old fh: %s', file_info.fh)
                    os.fsync(file_info.fh)
                    os.close(file_info.fh)
                    file_info.fh = os.open(redirected, file_info.flags)
                    logger.debug('new fh: %s', file_info.fh)
                    self._PATH_REDIRECTIONS[path] = (redirected, file_info.fh)
                else:
                    logger.debug('using fh: %s', fh)
                    file_info.fh = fh 
            return redirected, file_info
    
    def get_user_login(self):        
        if self._nothreads:
            with self._logger.section_logger('GET LOGIN') as logger:
                uid = fuse_get_context()[0]
                logger.debug('uid: %s', uid)
                try:
                    login = self._LOGIN_CACHE[str(uid)+'NOCACHE']
                except KeyError:
                    logger.debug('Not in cache.')
                    login = pwd.getpwuid(uid).pw_name
                    self._LOGIN_CACHE[uid] = login
                else:
                    logger.debug('In cache.')
                logger.debug('-> %s', login)
                return login
        else:
            with self._logger.section_logger('GET LOGIN (no cache)') as logger:
                uid = fuse_get_context()[0]
                login = pwd.getpwuid(uid).pw_name
                logger.debug('-> %s', login)
                return login
            
    def get_cmd(self, path, file_info):
        with self._CMD_LOCK:
            #print('<-CMD LOCK->')
            try:
                cmd = self._OPEN_CMDS[path]
            except KeyError:
                rvs_path = RvsPath(path)
                login = self.get_user_login()
                try:
                    cmd = rvs_path.create_cmd(login)
                except RuntimeError:
                    cmd = None
                self._OPEN_CMDS[path] = cmd
        return cmd
    
    def forget_cmd(self, path, file_info):
        with self._CMD_LOCK:
            #print('<-CMD LOCK->')
            del self._OPEN_CMDS[path]
            
    # Filesystem methods
    # ==================

    def access(self, path, mode):
        if not os.access(path, mode):
            raise FuseOSError(errno.EACCES)
        
    def chmod(self, path, mode):
        #raise FuseOSError(errno.EACCES)
        return os.chmod(path, mode)

    def chown(self, path, uid, gid):
        #raise FuseOSError(errno.EACCES)
        return os.chown(path, uid, gid) #@UndefinedVariable under windows

    def reversion_root_stat(self):
        # We just should fake the attributes but I
        # could not manage to build a valid posix.stat_result
        # so I use a real file to generate them:
        p = '/tmp/reversion_helper_fake_file'
        if not os.path.exists(p):
            with open(p, 'w'):
                pass
        ret = os.lstat(p)
        return ret

    def getattr(self, path, file_info=None): #@ReservedAssignment
        # NB: file_info is always None
        if path == './[REVERSION_ROOT]':
            self._logger.debug('This is the ghost root file, faking attrs...')
            st = self.reversion_root_stat()
        else:
            if not os.path.exists(path):
                raise FuseOSError(errno.ENOENT)#, os.strerror(errno.ENOENT)+': '+path)
            st = os.lstat(path)
        ret = dict(
            (
                key, getattr(st, key)) for key in (
                    'st_atime', 'st_ctime',
                    'st_gid', 'st_mode', 
                    'st_mtime', 'st_nlink', 
                    'st_size', 'st_uid',
                    # not used 'st_dev',
                    # not used 'st_ino',
            )
        )

#        with self._logger.section_logger('[getattr] %s:' % (path,)) as logger:
#            for k in sorted(ret.keys()):
#                logger.debug('%s: %r' % (k, ret[k]))
        return ret 
    
    def readdir(self, path, fh):
        dirents = ['.', '..']
        if os.path.isdir(path):
            dirents.extend(os.listdir(path))
        if path == './':
            dirents.append('[REVERSION_ROOT]')
#        for r in dirents:
#            self._logger.debug('readdir %s: %r', path, r)
        return dirents
    
    def readlink(self, path):
        if RvsPath.is_head_version_link(path):
            return RvsPath(path).get_rvs(self.get_user_login()).get_head_path()

        pathname = os.readlink(path) #@UndefinedVariable under windows
        if 0:
            if pathname.startswith("/"):
                # Path name is absolute, sanitize it.
                pathname = os.path.relpath(pathname, self.root)
        return pathname

    def mknod(self, path, mode, dev):
        if 0:
            # reversion2 was doing this :/
            # I can find ou why :p
            if '=' in path:
                raise FuseOSError(errno.EACCES)
        return os.mknod(path, mode, dev) #@UndefinedVariable under windows

    def rmdir(self, path):
        rvs_path = RvsPath(path)
        if rvs_path.is_version() or rvs_path.is_reversionned():
            raise FuseOSError(errno.EACCES)
        
        # But sometime the reversionned main link get replaced by a hard file (maya?, yes.)
        # So to be sure, we check a reversionned does not exists for it:
        if rvs_path.has_rvs():
            raise FuseOSError(errno.EACCES)

        return os.rmdir(path)

    def _fallback_mkdir(self, path, mode):
        return os.mkdir(path, mode)
    
    def mkdir(self, path, mode):
        if '=' in path:
            self._logger.debug('Cannot create folder under a version or with "=" in name: %s', path)
            raise FuseOSError(errno.EACCES)
        
        if os.path.exists(path):
            # fallback to default error:
            return self._fallback_mkdir(path, mode)
            
        # Is it a attempt to activate reversionning?
        dir, base = os.path.split(path)
        if dir.endswith('/.rvs'):
            dir = os.path.dirname(dir)
            to_reversion = dir+'/'+base
            if os.path.exists(to_reversion):
                # it is a command to activate reversionning
                self._logger.debug('Adding to reversion: %s', to_reversion)
                login = self.get_user_login()
                rvs = RvsItem(login, dir, base)
                rvs.add_to_reversion()
                return
            else:
                # cannot reversion the wind :/
                self._logger.debug('file to add to reversion not found: %s', to_reversion)
                raise FuseOSError(errno.EACCES)
            
        elif '/.rvs/' in path:
            # we can make a folder inside a .rvs only if it's a subfile of a reversionned folder and we have the lock.
            rvs_path = RvsPath(path)
            if not rvs_path.is_sub_content():
                self._logger.debug('Target folder is not inside a reversionned folder: %s', path)
                raise FuseOSError(errno.EACCES)
            login = self.get_user_login()
            rvs = rvs_path.get_rvs(login)
            if not rvs.has_lock():
                self._logger.debug('Target folder is inside a reversionned folder but you dont have the lock: %s', path)
                raise FuseOSError(errno.EACCES)
            
        return self._fallback_mkdir(path, mode)

    def statfs(self, path):
        stv = os.statvfs(path) #@UndefinedVariable under windows
        return dict((key, getattr(stv, key)) for key in ('f_bavail', 'f_bfree',
            'f_blocks', 'f_bsize', 'f_favail', 'f_ffree', 'f_files', 'f_flag',
            'f_frsize', 'f_namemax'))

    def _can_unlink(self, path, locking_allows_it=False):
        '''
        Returns allowed:True/False, is_reversionned:True/False, rvs_item/None
        '''
        rvs_path = RvsPath(path)
        if rvs_path.is_version():# or rvs_path.is_reversionned():
            self._logger.debug('Cant unlink a version file')
            return False, True, None

        if rvs_path.has_rvs():
            login = self.get_user_login()
            rvs = rvs_path.get_rvs(login)
            if locking_allows_it:
                # we must have the lock or be able to acquire it: 
                locker = rvs.get_locker()
                if locker is not None:
                    if not rvs.has_lock():
                        self._logger.debug('Cant unlink file locked by %r' % (locker,))
                        return False, True, rvs
                # Create an empty revision to match the deletion of the main file
                # Maya and AfterEffect will rename a temp file to it soon)
                return True, True, rvs
            else:
                return False, True, rvs
        else:
            return True, False, None

    def unlink(self, path):
        # When AfterEffect (and maybe some other apps) save, it save in a tmp file then delete the 
        # target file and rename the tmp file :/
        # this means we have to allow deleting a reversioned file.
        # We only do it if the lock can be aquired and create an empty revision to show the deletion
        can_unlink, reversionned, rvs = self._can_unlink(path, locking_allows_it=True)
        if not can_unlink:
            self._logger.debug('! unlink not allowed !')
            raise FuseOSError(errno.EACCES)

        if reversionned:
            abs_new_path = rvs.grab_empty('delete_file') # this will rebuild the main link deleted by AfterEffect!
            new_path = '.'+abs_new_path[len(self.repo):]
            self._logger.debug('Created a new revision to delete target: %s', new_path)
            self.add_path_redirect(path, new_path)
            path = new_path

        return os.unlink(path)
            
    def symlink(self, name, target):
        return os.symlink(name, target) #@UndefinedVariable under windows

    def rename(self, old, new):
        login = self.get_user_login()
        
        #--- About the source (it will be "deleted")
        
        can_unlink, reversionned, rvs = self._can_unlink(old, locking_allows_it=False)
        if not can_unlink:
            if reversionned:
                self._logger.debug('Source is reversionned so it cannot be renamed, access error.')
            else:
                self._logger.debug('Source is cannot be unlinked, access error.')
            raise FuseOSError(errno.EACCES)
            
        #--- About the destination
        new = '.'+new
        rvs_path = RvsPath(new)
        if rvs_path.is_reversionned():
            # reversionned files can be edited only if inside locked reversionned folder
            if rvs_path.is_sub_content():
                rvs = rvs_path.get_rvs(login)
                if not rvs.has_lock():
                    self._logger.debug('destination is sub content but not has lock, access error.')
                    raise FuseOSError(errno.EACCES)
                
        if rvs_path.has_rvs():
            # We can rename to it if we can have the lock
            rvs = rvs_path.get_rvs(login)
            locker = rvs.get_locker()
            if locker is not None:
                if not rvs.has_lock():
                    self._logger.debug('Cant rename to file locked by %r' % (locker,))
                    raise FuseOSError(errno.EACCES)
                
            abs_new_path = rvs.grab_empty('rename_file') # this will rebuild the main link deleted by AfterEffect!
            new_path = '.'+abs_new_path[len(self.repo):]
            self._logger.debug('Created a new revision for renamed target: %s', new_path)
            #self.add_path_redirect(new, new_path)
            new = new_path

        else:
            self._logger.debug('destination not reversionned, rename allowed.')
            
        self._logger.debug('everything good for a rename, renaming.')
        self._logger.debug('old: %s', old)
        self._logger.debug('new: %s', new)
        return os.rename(old, new)

    def link(self, target, name):
        raise FuseOSError(errno.EACCES)
        #return os.link(target, name) #@UndefinedVariable under windows

    def utimens(self, path, times=None):
        return os.utime(path, times)

    # File methods
    # ============

    def open(self, path, file_info): #@ReservedAssignment
        try:
            file_info.fh = os.open(path, file_info.flags)
        except:
            return -errno.EACCES
        else:
            return 0

    def create(self, path, mode, file_info):
        file_info.fh = os.open(path, os.O_WRONLY | os.O_CREAT, mode)
        return 0

    def read(self, path, length, offset, file_info):
        with self._READ_LOCK:
            with self._logger.section_logger('[Read] %s, len:%s, offset:%s', path, length, offset) as logger:
                new_path, file_info = self.redirect_path(path, file_info)
                if path != new_path:
                    logger.debug('read new path %s', path)
                os.lseek(file_info.fh, offset, os.SEEK_SET)
                return os.read(file_info.fh, length)

    def write(self, path, buf, offset, file_info):
        cmd = self.get_cmd(path, file_info)
        if cmd is not None:
            self._logger.debug('------WRITING TO CMD %s', path)
            cmd.write(buf, offset)
            # We must also write in the file to prevent
            # the writer to fear IO Error..
            # so not return here!
        else:
            path, file_info = self.redirect_path(path, file_info)
        os.lseek(file_info.fh, offset, os.SEEK_SET)
        return os.write(file_info.fh, buf)

    def _fallback_truncate(self, path, length):
        with open(path, "a") as fh:
            fh.truncate(length)

    def truncate(self, path, length):
        rvs_path = RvsPath(path)
        
        if length:
            # we only create a new revision if length==0 (truncate the whole file)
            self._logger.debug('length not 0, falling back.')
            return self._fallback_truncate(path, length)
        
        if not rvs_path.is_reversionned():
            # not reversionned files fallback to system behavior
            # But sometime the reversionned main link get replaced by a hard file (maya?, yes.)
            # So to be sure, we check a reversionned does not exists for it:
            if rvs_path.has_rvs():
                self._logger.debug('not reversionned, but a corresponding item exits, access error')
                raise FuseOSError(errno.EACCES)
            self._logger.debug('not reversionned, falling back.')
            return self._fallback_truncate(path, length)
    
        if rvs_path.is_version():
            # Edition of version accessors is never allowed
            self._logger.debug('  is version path, access error.')
            raise FuseOSError(errno.EACCES)
        
        if rvs_path.is_cmd():
            # everybody can attempt a cmd...
            self._logger.debug('is cmd path, falling back.')
            return self._fallback_truncate(path, length)
        
        login = self.get_user_login()
        
        if rvs_path.is_sub_content():
            # This path is under a reversionned folder.
            # It is editable only if in working AND locked by the current user.
            
            if not rvs_path.is_work():
                self._logger.debug('is sub content but not is not work, access error.')
                raise FuseOSError(errno.EACCES)
            
            rvs = rvs_path.get_rvs(login)
            if not rvs.has_lock():
                self._logger.debug('is sub content and is work but not has lock, access error.')
                raise FuseOSError(errno.EACCES)
            
            # edition allowed for sub file of the current locked working:
            self._logger.debug('is sub content of locked work, falling back.')
            return self._fallback_truncate(path, length)
        
        rvs = rvs_path.get_rvs(login)
        try:
            abs_new_path = rvs.grab_empty('truncate')
        except rvs.LockError:
            self._logger.debug('LockError while grabbing empty, access error.')
            raise FuseOSError(errno.EACCES)
        else:
            new_path = '.'+abs_new_path[len(self.repo):]
            self._logger.debug('grabbed empty, changing path to %s', new_path)
            self.add_path_redirect(path, new_path)

    def flush(self, path, file_info):
        os.fsync(file_info.fh)
        # It appear this is needed:
        #(cf. xmp_flush() in fusexmp_fh.c)
        os.close(os.dup(file_info.fh))

    def release(self, path, file_info):
        cmd = self.get_cmd(path, file_info)
        if cmd is not None:
            if cmd.empty():
                report = None
            else:
                with self._logger.section_logger('--- RUNNING CMD %s', path) as logger:
                    # This file is a command.
                    # We execute it before closing, and store the report in
                    # the file.
                    try:
                        report = cmd.execute()
                    except Exception as err:
                        trace = traceback.format_exc()
                        report = '\n# %r by %r failed: %s\n%s' % (cmd.name, cmd.user, err, trace)
                        logger.exception(report)
            if report is not None:
                os.ftruncate(file_info.fh, 0) #@UndefinedVariable under windows
                os.lseek(file_info.fh, 0, os.SEEK_SET)
                os.write(file_info.fh, report)
            self.forget_cmd(path, file_info)
        else:
            self.forget_path_redirect(path)
        return os.close(file_info.fh)
    
    def fsync(self, path, fdatasync, file_info):
        return os.fsync(file_info.fh)


def setup_logging(repo, nothreads):
    default_level = logging.DEBUG
    file_level = default_level
    console_level = logging.INFO
    
    # Set up a specific logger with our desired output level
    logger = logging.getLogger('RVSFS')
    logger.setLevel(default_level)
    formatter = logging.Formatter(' % (asctime)s - %(name)s - %(threadName)s - %(levelname)s: %(message)s')
    
    # -- Console Logging
    ch = logging.StreamHandler()
    ch.setLevel(console_level)
    ch.setFormatter(formatter)
    logger.addHandler(ch)

    # -- Rotating Log Files
    log_path = os.path.join(os.path.dirname(repo), 'LOGS')
    if not os.path.exists(log_path):
        os.makedirs(log_path)
    log_filename = os.path.join(log_path, 'rvsfs.log')
    rfh = logging.handlers.RotatingFileHandler(
        log_filename, maxBytes=5*1000*1000, backupCount=5, 
        delay=True
    )
    rfh.setFormatter(formatter)
    rfh.setLevel(file_level)
    logger.addHandler(rfh)

    class SectionLogger(logging.LoggerAdapter):
        
        def __init__(self, logger, indent=0):
            super(SectionLogger, self).__init__(logger, extra={})
            self.indent = indent
            self.indent_str = indent*'    '
            
        def process(self, msg, kwargs):
            return '%s%s' % (self.indent_str, msg), kwargs
        
        @contextlib.contextmanager
        def section_logger(self, section_title_format, *format_args):
            self.debug('#--- '+(section_title_format%format_args))
            logger = SectionLogger(self, self.indent+1)
            try:
                yield logger
            except:
                logger.exception('Closing log section with exception')
            finally:
                pass
            
    return SectionLogger(logger)

def main(repo, mountpoint, nothreads=False):
    logger = setup_logging(repo, nothreads)
    logger.info('Mounting RvsFs:')
    logger.info('source: %s', __file__)
    logger.info('mountpoint: %s', mountpoint)
    logger.info('root: %s', repo)
    logger.info('nothreads: %s', nothreads)
    FUSE(RvsFs(repo, logger, nothreads=nothreads), mountpoint, raw_fi=True, nothreads=nothreads, foreground=True, allow_other=True)
 
if __name__ == '__main__':
    if '-h' in sys.argv:
        print('Usage:')
        print(sys.argv[0], '<REPO_PATH> <MOUNT_PATH> [nothreads]')
    else:
        try:
            nothreads = sys.argv[3]
        except:
            nothreads = False
        else:
            nothreads = nothreads not in ('0', 'false', 'False')
        main(sys.argv[1], sys.argv[2], nothreads)
