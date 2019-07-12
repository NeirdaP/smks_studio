# lib imports
import os
import logging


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
        if not isinstance(folder, PathMixin):
            logging.getLogger('kabaret.smks_studio.file').warning(' '.join((
                '!!!! NOT PathMixin', str(folder), str(folder.__class__.__mro__)
            )))
            return 'NO_PARENT_PATH'
        else:
            return folder.path()
        
    def path(self):
        return os.path.join(self.path_dirname(), self.path_basename())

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
        """
        http://stackoverflow.com/a/39501288/1709587
        """

        import os
        import platform

        if platform.system() == 'Windows':
            return os.path.getctime(path)
        else:
            stat = os.stat(path)
            try:
                return stat.st_birthtime  # Unix
            except AttributeError:
                return stat.st_ctime

    @classmethod
    def file_modification_date(cls, path):
        """
        http://stackoverflow.com/a/39501288/1709587
        """

        import os
        import platform

        if platform.system() == 'Windows':
            return os.path.getmtime(path)
        else:
            stat = os.stat(path)
            return stat.st_mtime

    def creation_date(self):
        return self.file_creation_date(self.path())

    def modification_date(self):
        return self.file_modification_date(self.path())


class FileMixin(PathMixin):

    def _path_create_leaf(self, path):
        with open(path, 'w') as fh:
            fh.write('#\n# init file for %s\n#\n' % (self.oid(),))

class FolderMixin(PathMixin):
    
    def _path_create_leaf(self, path):
        os.makedirs(path)
