# lib imports
import os
import logging

from kabaret import flow

class PathMixin(object):
    '''
    This mix-in class provides to Object subclasses the interface of a file-system path.
    '''
    
    def debug_info(self):
        '''
        Usefull from client GUI to print(debug info. )
        '''
        return 'PATH: '+self.path()
    
    def _get_path_folder_object(self):
        '''
        Subclasses may override this to return the objectslib representing the folder
        of this path.
        The default is to use the Object's parent.
        '''
        return self._mng.parent
    
    def path_extension(self):
        '''
        Subclasses may override this to return the extension to use for this path.
        The default is to retun None which discards the extension.
        '''
        return ''
    
    def path_basename(self):
        '''
        Subclasses may override this to return the basename to use for this path.
        The default is to use the Object's name.
        '''
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''
        return self.name()+ext 

    def path_dirname(self):
        folder = self._get_path_folder_object()
        if folder is None:
            return 'NO_ROOT_PATH'
        try:
            return folder.path()
        except (AttributeError, TypeError) as err:
            logging.getLogger('kabaret.smks_studio.file').warning(' '.join((
                '!!!! NOT PathMixin', str(err), str(folder), str(folder.__class__.__mro__)
            )))
            return 'NO_PARENT_PATH'
        
    def path(self):
        return os.path.join(self.path_dirname(), self.path_basename())

    def repo_path(self):
        repo_root, repo_path = self.root().project().get_repo_path(self.path())
        return os.path.join(repo_root, repo_path)

    def rvs_path(self):
        return self.path().replace('\\', '/').replace('/WORK/', '/SYSTEM/RVS/REPO/')

    def path_exists(self):
        return os.path.exists(self.path())
        
    def _path_create_leaf(self, path):
        '''
        Called by path_ensure_exists if the leaf does not exists.
        ''' 
        raise NotImplementedError('You must use one of the subclasses: FileMixin or FolderMixin.')
            
    def path_ensure_exists(self):
        # we need to get them from path()
        path = self.path()
        dirname, basename = os.path.split(path)
            
        if not os.path.exists(dirname):
            os.makedirs(dirname)
            
        path = os.path.join(dirname, basename)
        if not os.path.exists(path):
            self._path_create_leaf(path)
        
        return path
    
    def path_reset_content(self):
        self._path_create_leaf(self.path())

    @classmethod
    def filename_is_older_than_filename(cls, path, other_path):
        '''
        Same as path_is_older_than_path, but you can specify arbitrary filenames.
        :return: bool
        '''
        if not os.path.exists(path):
            return os.path.exists(other_path)
        elif not os.path.exists(other_path):
            return False

        mtime = os.path.getmtime(path)
        other_mtime = os.path.getmtime(other_path)
        return other_mtime > mtime

    def path_is_older_than_path(self, other):
        my_path = self.path()
        other_path = other.path()

        return self.filename_is_older_than_filename(my_path, other_path)

    @classmethod
    def file_creation_date(cls, path):
        from . import file_creation_date
        return file_creation_date(path)

    @classmethod
    def file_modification_date(cls, path):
        from . import file_modification_date
        return file_modification_date(path)

    def creation_date(self):
        return self.file_creation_date(self.path())

    def modification_date(self):
        return self.file_modification_date(self.path())

    def object_from_path(self, path):
        from kabaret import flow

        self_path = os.path.realpath(self.path())

        if self_path in path:
            if self_path == path:
                return self
            else:
                root = self.root()
                session = root.session()
                oid = self.oid()
                relations, mapped_names = session.cmds.Flow.ls(oid, context='search')
                relations = [relation[0] for relation in relations if relation[1] == flow.Child.relation_type_name()]
                for relation_name in (relations+ mapped_names):
                    child_oid = '/'.join((oid, relation_name))
                    child = root.get_object(child_oid)
                    try:
                        result = child.object_from_path(path)
                    except (AttributeError, TypeError):
                        pass
                    else:
                        if result:
                            return result
        return None


class FileMixin(PathMixin):

    def _path_create_leaf(self, path):
        with open(path, 'w') as fh:
            fh.write('#\n# init file for %s\n#\n' % (self.oid(),))


class FolderMixin(PathMixin):
    
    def _path_create_leaf(self, path):
        os.makedirs(path)


class AddFolderAction(flow.Action):
    _parent_folder = flow.Parent()

    folder_name = flow.Param("")

    CANCEL, OK = 'Cancel', 'Create'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Create new folder in %r" % self._parent_folder.path())
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        new_path = os.path.join(self._parent_folder.path(), self.folder_name.get())
        if os.path.isdir(new_path):
            self.message.set("<font color='#F05656'>The folder %r already exists</font>" % new_path)
            return self.get_result(close=False)
        os.makedirs(new_path)
        self._parent_folder.touch()
