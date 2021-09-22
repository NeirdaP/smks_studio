import os
import contextlib
import subprocess
import re

from vrak.entities._base_entities import Util, Param, BoolParam


class GuardedError(ValueError):
    pass


@contextlib.contextmanager
def lock_file(file_pathc):
    guard_path = file_pathc + '.LOCK'
    if os.path.exists(guard_path):
        raise GuardedError(file_pathc)

    with open(guard_path, 'w'):
        try:
            yield
        except:
            pass
    os.remove(guard_path)


class MakeTx(Util):
    MIPMAP_STORE = 'LOCAL_MIPMAP_STORE'

    EXE = r"I:\bin\OpenImageIO\bin\maketx.exe"
    DEFAULT_CONFIG = r"P:\SYSTEM\OpenColorIO-Configs\aces_1.2\config.ocio"
    
    local = BoolParam(False)
    handle_color_space = BoolParam(True)
    color_space_config = Param(DEFAULT_CONFIG)

    def get_mipmap_path(self, map_path):
        '''
        Returns the (local) path of the mipmap path corresponding to the given map path.
        If no such path can be guessed, returns None.
        '''
        import tempfile
        map_path = os.path.normpath(map_path).replace('\\', '/')

        if self.local and '/' in map_path:
            mipmap_local_path = os.path.join(tempfile.gettempdir(), self.MIPMAP_STORE)
            map_folder, map_file = map_path.rsplit('/', 1)
            parent_folder = '/'.join(map_folder.split('/')[-3:])
            map_path = '%s/%s/%s' % (mipmap_local_path, parent_folder, map_file)
        extension = map_path.split(".")[-1]
        return map_path.replace(extension, "tx")

    def make_mipmap(self, src, dst, cook_context, input_space='', output_space=''):
        '''
        Create a new mipmap from the original path.
        If such mipmap already exists, it will be overwritten.
    
        Returns the path of the created file or None if an error occurred.
        '''
        import maya.cmds

        out_dir = os.path.dirname(dst)
        color_space_config = maya.cmds.colorManagementPrefs(q=True, configFilePath=True)
        try:
            os.makedirs(out_dir)
        except OSError:
            pass
        try:
            with lock_file(dst):
                cmd = ["cmd", "/C", self.EXE, "-v", "--oiio", "--checknan", "--filter",
                                                "lanczos3"]
                if color_space_config and input_space != output_space:
                        cmd += ["-colorconfig", color_space_config, "--colorconvert", input_space, output_space]
                cmd += [src, '-o', dst]
                process = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                out, err = process.communicate()
                if err:
                    raise RuntimeError(err.decode('UTF-8'))
                if b"ERROR" in out:
                    raise RuntimeError(out.decode('UTF-8'))
        except Exception as e:
            cook_context.warn('error while generating the mipmap %r: %s', src, str(e))
            return None
        
    def update_mipmap(self, original_map_path, mipmap_path, cook_context, input_space='', output_space=''):
        '''
        Updates the given mipmap file if needed.
        '''
        if not os.path.isfile(original_map_path):
            cook_context.warn('Could not find the map %r used to generate the mipmap %r', original_map_path, mipmap_path)
            return None

        if not os.path.exists(mipmap_path):
            return self.make_mipmap(original_map_path, mipmap_path, cook_context, input_space, output_space)

        original_mtime = os.path.getmtime(original_map_path)
        mipmap_mtime = os.path.getmtime(mipmap_path)
        if original_mtime > (mipmap_mtime+10):
            self.make_mipmap(original_map_path, mipmap_path, cook_context, input_space, output_space)
        else:
            cook_context.log("SKIP %r, already updated." % mipmap_path)
    
    def prepare_map(self, path, cook_context, input_space='', output_space=''):
        '''
        Checks that the given path is the path of a mipmaped file and return None.
        If the path is not the path of a mipmaped file, returns the path
        to the mipmaped file corresponding to the given one.
        '''
        # if self.is_mipmap_path(path):
        #     return None
        mipmap_path = self.get_mipmap_path(path)
        cook_context.log('Preparing MipMap for %r (MipMap file:%r)', path, mipmap_path)
        self.update_mipmap(path, mipmap_path, cook_context, input_space, output_space)
        return mipmap_path

    def prepare_udim(self, image_path, cook_context, input_space='', output_space=''):
        '''
        Checks that the given image path is the path of a mipmaped file and return None.
        If the path is not the path of a mipmaped file, returns the path 
        to the mipmaped file corresponding to the given one.
        '''
        mipmap_path = self.get_mipmap_path(image_path)
        cook_context.log('Preparing UDIM MipMap for %r (MipMap file:%r)', image_path, mipmap_path)

        folder = os.path.dirname(image_path)
        regex = os.path.basename(image_path).replace('<UDIM>', "(\d{4})")  # Replace UDIM by a number with 4 digits
        print(regex)
        files = [os.path.join(folder, f) for f in os.listdir(folder) if re.match('%s' % regex, f)]
        print(files)
        print(os.listdir(folder))
        for file in files:
            print('Looking for %r to prepare' % file)
            if os.path.isfile(file):
                cook_context.log('UDIM map %r found', file)
                self.prepare_map(file, cook_context, input_space, output_space)
        """ Old way to get all the UDIM files
        for i in range(1001, 1040):  # Be careful because it can make
            udim_path = path.replace('<UDIM>', str(i))
            print('Looking for %r' % udim_path)
            if os.path.isfile(udim_path):
                cook_context.log('UDIM map %r found', udim_path)
                self.prepare_map(udim_path, cook_context, input_space, output_space)
        """
        return mipmap_path

    def post_cook(self, cook_context):
        '''
        Looks for all maps used in the vray scene and changes them to mipmaped versions if needed.
        The mipmap will be updated if older than the original map used.
        '''
        import maya.cmds

        with cook_context.log_section('MipMapper'):
            vray = cook_context.get_vray()
            nodes = vray.utils.findByType("*BRDF*")+vray.utils.findByType("*Color*")+vray.utils.findByType("Tex*")
            tex_bitmaps = dict()

            for node in nodes:  # Pass through all Vray nodes
                for param in node.params(onlyExisting=True):  # Pass trough all param available
                    value = node.get(param)
                    if isinstance(value, vray.pluginoutput.PluginOutput):
                        value = value.plugin
                    if isinstance(value, vray.plugin.Plugin):
                        if value.type() == "TexBitmap":
                            if value.name() not in tex_bitmaps:
                                tex_bitmaps[value.name()] = (value, [])
                            tex_bitmaps[value.name()][1].append((node, param))

            color_space_config = str(maya.cmds.colorManagementPrefs(q=True, configFilePath=True))
            for i, tex_bitmap in enumerate(tex_bitmaps.values()):
                output_space = str(maya.cmds.colorManagementPrefs(q=True, renderingSpaceName=True))
                tex_bitmap, affected_nodes = tex_bitmap
                bitmap_buffer = tex_bitmap.get('bitmap')
                path = bitmap_buffer.get('file').replace('\\', '/')
                input_space = ''
                if self.handle_color_space and color_space_config:
                    src_upper = os.path.basename(path).upper()
                    if any((texture_type in src_upper for texture_type in
                            ["_RGB", "_DIFFUSE", "_BASECOLOR", "_SPECULAR"])):
                        input_space = "Utility - Rec.709 - Camera"

                if 'KABARET_PROJECTS':
                    path = path.replace('/WORK/', '/System/RVS/Repo/')
                if '<UDIM>' in path:
                    new_path = self.prepare_udim(path, cook_context, input_space=input_space, output_space=output_space)
                else:
                    new_path = self.prepare_map(path, cook_context, input_space=input_space, output_space=output_space)
                if os.path.isdir(os.path.dirname(new_path)):
                    bitmap_buffer.set('file', new_path)
                print(input_space, output_space)
                if input_space:
                    converted_bitmap = vray.utils.create('TexOCIO', "Converted_"+bitmap_buffer.name())
                    converted_bitmap.set('basemap', tex_bitmap)
                    converted_bitmap.set('config_file', color_space_config)
                    converted_bitmap.set('colorspace_in', output_space)
                    converted_bitmap.set('colorspace_out', output_space)
                    for node, param in affected_nodes:
                        value = node.get(param)
                        if value == tex_bitmap:
                            cook_context.debug_log("Replace %r by %r" % (tex_bitmap.name(), converted_bitmap.name()))
                            node.set(param, converted_bitmap)
                        elif isinstance(value, vray.pluginoutput.PluginOutput):
                            if value.plugin == tex_bitmap:
                                node.set(param, converted_bitmap.output(value.param))
