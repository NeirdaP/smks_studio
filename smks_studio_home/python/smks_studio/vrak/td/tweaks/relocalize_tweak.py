# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import fnmatch
import shutil
import os
import glob

from vrak.entities._base_entities import UtilWithTargets
from vrak.entities._base_entities import Param, BoolParam


class RelocalizeTweak(UtilWithTargets):

    from_path = Param("")
    to_path = Param("")
    pattern = Param("*")

    yetis = BoolParam(True)
    vdbs = BoolParam(True)
    proxies = BoolParam(True)
    bitmaps = BoolParam(True)
    vrscenes = BoolParam(True)
    # only_on_server = BoolParam(False)

    targets = Param('*')

    def __init__(self, eid, **params):
        super(RelocalizeTweak, self).__init__(eid, **params)

    @staticmethod
    def find_files_from_vray_path(path):
        parts = path.split('<')
        if len(parts) > 1:
            pattern = [parts[0]]
            for part in parts[1:]:
                tail, head = part.split('>', 1)
                pattern.append(head)
            pattern = '*'.join(pattern)
        else:
            pattern = path
        print(pattern.replace('#', '*'))
        return glob.glob(pattern.replace('#', '*'))

    @staticmethod
    def update_file(cook_context, old_path, new_path):
        cook_context.debug_log('Original file : %r, Target file : %r' % (new_path, old_path))
        if os.path.exists(new_path):
            cook_context.debug_log('Original file already exists')
            local_time = os.path.getctime(new_path)
            network_time = os.path.getctime(old_path)
            if network_time > local_time:
                cook_context.debug_log('Updating file...')
                shutil.copy2(old_path, new_path)
            else:
                cook_context.debug_log('No update needed')
        else:
            cook_context.debug_log('Copying file %s to %s' % (old_path, new_path))
            try:
                os.makedirs(os.path.dirname(new_path))
            except OSError:
                pass
            shutil.copy2(old_path, new_path)

    def localize(self, cook_context, original_path, destination):
        if not os.path.exists(original_path):
            if '<' not in original_path and '#.' not in original_path:
                cook_context.debug_log("Cannot find original file %r" % original_path)
                return original_path

        filepath, filename = os.path.split(original_path)
        if not destination.endswith(filename):
            new_path = os.path.join(destination, filename).replace('\\', '/')
        else:
            new_path = destination.replace('\\', '/')

        if '<' in original_path or '#.' in original_path:  # use vray attributes
            files = self.find_files_from_vray_path(original_path)
            if files:
                cook_context.debug_log('\n - ' .join(['Found path :'] + files))
                dest_dir = os.path.dirname(destination)
                for file in files:
                    self.localize(cook_context, file, dest_dir)
        else:
            self.update_file(cook_context, original_path, new_path)
        return new_path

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

    def post_cook(self, cook_context):

        from_path = self.from_path.replace('\\', '/')
        to_path = self.to_path.replace('\\', '/')
        pattern = self.pattern
        targets = self.targets

        yetis = self.yetis
        vdbs = self.vdbs
        proxies = self.proxies
        bitmaps = self.bitmaps
        vrscenes = self.vrscenes

        nodes_types = {
            'pgYetiVRay': yetis,
            'PhxShaderCache': vdbs,
            'GeomMeshFile': proxies,
            'BitmapBuffer': bitmaps,
            'VRayScene': vrscenes
        }

        nodes = self.get_nodes_from_pattern(cook_context, targets,
                                            '|'.join(type for type, enabled in nodes_types.items() if enabled))

        for node in nodes:
            cook_context.debug_log('Tweaking path for %s' % (node.name().split('_')[-1],))

            file_path = ''
            file_param = 'file'
            if node.has("file"):
                file_path = str(node.get('file')).replace('\\', '/')
            elif node.has("cache_path"):
                file_param = 'cache_path'
                file_path = str(node.get('cache_path')).replace('\\', '/')
            else:
                for param in node.getPluginParams():
                    if 'path' in param:
                        file_param = param
                        file_path = str(node.get(param)).replace('\\', '/')
                        break

            if not file_path:
                continue
            if from_path not in file_path:
                continue
            if pattern and pattern != '*':
                if not glob.glob(file_path, pattern):
                    continue

            new_path = file_path.replace(from_path, to_path)
            pre, ext = os.path.splitext(file_path)
            possible_extensions = [ext+'_MIPMAP.tx', 'tx', 'jpg', 'exr', 'png', 'tif', 'tiff', 'vdb', 'vrscene']

            found_ext = None
            for possible_ext in possible_extensions:
                if '<' in pre and '>' in pre:
                    if self.find_files_from_vray_path(pre + '.' + possible_ext):
                        found_ext = possible_ext
                        break
                elif os.path.exists(pre + '.' + possible_ext):
                    found_ext = possible_ext
                    break
            if found_ext:
                file_path = pre + '.' + found_ext
                cook_context.debug_log('Extension replacement has been processed successfully, new path is %r' % file_path)

            file_path = self.localize(cook_context, file_path, new_path)
            cook_context.debug_log('Forcing file for %s : %r' % (node.name(), file_path))
            node.set(file_param, str(file_path))
            # cook_context.debug_log('Update of %s.%s: %r' % (node.name(), file_param, node.get(file_param)))
