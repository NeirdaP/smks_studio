"""
This module contains utils for creating Blast with specific parameters
"""

from __future__ import with_statement

import contextlib
import getpass
import glob
import os
import logging
import time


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


class PlayblastError(RuntimeError):
    pass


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
            return None
        return maya
    
    def _get_camera(self):
        maya = self._get_maya()
        camera = None

        if maya.cmds.about(batch=True):
            for _camera in maya.cmds.ls(cameras=True):
                if int(maya.cmds.getAttr(_camera + '.rnd')):
                    camera = _camera
        else:
            model_panel = maya.cmds.getPanel(wf=True) or []
            if maya.cmds.getPanel(wf=True) not in maya.cmds.getPanel(type='modelPanel'):
                raise PlayblastError("Please select a viewer !")
            camera = maya.cmds.modelPanel(model_panel, q=True, camera=True)

        if not camera:
            raise PlayblastError("Cannot find a valid camera")
        return camera

    def apply(self):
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
        self.active = True
        self.update_controls()

    def _store_to_restore(self, maya):
        self._to_restore = maya.cmds.getAttr("hardwareRenderingGlobals.ssaoEnable")

    def _apply(self, maya):
        maya.cmds.setAttr("hardwareRenderingGlobals.ssaoEnable", self.active)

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

    def _store_to_restore(self, maya):
        self._to_restore = {}
        cam = self._get_camera()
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


ALL_DISPLAY_OPTION_TYPES = (
    AmbiantOcclusionDisplayOption,
    MotionBlurDisplayOption,
    DepthOfFieldDisplayOption,
    AntiAliasingDisplayOption,
)


class BlastInfos(object):
    """
    This class is a data structure containing parameters used for the Blast creation. It can be serialized and used to
    create the Blast in another Maya (asynchronously with Mayapy for example)
    """

    INFO_ATTRS = (
        'user',
        'scene_path',
        'type',
        'start',
        'end',
        'width',
        'height',
        'scale',
        'bg_color',
        'sounds',
        'camera',
        'supa_distord_compatible',
        'display_types',
        'display_options',
        'hud_options',
        'timestamp',
        'published_version',
        'meta_file',
        'sounds_files',
        'use_sequencer',
        'display_grid',
        "frame_rate"
    )

    @classmethod
    def trash_path(cls):
        import tempfile

        path = os.path.join(tempfile.gettempdir(), 'PLAYBLAST_TRASH')
        try:
            os.makedirs(path)
        except OSError:
            pass
        return path
        
    @classmethod
    def get_history(cls, blast_path):
        
        if not os.path.exists(blast_path):
            os.makedirs(blast_path)
        
        blasts = []
        for blast_id in os.listdir(blast_path):
            blast_dir = blast_path+'/'+blast_id
            blast = cls()
            blast.load(blast_dir)
            blasts.append(blast)
        
        if blasts and blasts[-1].has_seq and os.path.isfile(blasts[-1].scene_path):
            blasts[-1].can_publish = (not blasts[-1].published_version) and True or False
        
        return blasts
    
    @classmethod
    def create(cls, blast_path, scene_path, type, camera, sounds,
               start, end, width, height, scale, bg_color,
               supa_distord_compatible, display_types, display_options, hud_options, frame_rate,
               use_sequencer=False, display_grid=False):
        path = blast_path
        timestamp = time.time()
        blast_dir = str(int(timestamp))
        blast_path = path+'/'+blast_dir
        i = 0
        while os.path.exists(blast_path):
            i += 1
            blast_path = path+'/'+('%s_%s' % (blast_dir, i))

        logging.getLogger('kabaret.organ.playblast').debug('Creating Blast Infos: %s', blast_path)
        os.makedirs(blast_path)
        blast = cls()
        blast.path = os.path.abspath(blast_path)
        blast.exists = True
        
        blast.user = os.environ['USERNAME']
        blast.scene_path = os.path.abspath(scene_path)
        blast.type = type
        blast.published_version = None
        blast.camera = camera
        blast.sounds = sounds
        blast.start = start
        blast.end = end
        blast.width = width
        blast.height = height
        blast.scale = scale
        blast.bg_color = bg_color
        blast.supa_distord_compatible = supa_distord_compatible
        blast.display_types = display_types
        blast.display_options = display_options  # list of option_type_str:active_bool
        blast.timestamp = timestamp
        blast.hud_options = hud_options
        blast.use_sequencer = use_sequencer
        blast.display_grid = display_grid
        blast.has_mov = False
        blast.has_seq = False
        blast.seq_disk_range = (-1, -1)
        blast.frame_rate = frame_rate
        blast.write_info()
        return blast
        
    def __init__(self):
        self.path = None
        self.exists = False
        self.can_publish = False
        self.user = 'NoUser'
        self.scene_path = ''
        self.type = SEQ

        self.start = self.end = self.width = self.height = self.scale = self.timestamp = 0
        self.bg_color = (160, 160, 160)
        self.display_types = self.camera = ''
        self.sounds = []
        self.sounds_files = self.meta_file = None
        self.display_options = []
        self.hud_options = {}
        self.published_version = None
        self.seq_disk_range = (-1, -1)
        self.use_sequencer = self.supa_distord_compatible = self.has_mov = self.has_seq = self.display_grid = False
        self.frame_rate=25
        self.reset()

    def reset(self):
        self.start = -1
        self.end = -1
        self.width = -1
        self.height = -1
        self.scale = 1
        self.bg_color = (160, 160, 160)
        self.supa_distord_compatible = False
        self.display_types = '???'
        self.display_options = []
        self.hud_options = {}
        self.timestamp = 0
        self.published_version = None
        self.camera = ''
        self.sounds = []
        self.seq_disk_range = (-1, -1)
        self.has_mov = False
        self.has_seq = False
        self.scene_path = ''
        self.frame_rate = 25
        self.sounds_files = None
        self.meta_file = None
        self.display_grid = False

    def info_name(self):
        return 'infos.py'

    def get_file_path(self):
        if self.type == MOV:
            return os.path.join(self.movie_path(), self.movie_name())
        return os.path.join(self.seq_path(), self.seq_pattern())

    def movie_name(self):
        return os.path.basename(os.path.dirname(self.path))+'.mov'
    
    def movie_path(self):
        '''this is the abs path of the movie'''
        return os.path.join(self.path, 'MOV', self.movie_name())
    
    def seq_pattern(self, frame_pattern='*'):
        return os.path.basename(os.path.dirname(self.path))+('.%s.jpg' % frame_pattern)

    def seq_meta_file_path(self):
        filename = self.seq_pattern().split('.', 1)[0] + '.meta'
        return os.path.join(self.seq_path(), filename)

    def seq_path(self):
        '''this is the abs path of the sequence folder'''
        return os.path.join(self.path, 'SEQ')
    
    def load(self, path):
        self.path = path
        if not os.path.exists(path):
            self.exists = False
            return
        self.exists = True
        
        # -- Info
        self.reset()
        info_path = path+'/'+self.info_name()

        if os.path.exists(info_path):
            exec(open(info_path).read(), {}, {'blast': self})
        
        self.check_results()

    def check_results(self):
        # -- MOVIE
        movie_path = self.movie_path()
        if os.path.exists(movie_path):
            self.has_mov = True

        # -- IMAGES
        seq_path = self.seq_path()
        seq_pattern = self.seq_pattern()
        self.seq_disk_range = self.get_seq_range(seq_path, seq_pattern)
        if -1 not in self.seq_disk_range:
            self.has_seq = True
        
    def write_info(self, allow_overwrite=False):
        info_path = self.path+'/'+self.info_name()
        if not allow_overwrite and os.path.exists(info_path):
            raise PlayblastError('Could not save info: file %r exists' % info_path)
        with open(info_path, 'wb') as w:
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
                pass
            else:
                if start > f:
                    start = f
                elif f > end:
                    end = f
        return start, end

    def delete(self):
        if not self.exists:
            return   
        src = self.path
        dst = os.path.join(self.trash_path(), os.path.basename(self.path),)
        while os.path.exists(dst):
            dst += '_1'
        os.rename(src, dst)


class PlayBlastManager(object):
    """
    Here is the main manager for running Maya blast, it must be initialized with default value and scene info.
    The created blast will be stored in the local storage which is specified by local_path.
    You can create a video Blast or an image sequence, in the second case, a meta file will be created to specified
    the blast sound if one is used and its montage info (start, end, ...)
    """
    
    def __init__(self, montage_range_value, play_seq_action, play_movie_action, publish_blast_action,
                 default_camera, local_path, scene_path):
        """
        :param montage_range_value: value which give the blast range or None,
               if set, the value must have a 'get' function which returns a float tuple
        :param play_seq_action: play sequence action or None
        :param play_movie_action: play movie action or None
        :param publish_blast_action: publish blast action or None
        :param default_camera: default camera name
        :param local_path: destination of blast in local machine
        :param scene_path: maya scene path
        """
        super(PlayBlastManager, self).__init__()
        
        self.montage_range_value = montage_range_value
        self.play_seq_action = play_seq_action
        self.play_movie_action = play_movie_action
        self.publish_blast_action = publish_blast_action

        self.default_camera = default_camera
        self.local_path = local_path
        self.scene_path = os.path.abspath(scene_path)
        print(self.default_camera)
    
    def _get_maya(self):
        try:
            import maya.cmds  # @UnusedImport
            import maya
        except ImportError:
            raise PlayblastError("You cannot blast outside of Maya.")
        return maya

    def _get_camera(self):
        maya = self._get_maya()
        camera = None

        if maya.cmds.about(batch=True):
            for _camera in maya.cmds.ls(cameras=True):
                if int(maya.cmds.getAttr(_camera + '.rnd')):
                    camera = _camera
                    break
        else:
            model_panel = self._get_visible_model_panel()
            camera = maya.cmds.modelPanel(model_panel, q=True, camera=True)

        return camera
    
    def _assert_current_scene(self):
        maya = self._get_maya()
        maya_scene = maya.cmds.file(query=True, sceneName=True)
        if not os.path.basename(maya_scene) == os.path.basename(self.scene_path):
            raise Exception('The current scene is not:\n  %s\nPlease close and reopen the PlayBlast Manager.' %
                            (self.scene_path,))
        return maya_scene

    def get_selected_frame_range(self):
        maya = self._get_maya()
    
        try:
            playback_widget = maya.mel.eval('$tmpVar=$gPlayBackSlider')
        except RuntimeError:
            raise PlayblastError('Could not find maya\'s playback widget.')
        
        if not maya.cmds.timeControl(playback_widget, rangeVisible=True, query=True):
            # fall back to playback range:
            return self.get_playback_range()
        
        str_range = maya.cmds.timeControl(playback_widget, range=True, query=True)
        try:
            start, end = [int(i) for i in str_range.strip('"').split(':')]
        except Exception as err:
            raise PlayblastError(str(err))
        
        return start, end

    def get_animation_range(self):
        maya = self._get_maya()
    
        try:
            s = int(maya.cmds.playbackOptions(q=True, animationStartTime=True))
            e = int(maya.cmds.playbackOptions(q=True, animationEndTime=True))
        except Exception as err:
            raise PlayblastError(str(err))
        return s, e

    def get_playback_range(self):
        maya = self._get_maya()
    
        try:
            s = int(maya.cmds.playbackOptions(q=True, minTime=True))
            e = int(maya.cmds.playbackOptions(q=True, maxTime=True))
        except Exception as err:
            raise PlayblastError(str(err))
        return s, e

    def get_history(self):
        self._assert_current_scene()
        return BlastInfos.get_history(self.local_path)

    def check_context(self, type, camera, sounds, start, end, width, height,
                      scale, bg_color, supa_distord_compatible,
                      display_types, display_options, hud_options, use_sequencer=False, display_grid=False):
        maya = self._get_maya()

        try:
            self._assert_current_scene()
        except Exception as err:
            return False, str(err)

        overscan = maya.cmds.getAttr(camera + '.overscan')
        h_offset = maya.cmds.getAttr(camera + '.horizontalFilmOffset')
        v_offset = maya.cmds.getAttr(camera + '.verticalFilmOffset')

        messages = []
        if isinstance(overscan, list):
            overscan = overscan[0]
        if isinstance(h_offset, list):
            h_offset = h_offset[0]
        if isinstance(v_offset, list):
            v_offset = v_offset[0]

        if (overscan - 1) > 0.2:
            messages.append("The camera overscan is set to %r" % overscan)
        if abs(h_offset) > 0.2:
            messages.append("The camera h_offset is set to %r" % h_offset)
        if abs(v_offset) > 0.2:
            messages.append("The camera v_offset is set to %r" % v_offset)
        if messages:
            return False, "<br/>\n".join(messages)

        return True, ""

    def blast(self, type, camera, sounds, start, end, width, height, scale, bg_color, supa_distord_compatible,
              display_types, display_options, hud_options, use_sequencer=False, display_grid=False):
        """
        Make a new blast into the defined local path.
        :param type: Blast type, can be playblast_manager.MOV or playblast_manager.SEQ. the first one make a video blast and
        the second one make a image sequence
        :param camera: The name of the camera from which we make the blast
        :param sounds: list of maya sounds objects which contains the sounds files. Can be None,
        otherwise the sounds will be integrated to the video if the type is MOV or specified in the meta file in the other case.
        :param start: first frame number
        :param end: last frame number
        :param width: output resolution
        :param height: output resolution
        :param scale: output quality (float: 0.5 for half, 1 for full)
        :param bg_color: tuple of RGB defining the background color. Can be None, in this case, the background sould
        be transparent.
        :param supa_distord_compatible: Use the supa distord to simulate the distortion which can be processed by Nuke
        :param display_types:
        :param display_options: list
        :param hud_options: dict with different parameter defining HUD appearance ('text_background', 'text_color',
        'block_size', ...)
        :param use_sequencer: Use the maya camera sequencer to make the blast
        :param display_grid: Show the grid inside the blast
        :return: the created blast info (see BlastInfo)
        """
        from smks_studio.flow.common.dcc_scripts.maya.utils import get_maya_frame_rate
        scene_name = self._assert_current_scene()
        blast = BlastInfos.create(self.local_path, scene_name, type, camera, sounds,
                                  start, end, width, height, scale, bg_color,
                                  supa_distord_compatible, display_types,
                                  display_options, hud_options, get_maya_frame_rate(), use_sequencer, display_grid=display_grid)
        logging.getLogger('kabaret.organ.playblast').debug('Blast Created: %s', blast.path)
        self._do_blast(type, blast)
        return blast

    def blast_missing_range(self, blast):
        '''
        type must be one of .cmds.MOV / .cmds.SEQ
        :param (BlastInfos) blast:
        '''
        from ..utils import get_all_audios
        maya = self._get_maya()
        cmds = maya.cmds
        path = blast.get_file_path().split('.', 1)[0]  # maya will add the extension
        if blast.use_sequencer:
            blasts = []
            blast.sounds = get_all_audios(blast.start, blast.end)

            for shot in maya.cmds.sequenceManager(listShots=True):
                start = cmds.shot(shot, q=True, sequenceStartTime=True)
                end = cmds.shot(shot, q=True, sequenceEndTime=True)
                if start >= blast.end or end < blast.start:
                    continue
                blast.camera = maya.cmds.shot(shot, q=True, currentCamera=True)

                blasts.append((
                    path, type, maya.cmds.shot(shot, q=True, currentCamera=True),
                    None, start, end,
                    blast.display_types, blast.bg_color,
                    blast.supa_distord_compatible, blast.display_options, blast.hud_options,
                    blast.width, blast.height,
                    cmds.shot(shot, q=True, scale=True)
                ))
        else:
            if '*' in blast.sounds:
                blast.sounds = get_all_audios(blast.start, blast.end)
            blasts = [(
                path, type, blast.camera, blast.sounds, blast.start, blast.end, blast.display_types,
                blast.bg_color, blast.supa_distord_compatible, blast.display_options,
                blast.hud_options, blast.display_grid, blast.width, blast.height, blast.scale
            )]
        self._make_meta_data_file(blast)
        for blast in blasts:
            self._do_one_blast(*blast)

    def _get_visible_model_panel(self):
        maya = self._get_maya()

        model_panels = maya.cmds.getPanel(type='modelPanel') or []
        if maya.cmds.getPanel(wf=True) in model_panels:
            return maya.cmds.getPanel(wf=True)

        visible_panel = maya.cmds.getPanel(visiblePanels=True) or []
        for panel in model_panels:
            if panel in visible_panel:
                maya.cmds.setFocus(panel)
                return panel
        return None

    def _set_camera(self, camera):
        maya = self._get_maya()
        
        if camera:
            maya_cameras = (maya.cmds.ls(camera + '*', type='camera') or [])
            if not maya_cameras:
                for cam in maya.cmds.ls(camera):
                    maya_cameras += maya.cmds.listRelatives(cam, children=True, type='camera') or []
            if maya_cameras:
                camera = maya_cameras[0]
            else:
                raise PlayblastError("Cannot find the camera %r" % camera)

        restore_data = {}
        if maya.cmds.about(batch=True):
            if not camera:
                camera = 'persp'
            restore_data['cams_state'] = {}
            for _camera in maya.cmds.ls(cameras=True):
                restore_data['cams_state'][_camera] = maya.cmds.getAttr(_camera + '.rnd')
                maya.cmds.setAttr(_camera + '.rnd', 0)
            maya.cmds.setAttr(camera + '.rnd', 1)
        else:
            model_panel = self._get_visible_model_panel()
            if not model_panel:
                raise PlayblastError("Please select a viewer !")
            if camera:
                restore_data['current_camera'] = maya.cmds.modelPanel(model_panel, q=True, camera=True)
                maya.cmds.lookThru(model_panel, camera)

        return restore_data

    def _apply_playblast_display(self, display_types):
        maya = self._get_maya()

        try:
            for type, menu_name in _DISPLAY_TYPE_TO_MENU_NAME.items():
                maya.cmds.optionVar(intValue=('playblastShow%s'%type, type in display_types))

            for type, menu_name in _DISPLAY_TYPE_TO_MENU_NAME.items():
                maya.mel.eval('updatePlayblastMenus("playblastShow%s", "show%s");' % (type,menu_name))
        except RuntimeError as err:
            logging.getLogger('kabaret.organ.playblast').warning("RuntimeError cannot update display: %r" % err)

    def _apply_cam_overrides(self, supa_distord_compatible):
        maya = self._get_maya()
        cam = self._get_camera()
        restore_data = {}

        if not supa_distord_compatible:
            restore_data['cam'] = cam
            cam_overscan = maya.cmds.getAttr(cam + '.overscan')
            
            restore_data['cam.panZoomEnabled'] =  maya.cmds.getAttr(cam + '.panZoomEnabled')
            maya.cmds.setAttr(cam + '.panZoomEnabled', 0)
            if cam_overscan:
                restore_data['cam.overscan'] = cam_overscan
                restore_data['cam.displayResolution'] = maya.cmds.getAttr(cam + '.displayResolution')
                restore_data['cam.horizontalFilmOffset'] = maya.cmds.getAttr(cam + '.horizontalFilmOffset')
                restore_data['cam.verticalFilmOffset'] = maya.cmds.getAttr(cam + '.verticalFilmOffset')
                forced_overscan = 1.0
                maya.cmds.camera(cam, e=True, displayResolution=False, overscan=forced_overscan, horizontalFilmOffset=0,
                                 verticalFilmOffset=0)
        return restore_data

    def _apply_display_overrides(self, display_grid=False):
        maya = self._get_maya()
        restore_data = {}

        model_panel = self._get_visible_model_panel()
        if model_panel:
            display_flags = (
                ('activeOnly', 0),
                ('wireframeOnShaded', 0),
                ('headsUpDisplay', 1),
                ('selectionHiliteDisplay', 0),
                ('nurbsCurves', 0),
                ('polymeshes', 1),
                ('lights', 0),
                ('cameras', 0),
                ('grid', display_grid),
                ('hulls', 0),
                ('joints', 0),
                ('ikHandles', 0),
                ('deformers', 0),
                ('fluids', 0),
                ('follicles', 0),
                ('dynamicConstraints', 0),
                ('locators', 0),
                ('manipulators', 0),
                ('dimensions', 0),
                ('handles', 0),
                ('pivots', 0),
            )
            changed_flags = []
            for flag, value in display_flags:
                current_value = maya.cmds.modelEditor(model_panel, q=True, **{flag: True})
                if current_value != value:
                    changed_flags.append((flag, current_value))
                    maya.cmds.modelEditor(model_panel, e=True, **{flag: value})
            restore_data['model_panel'] = model_panel
            restore_data['changed_flags'] = changed_flags
        return restore_data

    def _apply_playblast_display_options(self, display_options):
        display_options_instances = []
        for display_option_type_name, active in display_options:
            display_option = eval(display_option_type_name + '()')
            display_option.set_active(active)
            display_options_instances.append(display_option)
            display_option.apply()

        return display_options_instances
    
    def _apply_background_overrides(self, bg_color):
        if not bg_color:
            return {}
        maya = self._get_maya()
        
        background_params = ['background', 'backgroundTop', 'backgroundBottom']
        
        displayRGBColor = {}
        for param in background_params:
            color = maya.cmds.displayRGBColor(param, query=True)
            if color:
                displayRGBColor[param] = color
            maya.cmds.displayRGBColor(param, *bg_color)
        
        restore_data = {'displayRGBColor': displayRGBColor}
        return restore_data

    def _clear_hud(self):
        maya = self._get_maya()
        for section in range(0, 9+1):
            last_block = maya.cmds.headsUpDisplay(nextFreeBlock=section)
            for block in range(last_block):
                maya.cmds.headsUpDisplay(removePosition=[section, block])

    def display_lower_left_hud(self, display_class, hud_options):
        import maya.cmds
        hud_cb_name = 'smks_hud_ll_cb'
        hud_ll_display_name = 'smks_hud_ll_button'
        shot_id = os.path.basename(self.local_path)
        dt = time.strftime(time.strftime('%Y-%m-%d'))

        def hud_update_ll(hbt=hud_ll_display_name, _shot_id=shot_id, _dt=dt, *args):
            curr = maya.cmds.currentTime(query=True)
            label = '%s - %s' % (_shot_id, _dt)
            display_class(hbt, e=True, l=label)

        maya.cmds.headsUpDisplay(
            hud_cb_name,
            label='',
            section=5,
            block=1,
            blockSize=hud_options.get('blockSize', 'large'),
            labelFontSize=hud_options.get('labelFontSize', 'large'),
            command=hud_update_ll,
        )

        display_class(
            hud_ll_display_name,
            section=5,
            block=0,
            visible=True,
            label='',
            buttonWidth=400,
            blockSize=hud_options.get('blockSize', 'large'),
            labelFontSize=hud_options.get('labelFontSize', 'large')
        )

    def display_lower_right_hud(self, display_class, hud_options, start, end):
        import maya.cmds

        hud_cb_name = 'smks_hud_lr_cb'
        hud_lr_display_name = 'smks_hud_lr_button'
        m_first, m_last = self.get_montage_range()
        b_first, b_last = start, end
        if (m_first, m_last) != (b_first, b_last):
            range_lb = '[%04i->%04i] [!!! %04i->%04i !!!]' % (
                b_first, b_last, m_first, m_last
            )
            bw = 500
        else:
            range_lb = '[%04i->%04i]' % (m_first, m_last)
            bw = 300
        user = getpass.getuser().upper()

        def hud_update_lr(hbt=hud_lr_display_name, _range_lb=range_lb, _user=user, *args):
            curr = maya.cmds.currentTime(query=True)
            label = '%s - %04i %s' % (_user, curr, _range_lb)
            display_class(hbt, e=True, l=label)

        maya.cmds.headsUpDisplay(
            hud_cb_name, label='',
            section=9,
            block=1,
            blockSize=hud_options.get('blockSize', 'large'),
            labelFontSize=hud_options.get('labelFontSize', 'large'),
            command=hud_update_lr,
            attachToRefresh=True,
        )

        display_class(
            hud_lr_display_name,
            section=9,
            block=0,
            visible=True,
            label='',
            buttonWidth=bw,
            blockSize=hud_options.get('blockSize', 'large'),
            labelFontSize=hud_options.get('labelFontSize', 'large')
        )

    def display_upper_right_hud(self, display_class, hud_options, camera):
        import maya.cmds

        hud_cb_name = 'smks_hud_tr_cb'
        hud_lr_display_name = 'smks_hud_tr_button'
        bw = 300

        def hud_update_lr(hbt=hud_lr_display_name, _camera=camera, *args):
            focal = maya.cmds.getAttr(_camera + ".focalLength")
            display_class(hbt, e=True, l="Camera: %s  (foc: %.02f)" % (_camera, focal))

        maya.cmds.headsUpDisplay(
            hud_cb_name, label='',
            section=4,
            block=1,
            blockSize=hud_options.get('blockSize', 'large'),
            labelFontSize=hud_options.get('labelFontSize', 'large'),
            command=hud_update_lr,
            attachToRefresh=True,
        )

        display_class(
            hud_lr_display_name,
            section=4,
            block=0,
            visible=True,
            label='',
            buttonWidth=bw,
            blockSize=hud_options.get('blockSize', 'large'),
            labelFontSize=hud_options.get('labelFontSize', 'large')
        )
                
    def _add_playblast_hud(self, camera, start, end, hud_options):
        maya = self._get_maya()
        self._clear_hud()

        restore_data = {}

        if hud_options.get('text_background'):
            display_class = maya.cmds.hudButton
            color_index = maya.cmds.displayColor('headsUpDisplayButtons', q=True, dormant=True)
            restore_data['text_background'] = maya.cmds.colorIndex(color_index, q=True)
            maya.cmds.colorIndex(color_index, *hud_options.get('text_background'))
            try:
                maya.cmds.displayColor('headsUpDisplayButtons', int(color_index))
            except RuntimeError:
                pass # I don't know why but Maya say 'headsUpDisplayLabels' is an unknown display color name
        else:
            def headsUpDisplay(name, **kwargs):
                if 'buttonWidth' in kwargs:
                    del kwargs['buttonWidth']
                return maya.cmds.headsUpDisplay(name, **kwargs)
            display_class = headsUpDisplay

        if hud_options.get('text_color'):
            color_index = maya.cmds.displayColor('headsUpDisplayLabels', q=True, dormant=True)
            restore_data['text_color'] = maya.cmds.colorIndex(color_index, q=True)
            maya.cmds.colorIndex(color_index, *hud_options.get('text_color'))
            try:
                maya.cmds.displayColor('headsUpDisplayLabels', int(color_index))
            except RuntimeError:
                pass  # I don't know why but Maya say 'headsUpDisplayLabels' is an unknown display color name

        if hud_options.get('safe_zone') and camera:
            restore_data['safe_zone'] = maya.cmds.getAttr("%s.displaySafeAction" % camera)
            maya.cmds.setAttr("%s.displaySafeAction" % camera, True)

        self.display_lower_left_hud(display_class, hud_options)
        self.display_lower_right_hud(display_class, hud_options, start, end)
        self.display_upper_right_hud(display_class, hud_options, camera)

        return restore_data

    def _restore_camera(self, restore_data):
        maya = self._get_maya()

        if maya.cmds.about(batch=True):
            cams_state = restore_data.get('cams_state', {})
            for _camera, value in cams_state.items():
                maya.cmds.setAttr(_camera + '.rnd', value)
        else:
            model_panel = self._get_visible_model_panel()
            current_camera = restore_data.get('current_camera')
            if current_camera:
                maya.cmds.lookThru(model_panel, current_camera)

    def _restore_cam_overrides(self, restore_data):
        maya = self._get_maya()
        cam = restore_data.get('cam')
        
        if cam:
            panZoomEnabled = restore_data.get('cam.panZoomEnabled')
            if panZoomEnabled is not None:
                maya.cmds.setAttr(cam + '.panZoomEnabled', panZoomEnabled)

            overscan = restore_data.get('cam.overscan')
            if overscan is not None:
                maya.cmds.camera(cam, e=True, overscan=overscan)

            displayResolution = restore_data.get('cam.displayResolution')
            if displayResolution is not None:
                maya.cmds.camera(cam, e=True, displayResolution=displayResolution)

            horizontalFilmOffset = restore_data.get('cam.horizontalFilmOffset')
            if horizontalFilmOffset is not None:
                maya.cmds.camera(cam, e=True, horizontalFilmOffset=horizontalFilmOffset)

            verticalFilmOffset = restore_data.get('cam.verticalFilmOffset')
            if verticalFilmOffset is not None:
                maya.cmds.camera(cam, e=True, verticalFilmOffset=verticalFilmOffset)

        safe_zone = restore_data.get('safe_zone')
        if safe_zone:
            maya.cmds.setAttr("%s.displaySafeAction" % cam, safe_zone)

    def _restore_display_overrides(self, restore_data):
        model_panel = restore_data.get('model_panel')
        if not model_panel:
            return
        maya = self._get_maya()
                
        changed_flags = restore_data.get('changed_flags', [])
        for flag, value in changed_flags:
            maya.cmds.modelEditor(model_panel, e=True, **{flag: value})

    def _restore_display_options(self, display_options_instances):
        for display_option in display_options_instances:
            display_option.restore()
            
    def _restore_background_overrides(self, restore_data):
        maya = self._get_maya()

        displayRGBColor = restore_data.get('displayRGBColor')
        if displayRGBColor:
            for param, value in displayRGBColor.items():
                maya.cmds.displayRGBColor(param, *value)

    def _restore_hud_overrides(self, restore_data):
        maya = self._get_maya()

        text_color = restore_data.get('text_color')
        if text_color:
            color_index = maya.cmds.displayColor('headsUpDisplayLabels', q=True, dormant=True)
            maya.cmds.colorIndex(color_index, *text_color)
            try:
                maya.cmds.displayColor('headsUpDisplayLabels', int(color_index))
            except RuntimeError:
                pass  # I don't know why but Maya say 'headsUpDisplayLabels' is an unknown display color name

        text_background = restore_data.get('text_background')
        if text_background:
            color_index = maya.cmds.displayColor('headsUpDisplayButtons', q=True, dormant=True)
            maya.cmds.colorIndex(color_index, *text_background)
            try:
                maya.cmds.displayColor('headsUpDisplayButtons', int(color_index))
            except RuntimeError:
                pass  # I don't know why but Maya say 'headsUpDisplayLabels' is an unknown display color name

    @contextlib.contextmanager
    def _blast_context(self, cam, start, end, display_types,
                       bg_color, supa_distord_compatible, display_options, hud_options, display_grid):
        maya = self._get_maya()
        is_gui = not maya.cmds.about(batch=True)
        cam = cam or self.default_camera

        restore_data = self._set_camera(cam)

        maya.cmds.optionVar(intValue=('playblastOverrideViewport', True))
        self._apply_playblast_display(display_types)
        restore_data.update(self._apply_cam_overrides(supa_distord_compatible))
        restore_data.update(self._apply_display_overrides(display_grid=display_grid))

        if is_gui and hud_options is not None:
            restore_data.update(self._add_playblast_hud(cam, start, end, hud_options))
            maya.mel.eval('updatePlayblastMenus("playblastOverrideViewport","overrideViewportItemPB");')

        image_format = maya.cmds.getAttr('defaultRenderGlobals.imageFormat')
        maya.cmds.setAttr('defaultRenderGlobals.imageFormat', 32)

        restore_data.update(self._apply_background_overrides(bg_color))
        display_options_instances = self._apply_playblast_display_options(display_options)

        try:
            yield
        except:
            raise
        finally:
            self._restore_display_options(display_options_instances)
            self._restore_background_overrides(restore_data)

            maya.cmds.setAttr('defaultRenderGlobals.imageFormat', image_format)

            if is_gui:
                maya.mel.eval('updatePlayblastMenus("playblastOverrideViewport","overrideViewportItemPB");')
                self._clear_hud()
                self._restore_hud_overrides(restore_data)

            self._restore_display_overrides(restore_data)
            self._restore_cam_overrides(restore_data)
            maya.cmds.optionVar(intValue=('playblastOverrideViewport', False))

            self._restore_camera(restore_data)

    def eval_camera_focal(self, camera, frame):
        maya = self._get_maya()

        attribute = "%s.focalLength" % camera
        connection = maya.cmds.listConnections(attribute, s=True, d=False, plugs=True)
        while connection:
            connections = maya.cmds.listConnections(connection[0].split('.output')[0], s=True, d=False,
                                                    plugs=True) or []
            connection = [c for c in connections if 'FOV' in c or 'focal' in c]
            if connection:
                attribute = connection[0]
                break
            connection = connections
        focal = maya.cmds.keyframe(attribute, q=True, eval=True, time=(frame, frame))

        if not focal:
            focal = maya.cmds.getAttr(attribute)
        else:
            focal = focal[0]
        return focal

    def _make_meta_data_file(self, blast):
        import shutil
        from json import dump

        from smks_studio.utils.file import compute_smart_path
        from ..utils import get_maya_frame_rate

        maya = self._get_maya()

        unit = maya.cmds.currentUnit(q=True, time=True)
        frame_count = (blast.end - blast.start + 1)
        focal = maya.cmds.getAttr(blast.camera + ".focalLength")
        frame_data = dict()

        for frame in range(blast.start, blast.end+1):
            frame_data[frame] = dict(frame=frame)

        for shot in (maya.cmds.sequenceManager(listShots=True) or []):
            start = int(maya.cmds.shot(shot, q=True, sequenceStartTime=True))
            end = int(maya.cmds.shot(shot, q=True, sequenceEndTime=True))
            camera = maya.cmds.ls(maya.cmds.shot(shot, q=True, currentCamera=True), cameras=True)

            for frame in range(start, end+1):
                if camera and frame in frame_data:
                    frame_data[frame]['camera'] = camera[0]
                    frame_data[frame]['camera_focal'] = self.eval_camera_focal(camera[0], frame)

        meta_data = {
            "frame_rate": get_maya_frame_rate(unit),
            "frame_data": frame_data,
            "camera": blast.camera,
            "scene": blast.scene_path,
            "camera_focal": focal,
            "frame_count": frame_count,
            "user": getpass.getuser(),
        }
        meta_file = blast.seq_meta_file_path()
        directory = os.path.dirname(meta_file)
        try:
            os.makedirs(directory)
        except OSError:
            pass
        if blast.sounds:
            meta_data["sounds"] = []
            blast.sounds_files = []
            for sound in blast.sounds:
                try:
                    sound_file = compute_smart_path(maya.cmds.sound(sound, q=True, file=True))
                except Exception as e:
                    print("Cannot load sound %s: %s" % (sound, e))
                    continue
                filename = os.path.basename(sound_file)
                if not os.path.exists(sound_file):
                    if not maya.cmds.about(batch=True):
                        maya.cmds.confirmDialog(title='Sound', message="Cannot find %r !" % sound_file, button=['Ok'],
                                                defaultButton='Ok', dismissString='Ok')
                else:
                    dest_sound_file = os.path.join(directory, filename)
                    print(dest_sound_file)

                    shutil.copyfile(sound_file, dest_sound_file)
                    source_start = maya.cmds.sound(sound, q=True, sourceStart=True)
                    source_end = maya.cmds.sound(sound, q=True, sourceEnd=True)
                    offset = maya.cmds.sound(sound, q=True, offset=True) - blast.start - source_start
                    meta_data["sounds"].append({
                        "filename": filename,
                        "offset": offset,
                        "source_start": source_start,
                        "source_end": source_end
                    })
                    blast.sounds_files.append(dest_sound_file)
        with open(meta_file, 'w') as fp:
            dump(meta_data, fp)
        blast.meta_file = meta_file
        blast.write_info(True)
        return meta_file

    def _do_one_blast(self, path, type, camera, sounds, start, end, display_types, bg_color,
                      supa_distord_compatible, display_options, hud_options, display_grid, width, height, scale):
        maya = self._get_maya()

        with self._blast_context(camera, start, end, display_types, bg_color,
                                 supa_distord_compatible, display_options, hud_options, display_grid):
            dir, filename = os.path.split(path)
            filename = filename.split('.')[0]
            if not os.path.exists(dir):
                os.makedirs(dir)

            if type == MOV:
                format = 'qt'
                compression = 'H.264'

            else:
                format = 'image'
                compression = 'jpg'
                if not os.path.exists(dir):
                    os.makedirs(dir)

            maya.cmds.playblast(
                startTime=start,
                endTime=end,
                format=format,
                filename=os.path.join(dir, filename),
                sequenceTime=0,
                clearCache=1,
                viewer=0,
                sound=sounds[0] if sounds else None,
                showOrnaments=1,
                offScreen=True,
                fp=4,
                percent=100.0 * scale,
                compression=compression,
                quality=100,
                w=width,
                h=height,
            )

    def _do_blast(self, blast_type, blast):
        '''
        :param type: must be one of .cmds.MOV / .cmds.SEQ 
        :param (BlastInfos) blast: object that contain all the UI setting parameters
        '''
        from ..utils import get_all_audios
        maya = self._get_maya()
        cmds = maya.cmds
        path = blast.get_file_path().split('.', 1)[0]  # maya will add the extension
        if blast.use_sequencer:
            blasts = []
            blast.sounds = get_all_audios(blast.start, blast.end)

            for shot in maya.cmds.sequenceManager(listShots=True):
                start = cmds.shot(shot, q=True, sequenceStartTime=True)
                end = cmds.shot(shot, q=True, sequenceEndTime=True)
                if start >= blast.end or end < blast.start:
                    continue
                blast.camera = maya.cmds.shot(shot, q=True, currentCamera=True)

                blasts.append((
                    path, blast_type, maya.cmds.shot(shot, q=True, currentCamera=True),
                    None, start, end,
                    blast.display_types, blast.bg_color,
                    blast.supa_distord_compatible, blast.display_options, blast.hud_options, blast.display_grid,
                    blast.width, blast.height,
                    cmds.shot(shot, q=True, scale=True)
                ))
        else:
            if '*' in blast.sounds:
                blast.sounds = get_all_audios(blast.start, blast.end)
            blasts = [(
                path, blast_type, blast.camera, blast.sounds, blast.start, blast.end, blast.display_types,
                blast.bg_color, blast.supa_distord_compatible, blast.display_options,
                blast.hud_options, blast.display_grid, blast.width, blast.height, blast.scale
            )]

        self._make_meta_data_file(blast)
        for blast in blasts:
            self._do_one_blast(*blast)

    def get_montage_range(self):
        from ..utils import get_range
        if self.montage_range_value:
            self.montage_range_value.touch()
            ret = self.montage_range_value.get()
            (first, last) = ret
            return int(first), int(last)
        return get_range()

    def get_render_size(self):
        maya = self._get_maya()
        w = maya.cmds.getAttr('defaultResolution.width')
        h = maya.cmds.getAttr('defaultResolution.height')
        return int(w), int(h)

    def get_default_camera(self):
        return self.default_camera

    def get_available_cameras(self):
        try:
            maya = self._get_maya()
        except PlayblastError:
            return [self.default_camera]
        maya_cameras = maya.cmds.ls(cameras=True)
        return maya.cmds.listRelatives(maya_cameras, parent=True)

    def sequencer_is_available(self):
        try:
            maya = self._get_maya()
        except PlayblastError:
            return True
        return bool(maya.cmds.sequenceManager(listShots=True))

    def get_default_audio(self):
        return '*'

    def get_available_audios(self):
        try:
            maya = self._get_maya()
        except PlayblastError:
            return []
        return maya.cmds.ls(type='audio')

    def make_blast_movie(self, blast):
        if blast.has_mov:
            raise PlayblastError('This blast already has a movie. Cannot overwrite it.')
        raise PlayblastError('This function is not yet implemented')
    
    def extract_blast_images(self, blast):
        if blast.has_seq:
            raise PlayblastError('This blast already has images. Cannot overwrite it.')
        raise PlayblastError('This function is not yet implemented')
    
    def view_blast_seq(self, blast):
        self.play_seq_action.run(blast.seq_path())

    def view_blast_movie(self, blast):
        self.play_movie_action.run(blast.movie_path())

    def explore_blast(self, blast):
        from smks_studio.utils.file import open_file_manager
        open_file_manager(blast.path)

    def check_blast(self, blast):
        warning = ''
        if not os.path.isfile(blast.scene_path):
            warning = 'This blast has no corresponding scene (may be a asynchronous blast) ' \
                      'and should not be published !'
        elif os.path.getmtime(blast.scene_path) > blast.timestamp:
            warning = 'This blast has been made before last modification of the corresponding scene'
        elif -1 in blast.seq_disk_range:
            warning = 'This blast has invalid range ' \
                      'and should not be published !'
        else:
            expected_range = self.get_montage_range()
            if blast.has_seq and\
                    (blast.seq_disk_range[0] != expected_range[0] or blast.seq_disk_range[1] != expected_range[1]):
                warning = 'The blast range does not correspond to the montage ' \
                          'and should not be published ! (expected: %r, found: %r)' \
                          % (expected_range, blast.seq_disk_range)
                return False, warning
        return True, warning

    def publish_layout_blast(self, blast, publish_message, shots_by_status, status, validate):
        action_params = {
            "publish_message": publish_message,
            "status": status,
            "shots_by_status": shots_by_status,
            "task_type": None,
            "validate": validate,
            "blast_path": blast.seq_path(),
            "blast_pattern": blast.seq_pattern(),
            "meta_file": blast.meta_file,
            "sounds_files": blast.sounds_files,
            "scene_file": blast.scene_path,
        }

        self.publish_blast(blast, action_params)

    def publish_anim_blast(self, blast, publish_message, status, task_type, validate):
        action_params = {
            "publish_message": publish_message,
            "status": status,
            "shots_by_status": None,
            "task_type": task_type,
            "validate": validate,
            "blast_path": blast.seq_path(),
            "blast_pattern": blast.seq_pattern(),
            "meta_file": blast.meta_file,
            "sounds_files": blast.sounds_files,
            "scene_file": blast.scene_path,
        }

        self.publish_blast(blast, action_params)

    def publish_blast(self, blast, action_params):

        maya = self._get_maya()
        maya.cmds.file(save=True)

        blast.published_version = "Publish in progress"
        blast.write_info(allow_overwrite=True)
        try:
            info = self.publish_blast_action.run(blast_info=action_params)
            published_version = info['version']

            blast.published_version = published_version
        except:
            blast.published_version = None
            blast.write_info(allow_overwrite=True)
            raise
        blast.write_info(allow_overwrite=True)
