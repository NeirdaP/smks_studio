import fnmatch
import shutil
import os
import glob

from vrak.entities._base_entities import Geom
from vrak.entities._base_entities import Param, BoolParam


class BitmapTweak(Geom):

    extension = Param()
    auto_find = BoolParam(False)
    filter_map = BoolParam(False)
    targets = Param('*')
    use_cache = BoolParam(False)
    proxy = BoolParam(False)

    def __init__(self, eid, **params):
        super(BitmapTweak, self).__init__(eid, **params)
        self.local_dir = ''

    @staticmethod
    def find_files_from_vray_path(path):
        parts = path.split('<')
        pattern = [parts[0]]
        for part in parts:
            tail, head = part.split('>', 1)
            pattern.append(head)
            pattern = '*'.join(pattern)
        return glob.glob(pattern)

    @staticmethod
    def update_file(cook_context, local_path, distant_path):
        cook_context.debug_log('Local file : %r, Network file : %r' % (local_path, distant_path))
        if os.path.exists(local_path):
            cook_context.debug_log('Bitmap already exists')
            local_time = os.path.getctime(local_path)
            network_time = os.path.getctime(distant_path)
            if network_time > local_time:
                cook_context.debug_log('Updating bitmap...')
                shutil.copy2(distant_path, local_path)
            else:
                cook_context.debug_log('No update needed')
        else:
            cook_context.debug_log('Copying file %s to %s' % (distant_path, local_path))
            shutil.copy2(distant_path, local_path)

    @staticmethod
    def get_app_data_folder(subfolder=''):
        import platform
        system = platform.system()
        folder = '/usr/share'
        if system == 'Windows':
            folder = os.environ['APPDATA']
        if subfolder:
            folder = folder + '/' + subfolder
        return folder

    def localize(self, cook_context, network_file, local_dir):
        if not os.path.exists(network_file):
            if '<' not in network_file:
                raise RuntimeError("Cannot find file %r" % network_file)

        filepath, filename = os.path.split(network_file)
        local_file = os.path.join(local_dir, filename).replace('\\', '/')

        if '<' in network_file:  # use vray attributes
            files = self.find_files_from_vray_path(network_file)
            if files:
                cook_context.debug_log('\n - ' .join(['Found path :'] + files))
                for file in files:
                    self.localize(cook_context, file, local_dir)
        else:
            self.update_file(cook_context, local_file, network_file)
        return local_file

    def map_to_proxy(self, cook_context, path):
        if not os.path.exists(path):
            if '<' not in path:
                raise RuntimeError("Cannot find file %r" % path)

        filepath, filename = os.path.split(path)
        proxy_dir = os.path.join(filepath, 'proxy').replace('\\', '/')

        # Looking for directory and create it if needed
        if not os.path.exists(proxy_dir):
            os.makedirs(proxy_dir)
        proxy_file = os.path.join(proxy_dir, filename)
        network_file = path

        if '<' in path:  # use vray attributes
            files = self.find_files_from_vray_path(network_file)
            if files:
                cook_context.debug_log('\n - ' .join(['Found path :'] + files))
                for file in files:
                    self.localize(cook_context, file, proxy_dir)
        else:
            self.update_file(cook_context, proxy_file, network_file)
        return proxy_file

    def pre_cook(self, cook_context):
        local_dir = self.get_app_data_folder('VRAK')

        # Looking for directory and create it if needed
        if not os.path.exists(local_dir):
            os.makedirs(local_dir)
        self.local_dir = local_dir

    def post_cook(self, cook_context):

        targets = self.targets
        extension = self.extension
        auto_find = self.auto_find
        proxy = self.proxy
        use_cache = self.use_cache
        filter_map = self.filter_map

        if not targets:
            cook_context.log('No shape set. Aborting...')
            return

        bitmap_buffers = cook_context.get_vray().utils.findByType('BitmapBuffer')
        nodes = [bitmap for bitmap in bitmap_buffers if fnmatch.fnmatch(bitmap.name(), targets)]

        if nodes:
            for node in nodes:
                cook_context.debug_log('Tweaking bitmap for %s' % (node.name().split('_')[-1],))
                file_path = str(node.get('file')).replace('\\', '/')
                if len(file_path):
                    pre, ext = os.path.splitext(file_path)

                    possible_extensions = []
                    if extension:
                        possible_extensions = [extension, ext+'_MIPMAP.'+extension]
                    if auto_find:
                        possible_extensions += ['tx', 'jpg', 'exr', 'png', 'tif', 'tiff']

                    found_ext = None
                    for possible_ext in possible_extensions:
                        if '<' in pre:
                            if self.find_files_from_vray_path(pre + '.' + possible_ext):
                                found_ext = possible_ext
                                break
                        elif os.path.exists(pre + '.' + possible_ext):
                            found_ext = possible_ext
                            break
                    if found_ext:
                        file_path = pre + '.' + found_ext
                        cook_context.debug_log('Extension replacement has been processed successfully, new path is %r'
                                               % file_path)

                    if use_cache:
                        try:
                            file_path = self.localize(cook_context, file_path, self.local_dir)
                        except RuntimeError as e:
                            print e.message + " for %r" % node.name()

                    if proxy:
                        try:
                            file_path = self.map_to_proxy(cook_context, file_path)
                        except RuntimeError as e:
                            print e.message + " for %r" % node.name()

                    cook_context.debug_log('Forcing file for %s : %s' % (node.name(), file_path))
                    node.set('file', file_path)

                    if filter_map:
                        node.set('filter_type', 1)
                        node.set('filter_blur', 1)
                        node.set('interpolation', 0)
