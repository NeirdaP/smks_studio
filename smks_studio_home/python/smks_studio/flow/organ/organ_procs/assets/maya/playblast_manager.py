from __future__ import with_statement

import contextlib
import getpass
import glob
import os
import time

# from smks.neopipe.tools import rvs as rvs_tools

# from smks_maya.sceneio.current import current_scene
# from smks_maya.sceneio.save import ExtraDialogOptions, show_dialog

# THE_PANEL = None

MOV = 'MOV'
SEQ = 'SEQ'
_DISPLAY_TYPE_TO_MENU_NAME = {
    'NURBSCurves': 'NurbsCurvesItemPB',
    'NURBSSurfaces': 'NurbsSurfacesItemPB',
    'PolyMeshes': 'PolymeshesItemPB',
    'SubdivSurfaces': 'SubdivSurfacesItemPB',
    'Planes': 'PlanesItemPB',
    'Lights': 'LightsItemPB',
    'Cameras': 'CamerasItemPB',
    'Joints': 'JointsItemPB',
    'IKHandles': 'IkHandlesItemPB',
    'Deformers': 'DeformersItemPB',
    'Dynamics': 'DynamicsItemPB',
    'Particle Instancers': 'ParticleInstancersItemPB',
    'Fluids': 'FluidsItemPB',
    'HairSystems': 'HairSystemsItemPB',
    'Follicles': 'FolliclesItemPB',
    'NCloths': 'NClothsItemPB',
    'NParticles': 'NParticlesItemPB',
    'NRigids': 'NRigidsItemPB',
    'DynamicConstraints': 'DynamicConstraintsItemPB',
    'Locators': 'LocatorsItemPB',
    'Dimensions': 'DimensionsItemPB',
    'Pivots': 'PivotsItemPB',
    'Handles': 'HandlesItemPB',
    'Textures': 'TexturesItemPB',
    'Strokes': 'StrokesItemPB',
    'MotionTrails': 'MotionTrailsItemPB',
    'CVs': 'NurbsCVsItemPB',
    'Hulls': 'NurbsHullsItemPB',
    'Grid': 'GridItemPB',
    'HUD': 'HUDItemPB',
    'SelectionHighlighting': 'SelectionItemPB',
}
ALL_DISPLAY_TYPES = _DISPLAY_TYPE_TO_MENU_NAME.keys()


class _DisplayOption(object):

    def __init__(self):
        super(_DisplayOption, self).__init__()
        
        self.w = None
        self.active = True
        self._to_restore = None

    def name(self):
        raise NotImplementedError()

    def build_controls(self, ctrl_widget, parent):
        self.w = ctrl_widget._add_check(parent, self.name())
        self.w.stateChanged.connect(self._on_control_change)
        self.update_controls()

    def update_controls(self):
        if self.w is None:
            return
        self.w.setChecked(self.active)

    def _on_control_change(self):
        self.active = self.w.isChecked()
        print(self.name(), self.active)

    def set_active(self, b):
        """
        Tells whether the option is active or not (should be applied when blasting)
        """
        self.active = b and True or False
        self.update_controls()

    def set_default(self):
        self.active = True
        self.update_controls()

    def _store_to_restore(self, maya):
        self._to_restore = None

    def _apply(self, maya):
        raise NotImplementedError()

    def _get_maya(self):
        try:
            import maya
            import maya.cmds
        except ImportError:
            print('WARNING: DisplayOption %r could no find maya.cmds, aborting.' % (self.name(),))
            return None
        return maya

    def apply(self):
        print('----apply', self.name(), self.active)
        self._to_restore = None

        maya = self._get_maya()
        if maya is None:
            return

        self._store_to_restore(maya)
        self._apply(maya)

    def _restore(self, maya):
        raise NotImplementedError()

    def restore(self):
        if self._to_restore is None:
            return

        maya = self._get_maya()
        if maya is None:
            return
            
        return self._restore(maya)


class AmbiantOcclusionDisplayOption(_DisplayOption):

    def name(self):
        return 'Ambiant Occlusion'
        
    def set_default(self):
        self.active = False
        self.update_controls()

    def _store_to_restore(self, maya):
        self._to_restore = maya.cmds.getAttr("hardwareRenderingGlobals.ssaoEnable")

    def _apply(self, maya):
        v = self.active and 1 or 0
        maya.cmds.setAttr("hardwareRenderingGlobals.ssaoEnable", v)

    def _restore(self, maya):
        maya.cmds.setAttr("hardwareRenderingGlobals.ssaoEnable", self._to_restore)

class MotionBlurDisplayOption(_DisplayOption):

    def name(self):
        return 'Motion Blur'
        
    def set_default(self):
        self.active = False
        self.update_controls()

    def _store_to_restore(self, maya):
        self._to_restore = maya.cmds.getAttr("hardwareRenderingGlobals.motionBlurEnable")

    def _apply(self, maya):
        v = self.active and 1 or 0
        maya.cmds.setAttr("hardwareRenderingGlobals.motionBlurEnable", v)

    def _restore(self, maya):
        maya.cmds.setAttr("hardwareRenderingGlobals.motionBlurEnable", self._to_restore)

class DepthOfFieldDisplayOption(_DisplayOption):

    def name(self):
        return 'Depth Of Field'
        
    def set_default(self):
        self.active = False
        self.update_controls()

    def _get_cam(self, maya):
        panel = maya.cmds.getPanel(withFocus=True)
        try:
            cam = maya.cmds.modelPanel(panel, query=True, camera=True)
        except RuntimeError:
            import traceback
            traceback.print_exc()
            raise Exception('Please activate the viewport to blast!')
        return cam

    def _store_to_restore(self, maya):
        self._to_restore = {}
        cam = self._get_cam(maya)
        self._to_restore['cam'] = cam
        self._to_restore['dop'] = maya.cmds.getAttr(cam+'.depthOfField')

    def _apply(self, maya):
        cam = self._to_restore['cam']
        v = self.active and 1 or 0
        maya.cmds.setAttr(cam+'.depthOfField', v)

    def _restore(self, maya):
        cam = self._to_restore['cam']
        value = self._to_restore['dop']
        maya.cmds.setAttr(cam+'.depthOfField', value)

class AntiAliasingDisplayOption(_DisplayOption):

    def name(self):
        return 'Anti-Aliasing'
        
    def set_default(self):
        self.active = False
        self.update_controls()

    def _store_to_restore(self, maya):
        self._to_restore = {
            'multiSampleEnable': maya.cmds.getAttr("hardwareRenderingGlobals.multiSampleEnable"),
            'lineAAEnable': maya.cmds.getAttr("hardwareRenderingGlobals.lineAAEnable")
        }

    def _apply(self, maya):
        v = self.active and 1 or 0
        maya.cmds.setAttr("hardwareRenderingGlobals.multiSampleEnable", v)
        maya.cmds.setAttr("hardwareRenderingGlobals.lineAAEnable", v)

    def _restore(self, maya):
        maya.cmds.setAttr("hardwareRenderingGlobals.multiSampleEnable", self._to_restore['multiSampleEnable'])
        maya.cmds.setAttr("hardwareRenderingGlobals.lineAAEnable", self._to_restore['lineAAEnable'])

ALL_DISPLAY_OPTION_TYPES = ()
try:
    import maya.cmds
except ImportError:
    pass
else:
    if maya.cmds.about(version=True) == '2015':
        ALL_DISPLAY_OPTION_TYPES = (
            AmbiantOcclusionDisplayOption,
            MotionBlurDisplayOption,
            DepthOfFieldDisplayOption,
            AntiAliasingDisplayOption,
        )

class Error(Exception):
    pass

class BlastInfos(object):
    INFO_ATTRS = (
        'user',
        'start',
        'end',
        'width',
        'height',
        'scale',
        'bg_color',
        'supa_distord_compatible',
        'display_types',
        'display_options',
        'timestamp',
        'published_version',
    )
    
#    @classmethod
#    def blast_path(cls):
#        path, named_scene = current_scene()
#        if named_scene is None:
#            raise Error('Can\'t Blast if the scene is not correctly named!')
#        blast_path = named_scene.to(
#            Group=None, types=['Blast', 'LocalFolder'], extension=''
#        )
#        store = blast_path.find_key('Store')
#        store.to_temp()
#        return blast_path

    @classmethod
    def trash_path(cls):
        path = r'E:\Temp\PLAYBLAST_TRASH'
        if os.path.exists(path):
            if not os.path.isdir(path):
                raise Error('TRASH PATH IS NOT A FOLDER: %s'%path)
            return path
        os.mkdir(path)
        return path
        
    @classmethod
    def get_history(cls, blast_path):
        
        if not os.path.exists(blast_path):
            print("BLAST PATH DOES NOT EXISTS", blast_path)
            os.makedirs(blast_path)
        
        blasts = []
        for blast_id in os.listdir(blast_path):
            blast_dir = blast_path+'/'+blast_id
            #print 'Loading Blast Infos:', blast_dir.path
            blast = cls()
            blast.load(blast_dir)
            blasts.append(blast)
        
        if blasts and blasts[-1].has_seq:
            blasts[-1].can_publish = (not blasts[-1].published_version) and True or False
        
        return blasts
    
    @classmethod
    def create(cls, blast_path, start, end, width, height, scale, bg_color, supa_distord_compatible, display_types, display_options):
        path = blast_path
        timestamp = time.time()
        blast_dir = str(int(timestamp))
        blast_path = path+'/'+blast_dir
        i = 0
        while os.path.exists(blast_path):
            i += 1
            blast_path = path / ('%s_%s' % (blast_dir,i))
            
        print('Creating Blast Infos:', blast_path)
        os.makedirs(blast_path)
        blast = cls()
        blast.path = blast_path
        blast.exists = True
        
        blast.user = os.environ['USERNAME']
        blast.published_version = None
        blast.start = start
        blast.end = end
        blast.width = width
        blast.height = height
        blast.scale = scale
        blast.bg_color = bg_color
        blast.supa_distord_compatible = supa_distord_compatible
        blast.display_types = display_types
        blast.display_options = display_options # list of option_type_str:active_bool
        blast.timestamp = timestamp
        blast.has_mov = type == MOV
        blast.has_seq = type == SEQ
        blast.seq_disk_range = (-1, -1)
        
        blast.write_infos()
        return blast
        
    def __init__(self):
        self.path = None
        self.exists = False
        self.user = 'NoUser'
        self.start = -1
        self.end = -1
        self.width = -1
        self.height = -1
        self.scale = 1
        self.bg_color = (160,160,160)
        self.supa_distord_compatible = False
        self.display_types = '???'
        self.display_options = []
        self.has_mov = False
        self.has_seq = False
        self.seq_disk_range = (-1, -1)
        self.timestamp = 0
        self.can_publish = False
        self.published_version = None
        
    def info_name(self):
        return 'infos.py'
    
    def movie_name(self):
        return os.path.basename(os.path.dirname(self.path))+'.avi'
#        path = self.named_path.to(
#            FileOrFolder=None, 
#            types=['Blast'], extension='avi'
#        )
#        return path.name
    
    def movie_path(self):
        '''this is the abs path of the movie'''
        return self.path+'/MOV/'+self.movie_name()
    
    def seq_pattern(self, frame_pattern='*'):
        return os.path.basename(os.path.dirname(self.path))+('.%s.png' % (frame_pattern,))
#        path = self.named_path.to(
#            FileOrFolder=None, 
#            types=['Blast'], extension='%s.png'%frame_pattern
#        )
#        return path.name
    
    def seq_path(self):
        '''this is the abs path of the sequence folder'''
        return self.path+'/SEQ'
    
    def load(self, path):
        self.path = path
        if not os.path.exists(path):
            self.exists = False
            return
        self.exists = True
        
        # -- Infos
        self.start = -1
        self.end = -1
        self.width = -1
        self.height = -1
        self.scale = 1
        self.bg_color = (160,160,160)
        self.supa_distord_compatible = False
        self.display_types = '???'
        self.display_options = []
        self.timestamp = 0
        self.published_version = None
        infos_path = path+'/'+self.info_name()
#        print '   Infos', infos_path.path
        if os.path.exists(infos_path):
            execfile(infos_path, {}, {'blast':self})
        else:
            print('Could not find info file %r'%infos_path)
        
        # -- MOVIE 
        self.has_mov = False
        movie_path = self.movie_path()
        if os.path.exists(movie_path):
            self.has_mov = True
        #print '   Mov', self.has_mov, movie_path
        
        # -- IMAGES 
        self.has_seq = False
        self.seq_disk_range = (-1, -1)
        seq_path = self.seq_path()
        seq_pattern = self.seq_pattern()
        self.seq_disk_range = self.get_seq_range(seq_path, seq_pattern)
        if -1 not in self.seq_disk_range:
            self.has_seq = True
        #print '   Seq', self.has_seq, '/'.join((seq_path, seq_pattern))
        
    def write_infos(self, allow_overwrite=False):
        infos_path = self.path+'/'+self.info_name()
        if not allow_overwrite and os.path.exists(infos_path):
            raise Error('Could not save infos: file %r exists'%infos_path)
        with open(infos_path, 'wb') as w:
            for attr in self.INFO_ATTRS:
                w.write('blast.%s = %r\n' % (attr, getattr(self, attr)))
        
    def get_seq_range(self, seq_path, seq_pattern):
        images = glob.glob1(seq_path, seq_pattern)
        start = 99999999
        end = -1
        for image in images:
            s, f, e = image.rsplit('.', 2)
            try:
                f = int(f)
            except ValueError:
                f = start
            else:
                if start > f:
                    start = f
                elif f > end:
                    end = f
        #print '   ', seq_path, seq_pattern, start, end
        return start, end

    def delete(self):
        if not self.exists:
            return   
        src = self.path
        dst = '%s/%s' % (self.trash_path(), os.path.basename(self.path),)
        while os.path.exists(dst):
            dst +='_1'
        try:
            os.rename(src, dst)
        except:
            pass
    
#    def publish_path(self):
#        # we don't use self.named_path here because its Store
#        # has a path override and we don't want to 
#        # remove it (and mess up the local paths)
#        path, named_scene = current_scene()
#        if named_scene is None:
#            raise Error('Can\'t Publish Blast if the scene is not correctly named!')
#        publish_path = named_scene.to(
#            Group=None, types=['Blast'], extension=''
#        )
#        return publish_path


class PlayBlastManager(object):
    
    def __init__(self, montage_range_value, play_seq_action,
                 play_movie_action, play_bab_action, explore_action,
                 publish_blast_action, local_path, scene_path):
        """
        :param montage_range_value: value which give the blast range or None,
               if set, the value must have a 'get' function which returns a float tuple
        :param play_seq_action: play sequence action or None
        :param play_movie_action: play movie action or None
        :param play_bab_action: play bab action or None
        :param explore_action: explore action or None
        :param publish_blast_action: publish blast action or None
        :param local_path: destination of blast in local machine
        :param scene_path: maya scene path
        """
        super(PlayBlastManager, self).__init__()
        
        self.montage_range_value = montage_range_value
        self.play_seq_action = play_seq_action
        self.play_movie_action = play_movie_action
        self.play_bab_action = play_bab_action
        self.explore_action = explore_action
        self.publish_blast_action = publish_blast_action
        
        self.local_path = local_path
        self.scene_path = scene_path

    def _assert_current_scene(self):
        maya_scene = maya.cmds.file(query=True, sceneName=True)
        if not maya_scene.replace('\\', '/') == self.scene_path.replace('\\', '/'):
            print('CURRENT MAYA SCENE:', maya_scene)
            print('MANAGER SCENE     :', self.scene_path)
            raise Exception('The current scene is not:\n  %s\nPlease close and reopen the PlayBlast Manager.' % (self.scene_path,))
    
    def _get_maya(self):
        self._assert_current_scene()
        try:
            import maya.cmds #@UnusedImport
            import maya.mel  #@UnusedImport
        except ImportError:
            raise Error("You cannot blast outside of Maya.")
        return maya

    def get_selected_frame_range(self):
        maya = self._get_maya()
    
        try:
            playback_widget = maya.mel.eval('$tmpVar=$gPlayBackSlider')
        except RuntimeError:
            raise Error('Could not find maya\'s playback widget.')
        
        if not maya.cmds.timeControl(playback_widget, rangeVisible=True, query=True):
            # fall back to playback range:
            return self.get_playback_range()
        
        str_range = maya.cmds.timeControl(playback_widget, range=True, query=True)
        try:
            start, end = [int(i) for i in str_range.strip('"').split(':')]
        except Exception as err:
            raise Error(str(err))
        
        return start, end

    def get_animation_range(self):
        maya = self._get_maya()
    
        try:
            s = int(maya.cmds.playbackOptions(q=True, animationStartTime=True))
            e = int(maya.cmds.playbackOptions(q=True, animationEndTime=True))
        except Exception as err:
            raise Error(str(err))
        return s, e

    def get_playback_range(self):
        maya = self._get_maya()
    
        try:
            s = int(maya.cmds.playbackOptions(q=True, minTime=True))
            e = int(maya.cmds.playbackOptions(q=True, maxTime=True))
        except Exception as err:
            raise Error(str(err))
        return s, e

    def get_history(self):
        self._assert_current_scene()
        return BlastInfos.get_history(self.local_path)

    def blast(self, type, start, end, width, height, scale, bg_color, supa_distord_compatible, display_types, display_options):
        self._assert_current_scene()
        blast = BlastInfos.create(self.local_path, start, end, width, height, scale, bg_color, supa_distord_compatible, display_types, display_options)
        print('Blast Created:', blast.path)
        self._do_blast(type, blast)
        return blast

    def blast_missing_range(self, blast):
        raise Error('This function is not yet implemented')

    def _apply_playblast_display(self, display_types):
        maya = self._get_maya()

        print('APPLYING PLAYBLAST DISPLAY>>>')
        try:
            for type, menu_name in _DISPLAY_TYPE_TO_MENU_NAME.iteritems():
                print('  ', type, menu_name, type in display_types)
                maya.cmds.optionVar(intValue=('playblastShow%s'%type, type in display_types))
                maya.mel.eval('updatePlayblastMenus("playblastShow%s", "show%s");' % (type,menu_name))
        except RuntimeError, err:
            print ("Error cannot update display: %r" % err)
        print('<<<')
    
    def _apply_display_override(self, supa_distord_compatible):
        maya = self._get_maya()
    
        restore_data = {}
        
        model_panel = maya.cmds.getPanel(wf=True)
        try:
            maya.cmds.modelEditor(model_panel, q=True)
        except:
            raise Exception("Please select the view to blast !")
        
        print('APPLYING MODELPANEL DISPLAY', model_panel)
        
        restore_data['model_panel'] = model_panel
        
        cam = maya.cmds.modelEditor(model_panel, q=True, camera=True)
        cam_overscan = maya.cmds.getAttr(cam+'.overscan')
        
        panZoomEnabled = maya.cmds.getAttr(cam+'.panZoomEnabled')
        print('------------> STORING PAN ZOOM and DEACTIVATING IT:', panZoomEnabled)
        maya.cmds.setAttr(cam+'.panZoomEnabled', 0)

        print('------> SUPA BLAST OVERSCAN BEFORE BLAST:', cam_overscan)
        if not supa_distord_compatible:
            restore_data['cam'] = cam
            restore_data['cam.panZoomEnabled'] = panZoomEnabled
            if cam_overscan:
                restore_data['cam.overscan'] = cam_overscan
                restore_data['cam.displayResolution'] = maya.cmds.getAttr(cam+'.displayResolution')
                restore_data['cam.horizontalFilmOffset'] = maya.cmds.getAttr(cam+'.horizontalFilmOffset')
                restore_data['cam.verticalFilmOffset'] = maya.cmds.getAttr(cam+'.verticalFilmOffset')
                forced_overscan = 1.0
                maya.cmds.camera(cam, e=True, displayResolution=False, overscan=forced_overscan, horizontalFilmOffset=0, verticalFilmOffset=0)
        
        
        display_flags = (
            ('activeOnly', 0),
            ('wireframeOnShaded', 0),
            ('headsUpDisplay', 1),
            ('selectionHiliteDisplay', 0),
            
            ('nurbsCurves', 0),
            #managed by _apply_playblast_display('nurbsSurfaces', 0),
            ('polymeshes', 1),
            #('subdivSurfaces', ),
            #('planes',),
            ('lights', 0),
            ('cameras', 0),
            #('imagePlane', 1),
            ('grid', 0),
            ('hulls', 0),
            ('joints', 0),
            ('ikHandles', 0),
            ('deformers', 0),
            #managed by _apply_playblast_display ('dynamics', 0),
            #managed by _apply_playblast_display('particleInstancers', 0),
            ('fluids', 0),
            #('hairSystems', ),
            ('follicles', 0),
            #('nCloths', ),
            #('nParticles',),
            #('nRigids',),
            ('dynamicConstraints', 0),
            ('locators', 0),
            ('manipulators', 0),
            ('dimensions', 0),
            ('handles', 0),
            ('pivots', 0),
            #('textures',),
            #('strokes',),
        )
        changed_flags = []
        for flag, value in display_flags:
            print('  ', flag, value)
            current_value = maya.cmds.modelEditor(model_panel, q=True, **{flag:True})
            if current_value != value:
                changed_flags.append((flag, current_value))
                maya.cmds.modelEditor(model_panel, e=True, **{flag:value})
        restore_data['changed_flags'] = changed_flags
        return restore_data

    def _clear_hud(self):
        for section in range(0, 9+1):
            last_block = maya.cmds.headsUpDisplay(nextFreeBlock=section)
            for block in range(last_block):
                maya.cmds.headsUpDisplay(removePosition=[section, block])
                
    def _add_playblast_hud(self, start, end):
        print('>>>> Setting Up Blast HUD')
        self._clear_hud()
        
        #--- lower left

        hud_cb_name = 'organ_hud_ll_cb'
        hud_button_name = 'organ_hud_ll_button'
        shot_id = os.path.basename(self.local_path)
        dt = time.strftime(time.strftime('%Y-%m-%d'))

        def hud_update_ll(hbt=hud_button_name, _shot_id=shot_id, _dt=dt, *args):
            curr = maya.cmds.currentTime(query=True)
            label = '%s - %s' % (_shot_id, _dt)
            maya.cmds.hudButton(hbt, e=True, l=label)

        maya.cmds.headsUpDisplay(
            hud_cb_name, label='', 
            section=5, 
            block=1, 
            blockSize='large', 
            labelFontSize='large',
            command=hud_update_ll, 
            #attachToRefresh=True,
        )

        maya.cmds.hudButton(
            hud_button_name, 
            section=5, 
            block=0, 
            visible=True, 
            label='', 
            buttonWidth=400, 
            labelFontSize='large'
        )

        #--- lower right
        
        hud_cb_name = 'organ_hud_lr_cb'
        hud_button_name = 'organ_hud_lr_button'
        m_first, m_last = self.get_montage_range()
        b_first, b_last = start, end
        if (m_first, m_last) != (b_first, b_last):
            range_lb = '[%04i->%04i] [!!! %04i->%04i !!!]' % (
                b_first, b_last, m_first, m_last
            )
            bw = 400
        else:
            range_lb = '[%04i->%04i]' % (m_first, m_last)
            bw = 300
        user = getpass.getuser().upper()
        focus = maya.cmds.getPanel(withFocus=True)
        camera = maya.cmds.modelPanel(focus, q=True, camera=True)

        def hud_update_lr(hbt=hud_button_name, _range_lb=range_lb,
                          _user=user, cam=camera, *args):
            focal = maya.cmds.getAttr(camera + ".focalLength")
            curr = maya.cmds.currentTime(query=True)
            label = '%s - %04i %s (foc: %.02f)' % (_user, curr, _range_lb, focal)
            maya.cmds.hudButton(hbt, e=True, l=label)

        maya.cmds.headsUpDisplay(
            hud_cb_name, label='', 
            section=9, 
            block=1, 
            blockSize='large', 
            labelFontSize='large',
            command=hud_update_lr, 
            attachToRefresh=True,
        )

        maya.cmds.hudButton(
            hud_button_name, 
            section=9, 
            block=0, 
            visible=True, 
            label='', 
            buttonWidth=bw, 
            labelFontSize='large'
        )

        #return [5,0], [5,1], [9,0], [9,1]
    
    def _restore_display_overrides(self, restore_data):
        print('RESTORING MODELPANEL DISPLAY', restore_data)
        model_panel = restore_data.get('model_panel')
        if not model_panel:
            raise Exception('Cannot restory display w/o model panel name :/')
        
        cam = restore_data.get('cam')
        if cam:
            try:
                panZoomEnabled = restore_data['cam.panZoomEnabled']
            except:
                pass
            else:
                print('------------> RESTORE PAN ZOOM:', panZoomEnabled)
                maya.cmds.setAttr(cam+'.panZoomEnabled', panZoomEnabled)
                
            try:
                overscan = restore_data['cam.overscan']
            except:
                pass
            else:
                maya.cmds.camera(cam, e=True, overscan=overscan)
                
            try:
                displayResolution = restore_data['cam.displayResolution']
            except:
                pass
            else:
                maya.cmds.camera(cam, e=True, displayResolution=displayResolution)
            
            try:
                horizontalFilmOffset = restore_data['cam.horizontalFilmOffset']
            except:
                pass
            else:
                maya.cmds.camera(cam, e=True, horizontalFilmOffset=horizontalFilmOffset)
            
            try:
                verticalFilmOffset = restore_data['cam.verticalFilmOffset']
            except:
                pass
            else:
                maya.cmds.camera(cam, e=True, verticalFilmOffset=verticalFilmOffset)
        
        changed_flags = restore_data.get('changed_flags', [])
        for flag, value in changed_flags:
            maya.cmds.modelEditor(model_panel, e=True, **{flag:value})

    def _apply_playblast_display_options(self, display_options):

        print('----->>>>>>>>>>>>>', display_options)
        display_options_instances = []
        for display_option_type_name, active in display_options:
            display_option = eval(display_option_type_name+'()')
            display_option.set_active(active)
            display_options_instances.append(display_option)
            display_option.apply()
    
        return display_options_instances

    def _restore_display_options(self, display_options_instances):
        print('RESTOTING PLAYBLAST DISPLAY>>>')
        for display_option in display_options_instances:
            print('  ', display_option)
            display_option.restore()

    @contextlib.contextmanager
    def _blast_context(self, start, end, display_types, bg_color, supa_distord_compatible, display_options):
        try:
            import maya.cmds
            import maya.mel
        except ImportError:
            raise Error("You cannot blast outside of Maya.")

        is_gui = not maya.cmds.about(batch=True)

        if is_gui:
            self._apply_playblast_display(display_types)
            restore_data = self._apply_display_override(supa_distord_compatible)

            self._add_playblast_hud(start, end)

            maya.cmds.optionVar(intValue=('playblastOverrideViewport', True))
            maya.mel.eval('updatePlayblastMenus("playblastOverrideViewport","overrideViewportItemPB");')

            background_color_restore = maya.cmds.displayRGBColor("background", query=True)
            backgroundTop_color_restore = maya.cmds.displayRGBColor("backgroundTop", query=True)
            backgroundBottom_color_restore = maya.cmds.displayRGBColor("backgroundBottom", query=True)

        image_format = maya.cmds.getAttr('defaultRenderGlobals.imageFormat')
        maya.cmds.setAttr('defaultRenderGlobals.imageFormat', 32)

        maya.cmds.displayRGBColor("background", *bg_color)
        maya.cmds.displayRGBColor("backgroundTop", *bg_color)
        maya.cmds.displayRGBColor("backgroundBottom", *bg_color)

        if is_gui:
            display_options_instances = self._apply_playblast_display_options(display_options)
        
        try:
            yield
        except:
            raise
        finally:
            maya.cmds.setAttr('defaultRenderGlobals.imageFormat', image_format)

            if is_gui:
                maya.cmds.displayRGBColor("background", *background_color_restore)
                maya.cmds.displayRGBColor("backgroundTop", *backgroundTop_color_restore)
                maya.cmds.displayRGBColor("backgroundBottom", *backgroundBottom_color_restore)

                maya.cmds.optionVar(intValue=('playblastOverrideViewport', False))
                maya.mel.eval('updatePlayblastMenus("playblastOverrideViewport","overrideViewportItemPB");')

                self._clear_hud()

                self._restore_display_overrides(restore_data)

                self._restore_display_options(display_options_instances)
            
    def _do_blast(self, type, blast):
        '''
        type must be one of .cmds.MOV / .cmds.SEQ
        '''
        maya = self._get_maya()
        
        with self._blast_context(blast.start, blast.end, blast.display_types, blast.bg_color, blast.supa_distord_compatible, blast.display_options):
            if type == MOV:
                format = 'avi'
                compression = 'None'
                path = blast.movie_path().split('.', 1)[0] # maya will add the extension
                if not os.path.exists(os.path.dirname(path)):
                    os.makedirs(os.path.dirname(path))
            else:
                format = 'iff'
                compression = 'png'
                dir = blast.seq_path()
                if not os.path.exists(dir):
                    os.makedirs(dir)
                path = dir+'/'+blast.seq_pattern().split('.')[0]
            
            path = path.replace('\\', '/')

            maya.cmds.playblast(
                startTime=blast.start,
                endTime=blast.end,
                format=format,
                filename=path,
                sequenceTime=0,
                clearCache=1,
                viewer=0,
                showOrnaments=1,
                offScreen=True,
                fp=4,
                percent=100.0*blast.scale,
                compression=compression,
                quality=100,
                w=blast.width,
                h=blast.height,
            )

    def get_montage_range(self):
        ret = self.montage_range_value.get()
        (first, last) = ret
        return int(first), int(last)
    
    def make_blast_movie(self, blast):
        if blast.has_mov:
            raise Error('This blast already has a movie. Cannot overwrite it.')
        raise Error('This function is not yet implemented')
    
    def extract_blast_images(self, blast):
        if blast.has_seq:
            raise Error('This blast already has images. Cannot overwrite it.')
        raise Error('This function is not yet implemented')
    
    def view_blast_seq(self, blast):
        print('VIEW BLAST SEQ')
        self.play_seq_action.run(button=blast.seq_path())
        
    def view_blast_movie(self, blast):
        print('VIEW BLAST MOVIE')
        self.play_movie_action.run(button=blast.movie_path())
    
    def view_bab(self, blast):
        if blast.has_seq:
            path = blast.seq_path()
        else:
            path = blast.movie_path()
        print('VIEW BAB:', path)
        self.play_bab_action.run(button=path)

    def explore_blast(self, blast):
        print('EXPLORE BLAST')
        self.explore_action.run(button=blast.path)
    
    def publish_blast(self, blast, publish_message, validate):
        maya.cmds.file(save=True)

        action_prms = {
            'publish_message': publish_message,
            'validate': validate,
            'blast_path': blast.seq_path(),
            'blast_pattern': blast.seq_pattern()
        }

        blast.published_version = '(publish in progress)'
        blast.write_infos(allow_overwrite=True)
        
        infos = self.publish_blast_action.run(blast_infos=action_prms)
            
        published_version = infos['version']
        # published_path = infos['published_path']
        
        blast.published_version = published_version
        blast.write_infos(allow_overwrite=True)

        return
