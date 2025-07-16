# lib imports
import os
import logging

from kabaret import flow


class PathMixin(object):
    """
    This mix-in class provides to Object subclasses the interface of a file-system path.
    """
    EXPECTED_FOLDERS = []  # Expected folders under the current object's path

    def debug_info(self):
        """
        Usefull for client GUI to print(debug info. )
        """
        return f"PATH: {self.path()}"
    
    def _get_path_folder_object(self):
        """
        Subclasses may override this to return the object representing the folder
        of this path.
        The default is to use the Object's parent.
        """
        return self._mng.parent
    
    def path_extension(self):
        """
        Subclasses may override this to return the extension to use for this path.
        The default is to retun None which discards the extension.
        """
        return ""
    
    def path_basename(self):
        """
        Subclasses may override this to return the basename to use for this path.
        The default is to use the Object's name.
        """
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''
        return f"{self.name()}{ext}"

    def path_dirname(self):
        """
        Gets the directory name via the parent object (with his path() function)
        You can override _get_path_folder_object to get another object than the direct parent
        Returns:
            (str): directory name
        """
        parent_object = self._get_path_folder_object()
        if parent_object is None:
            return 'NO_ROOT_PATH'
        try:
            return parent_object.path()
        except (AttributeError, TypeError) as err:
            logging.getLogger('kabaret.smks_studio.file').warning(' '.join((
                '!!!! NOT PathMixin', str(err), str(parent_object), str(parent_object.__class__.__mro__)
            )))
            return 'NO_PARENT_PATH'
        
    def path(self):
        """
        Path of the object in the file system, combination of the path_dirname() function and path_basename() function
        this path might not exist in file system, it's just a representation of the object
        Returns:
            (str): path
        """
        return os.path.join(self.path_dirname(), self.path_basename())

    def repo_path(self):
        repo_root, repo_path = self.root().project().get_repo_path(self.path())
        return os.path.join(repo_root, repo_path)

    def path_exists(self):
        """
        Returns:
            (bool): does the path exists in file system
        """
        return os.path.exists(self.path())
        
    def _create_leaf_path(self, path):
        """
        Called by path_ensure_exists if the leaf does not exist in file system
        (leaf is the last bit of the path).

        Args:
            path (str): full path of the leaf

        Returns:
            (str): path
        """
        raise NotImplementedError('You must use one of the subclasses: FileMixin or FolderMixin.')
            
    def ensure_path_exists(self):
        """
        Ensures the path exists in file system, if not creates it
        Returns:
            (str): path
        """
        path = self.path()
        dirname, basename = os.path.split(path)
            
        if not os.path.exists(dirname):
            os.makedirs(dirname)
            
        path = os.path.join(dirname, basename)
        if not os.path.exists(path):
            self._create_leaf_path(path)
        
        return path

    def ensure_expected_folders_exist(self):
        """
        This will create folders expected under the current's object's path in file system, if they don't exist
        These folders will not (and should not) be represented in Kabaret
        """
        self.ensure_path_exists()
        for folder_name in self._expected_folders():
            folder_path = os.path.join(self.path(), folder_name)
            if not os.path.isdir(folder_path):
                os.mkdir(folder_path)

    def _expected_folders(self):
        """
        You can override this function or the EXPECTED_FOLDERS variable
        by returning a list folders that should be created under the current object's path
        These folders will not (and should not) be represented in Kabaret
        Returns:
            list[str]: list of folder names that are expected
        """
        return self.EXPECTED_FOLDERS

    def reset_path_content(self):
        self._create_leaf_path(self.path())

    @classmethod
    def filename_is_older_than_filename(cls, path, other_path):
        """
        Same as path_is_older_than_path, but you can specify arbitrary filenames.

        Args:
            path (str): first file path to compare
            other_path: second file path to compare

        Returns (bool): is the {path} older than the {other_path}

        """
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
    """
    Override of PathMixin to implement files
    """
    def _create_leaf_path(self, path):
        with open(path, 'w') as fh:
            fh.write(f"#\n# init file for {self.oid()}\n#\n")


class FolderMixin(PathMixin):
    """
    Override of PathMixin to implement folders
    """
    def _create_leaf_path(self, path):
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
