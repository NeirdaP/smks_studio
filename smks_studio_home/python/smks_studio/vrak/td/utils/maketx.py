'''



'''


import os
import contextlib

from vrak.entities._base_entities import Util, Param, BoolParam

#from .factories import SmksVrakEntityFactory

class GuardedError(ValueError):
    pass


#@SmksVrakEntityFactory.register
class MakeTx(Util):
    MIPMAP_STORE = 'E:/LOCAL_MIPMAP_STORE'
    MIPMAP_SUFFIX = '_MIPMAP.tx'
    MAKETX = None
    
    local = BoolParam(False)
    
    force_gamma = Param(0)
    
    def find_maketx(self):
        self.MAKETX = None
        self.log('Looking for maketx.exe')
        paths = (
            'T:/TOOLZ/SCRIPT/Maya/MAYA_2015/Scripts/RENDER/_maketx/maketx.exe',
        )
        for path in paths:
            self.log('  '+path)
            if os.path.exists(path):
                self.log('    Found!')
                self.MAKETX = '"%s"'%(path,)
                break
            
    def warn(self, msg, *format):
        self._ctx.log('WARNING: '+msg, *format)
    
    def log(self, msg, *format):
        self._ctx.log(msg, *format)
        
    def get_mipmap_path(self, map_path):
        '''
        Returns the (local) path of the mipmap path corresponding to the given map path.
        If no such path can be guessed, returns None.
        '''
        map_path = os.path.normpath(map_path).replace('\\', '/')
        if self.local:
            dir, base = os.path.split(map_path)
            try:
                drive, subpath = dir.split('/PROJECTS/')
            except ValueError, err:
                self.warn('get_mipmap_path error: %s', err)
                return None
            mipmap_path = '%s/%s/%s/%s%s'%(self.MIPMAP_STORE, drive.strip(':'), subpath, base, self.MIPMAP_SUFFIX)
            return mipmap_path
        else:
            return map_path+self.MIPMAP_SUFFIX
        
    def is_mipmap_path(self, path):
        return path.endswith(self.MIPMAP_SUFFIX)
    
    @contextlib.contextmanager
    def guarded_mipmap_action(self, mipmap_path):
        guard_path = mipmap_path+'.LOCK'
        if os.path.exists(guard_path):
            raise GuardedError(mipmap_path)
        
        with open(guard_path, 'w'):
            try:
                yield
            except:
                pass
        os.remove(guard_path)
        
    def make_mipmap(self, original_map_path, mipmap_path):
        '''
        Create a new mipmap from the original path.
        If such mipmap already exists, it will be overwritten.
    
        Returns the path of the created file or None if an error occurred.
        '''
        try:
            with self.guarded_mipmap_action(mipmap_path):
                out_dir = os.path.dirname(mipmap_path)
                if not os.path.exists(out_dir):
                    os.makedirs(out_dir)
                elif not os.path.isdir(out_dir):
                    self.warn('Cannot make mipmap %r: %r is exists but is not a folder.', mipmap_path, out_dir)
                    return None
            
                cmd = ' '.join([self.MAKETX, '-u', '-o', mipmap_path, original_map_path])
                self.log('Executing cmd: %s', cmd)
                try:
                    result = os.system(cmd)
                except Exception, err:
                    self.warn('error while generating the mipmap %r from %s (%s)', mipmap_path, original_map_path, err)
                    return None
                else:
                    if result:
                        self.warn('generating the mipmap %r from %s returned the error code %r.', mipmap_path, original_map_path, result)
                            
                return mipmap_path
            
        except GuardedError:
            self.warn('error while generating the mipmap %r: GUARDED', mipmap_path)
            return None
        
    def update_mipmap(self, original_map_path, mipmap_path):
        '''
        Updates the given mipmap file if needed.
        '''
        if not os.path.isfile(original_map_path):
            self.warn('Could not find the map %r used to generate the mipmap %r', original_map_path, mipmap_path)
            return None
    
        if not os.path.exists(mipmap_path):
            return self.make_mipmap(original_map_path, mipmap_path)
    
        original_mtime = os.path.getmtime(original_map_path)
        mipmap_mtime = os.path.getmtime(mipmap_path)
        if original_mtime > mipmap_mtime:
            return self.make_mipmap(original_map_path, mipmap_path)
    
        # no need to update, but still need to use:
        return mipmap_path
    
    def prepare_map(self, path):
        '''
        Checks that the given path is the path of a mipmaped file and return None.
        If the path is not the path of a mipmaped file, returns the path 
        to the mipmaped file corresponding to the given one.
        '''
        self.log('Preparing MipMap for %r', path)
        # if self.is_mipmap_path(path):
        #     return None
        mipmap_path = self.get_mipmap_path(path)
        if not mipmap_path:
            self.warn('Could not guess the mipmap to use with %r (is it in "P:/PROJECT/" ?)', path)
            return None
        return self.update_mipmap(path, mipmap_path)

    def prepare_udim(self, path):
        '''
        Checks that the given path is the path of a mipmaped file and return None.
        If the path is not the path of a mipmaped file, returns the path 
        to the mipmaped file corresponding to the given one.
        '''
        self.log('Preparing MipMap for %r', path)
        # if self.is_mipmap_path(path):
        #     return None
        mipmap_path = self.get_mipmap_path(path)
        if not mipmap_path:
            self.warn('Could not guess the mipmap to use with %r (is it in "P:/PROJECT/" ?)', path)
            return None

        for i in range(1001,1021):
            udim_path = path.replace('<UDIM>', str(i))
            if os.path.isfile(udim_path):
                self.warn('UDIM map %r found', udim_path )
                self.prepare_map( udim_path )

        return mipmap_path


    def post_cook(self, cook_context):
        '''
        Looks for all maps used in the vray scene and changes them to mipmaped versions if needed.
        The mipmap will be updated if older than the original map used.
        '''
        self._ctx = cook_context # ugly... but I don't have time to refactor now...
        with cook_context.log_section('MipMapper'):
            self.find_maketx()
            if self.MAKETX is None:
                self.warn('Could not find maketx, aborting')
                return
            vray = cook_context.get_vray()
            bitmap_buffers = vray.utils.findByType('BitmapBuffer')
            nb = len(bitmap_buffers)
            for i, bitmap_buffer in enumerate(bitmap_buffers):
                path = bitmap_buffer.get('file')
                cook_context.log('Path %i/%i: %s', i, nb, path)
                if '.tx' in path:
                    new_path = path
                elif '<UDIM>' in path:
                    new_path =self.prepare_udim(path)
                else:
                    new_path = self.prepare_map(path)
#                print '?', path
#                print '>', new_path
                if new_path:
                    self.log('Overriding image path with _MIPMAP.exr')
                    bitmap_buffer.set('file', new_path.replace('/_WORK_/', '/System/Admin/Repository/'))
                    if self.force_gamma != 0:
                        bitmap_buffer.set('color_space', 1)
                        bitmap_buffer.set('gamma', float(self.force_gamma))
        self._ctx = None

#        textureAlpha = vray.utils.findByType('TexBitmap')
#        for texture_alpha in textureAlpha:
#            texture_alpha.set('alpha_from_intensity', 1)

        