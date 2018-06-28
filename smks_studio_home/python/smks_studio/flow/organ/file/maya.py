from __future__ import absolute_import
import logging
# lib imports

import kabaret.flow2 as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports
from .reversion_file import ReversionFile
from ..action.maya import MayaEdit
from ..action.edit_action import TextEditorsAction

class MayaSceneMayaProcs(flow.Object):
    
    scene = flow.Parent()

    @staticmethod
    def open_new_scene_script(messager, scene_path):
        import maya.cmds #@UnresolvedImport
        maya.cmds.file(newFile=True, force=True)
        maya.cmds.file(rename=scene_path)

    @staticmethod
    def open_scene_script(messager, scene_path):
        import maya.cmds #@UnresolvedImport
        maya.cmds.file(scene_path, open=True, force=True)
    
    @staticmethod
    def apply_settings_script(messager, settings):
        '''
        settings must be a dict containing stuff like:
          padding=4
          pixel_aspect_ratio=1.0
          height=1080
          frame_rate=25
          width=1920
          maya_project_path=<str>
          user_away_path=<str>
        '''
        import maya.cmds #@UnresolvedImport outside maya
        
        from smks_studio.flow.organ.organ_procs import utils

        logging.getLogger('kabaret.smks_studio.resolve').info('Apply settings:')
        frame_rate = settings.get('frame_rate') or 25
        logging.getLogger('kabaret.smks_studio.resolve').info('   FrameRate: %r'%frame_rate)

        def set_frame_rate(rate):
            to_unit = {
                15:    'game',
                24:    'film',
                25:    'pal',
                30:    'ntsc',
                48:    'show',
                50:    'palf',
                60:    'ntscf',
            }
            units = to_unit.get(frame_rate, '%sfps' % rate)
            maya.cmds.currentUnit(time=units)
            maya.cmds.optionVar(stringValue=('workingUnitTimeDefault', units))

        set_frame_rate(frame_rate)
        
        w = settings.get('width', 10)
        h = settings.get('height', 10)
        logging.getLogger('kabaret.smks_studio.maya').debug('   Width: %r'%w)
        logging.getLogger('kabaret.smks_studio.maya').debug('   Height: %r'%h)
        if w != -1:
            maya.cmds.setAttr("defaultResolution.width", w)
        if h != -1:
            maya.cmds.setAttr("defaultResolution.height", h)
    
        padding = settings.get('padding', 4)
        logging.getLogger('kabaret.smks_studio.maya').info('   Padding: %r'%padding)
        maya.cmds.setAttr("defaultRenderGlobals.extensionPadding", padding)
    
        calculated_dar = w/(h*1.0)
        logging.getLogger('kabaret.smks_studio.maya').info('   DeviceAspectRatio (calculated): %r'%calculated_dar)
        maya.cmds.setAttr("defaultResolution.deviceAspectRatio", calculated_dar) 
    
        par = settings.get('pixel_aspect_ratio', 1.0)
        logging.getLogger('kabaret.smks_studio.maya').info('   PixelAspectRatio: %r'%par)
        maya.cmds.setAttr("defaultResolution.pixelAspect", par)
    
        proj_path = settings.get('maya_project_path')
        if proj_path is None:
            logging.getLogger('kabaret.smks_studio.maya').info('   Warning: Maya Project Path not found in settings.')
        else:
            logging.getLogger('kabaret.smks_studio.maya').info('   Maya Project Path:' + proj_path)
            utils.ensure_dir_exists(proj_path, add_to_reversion=False, messager=messager)
            maya.mel.eval('setProject("%s")'%proj_path)
        
        user_away_path = settings.get('user_away_path')
        if user_away_path is None:
            logging.getLogger('kabaret.smks_studio.maya').info('   Warning: User Away Path not found in settings.')
        else:
            logging.getLogger('kabaret.smks_studio.maya').info('   User Away Path:' + user_away_path)
            utils.ensure_dir_exists(user_away_path, add_to_reversion=False, messager=messager)

    @staticmethod
    def set_playback_range_script(messager, first, last):
        messager('Updating Playback and Animation Range to %s->%s' % (first, last))
    
        import maya.cmds #@UnresolvedImport
        maya.cmds.playbackOptions(min=first, ast=first, max=last, aet=last)

    def initialize_standalone(self, job):
        if job.add_progress('Initialize Maya'):
            try:
                import maya.standalone; maya.standalone.initialize() #@UnresolvedImport
            except:
                import traceback

                logging.getLogger('kabaret.smks_studio.maya').error('\n'.join((
                    '--------- Initializing MAYA ---------',
                    traceback.format_exc(),
                    '-------------------------------------------'
                )))
                raise Exception('Error Initializing Maya. Did you use mayapy.exe?!?')
            
    def open_new_scene(self, job):
        if job.add_progress('Open new scene'):
            project = self.root().project()
            settings = project.settings.maya.get_maya_settings()
            
            self.open_new_scene_script(job.show_message, self.scene.filename.get())
            self.apply_settings_script(job.show_message, settings)
            
    def open_scene(self, job, scene_title='the'):
        if job.add_progress('Opening %s Scene' % (scene_title,)):
            project = self.root().project()
            settings = project.settings.maya.get_maya_settings()
            
            self.open_scene_script(job.show_message, self.scene.filename.get())
            self.apply_settings_script(job.show_message, settings)
            
    def open_valid_scene(self, job, scene_title='the'):
        if job.add_progress('Opening %s VALID Scene' % (scene_title,)):
            project = self.root().project()
            settings = project.settings.maya.get_maya_settings()
            
            self.open_scene_script(job.show_message, self.scene.get_valid_filename())
            self.apply_settings_script(job.show_message, settings)
    
    def save_scene(self, job, scene_title='the'):
        if job.add_progress('Saving %s Scene' % (scene_title,)):
            import maya.cmds #@UnresolvedImport
            maya.cmds.file(rename=self.scene.filename.get())
            maya.cmds.file(save=True, force=True, type="mayaAscii")
    
    def save_scene_as(self, job, filename):
        if job.add_progress('Saving Scene as %s' % (filename,)):
            import maya.cmds #@UnresolvedImport
            maya.cmds.file(rename=filename)
            maya.cmds.file(save=True, force=True, type="mayaAscii")
        
    def set_playback_range(self, job, first, last):
        if job.add_progress('Set Playbakc Range'):
            self.set_playback_range_script(job.show_message, first, last)
            
class MayaScene(ReversionFile):

    ICON = 'maya'

    maya_edit = flow.Child(MayaEdit).ui(label='Open in Maya')

    _maya_procs = flow.Child(MayaSceneMayaProcs)

    def path_extension(self):
        return 'ma'

class MayaEdits(ReversionFile):
    
    ICON = 'maya'
    
    text_edit = flow.Child(TextEditorsAction)
    
    def path_extension(self):
        return 'editMA'
