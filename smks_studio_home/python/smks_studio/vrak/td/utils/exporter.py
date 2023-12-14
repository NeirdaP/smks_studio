'''

Add export option to render entity.

'''
import logging
import os

from vrak.entities.vrak_entities.render import Render
from vrak.entities.vrak_entities import BoolParam
from vrak.entities._base_entities import Param, FileParam
from smks_studio.utils.file import get_user_disk


class TD_Render(Render):
    entities = Param("")
    verbose = BoolParam(False)
    camera = Param()
    first = Param()
    last = Param()
    export_path = FileParam(os.path.join(get_user_disk(), '/TPS'))
    separate_files = BoolParam(True)

    def _create_bat_file(self, file_path, frame_range):
        import maya.cmds
        '''
        Create a bat file with current VRay version set
        '''
        yeti_root_path = r'I:\bin\_TMP\Yeti\Yeti-v2.0.25_Maya2015\bin'
        # Get path
        vray_root_path = maya.cmds.pluginInfo('vrayformaya.mll', query=True, path=True).split('maya_vray')[0].replace('/','\\')
        try:
            yeti_root_path = maya.cmds.pluginInfo('pgYetiMaya.mll', query=True, path=True).split('plug')[0].replace('/','\\')+'\\bin'
        except Exception as e:
            logging.warning(e)
        bat_file_path = file_path.replace('vrscene', 'bat')

        # Get current render layer cause vray is a bitch and add render layer name to
        # vrscene file when there is multiple render layer
        layers = maya.cmds.ls(type='renderLayer')
        if layers > 1:
            current_renderlayer = maya.cmds.editRenderLayerGlobals(query=True, currentRenderLayer=True)
            if current_renderlayer == 'defaultRenderLayer':
                current_renderlayer = 'masterLayer'
        else:
            current_renderlayer = layers[0]

        bat_file_content = r'''
            @echo off
            set VRAY_VERSION=;%s
            echo VRAY_VERSION
            echo %%VRAY_VERSION%%
            set PATH=%%PATH%%%%VRAY_VERSION%%maya_vray\bin;%s
            echo PATH
            echo %%PATH%%
            set VRAY_PLUGINS_x64=%%VRAY_VERSION%%maya_vray\vrayplugins;%s
            echo VRAY_PLUGINS_x64
            echo %%VRAY_PLUGINS_x64%%
            set VRAY_OSL_PATH_x64=%%VRAY_VERSION%%vray\opensl
            echo VRAY_OSL_PATH_x64
            echo %%VRAY_OSL_PATH_x64%%
            set VRAY_AUTH_CLIENT_FILE_PATH=\\supafiles.isi01.supamonks.lan\IT\bin\vray
            echo VRAY_AUTH_CLIENT_FILE_PATH
            echo %%VRAY_AUTH_CLIENT_FILE_PATH%%
            set PEREGRINEL_LICENSE=I:\bin\_TMP\Yeti\rlm\yeti.lic
            "%s\maya_vray\bin\vray.exe" -sceneFile="%s" -imgFile="%s.exr" -display=0 -frames=%d,%d -verboseLevel=2 -progressUpdateFreq=30000
            pause
        '''%(
            vray_root_path,
            yeti_root_path,
            yeti_root_path,
            vray_root_path,
            file_path.replace('/','\\').replace('.vrscene', '_%s.vrscene' % current_renderlayer),
            file_path.replace('.vrscene', '').replace('/','\\'),
            frame_range[0],
            frame_range[1]
            )

        with open(bat_file_path, 'w') as fh:
            fh.write(bat_file_content)

    def _configure_maya_export_vrscene(self, exec_context):
        '''
        Configure maya to export vrscene file.
        Setting vray export options (disable render, enable export vrscene, activate file separation)
        Setting animation export
        '''
        import maya.cmds
        import os

        # Manage folders
        scenename = maya.cmds.file(q=True, sn=True)
        foldername = scenename.replace('\\', '/').split('/')[-1].split('.')[0]
        export_path = str(self.export_path.get())
        folderpath = export_path +'/'+foldername.replace('//','/')+'/'
        file_path = export_path +'/'+foldername+'/'+foldername+'.vrscene'
        if not os.path.exists(folderpath):
            os.makedirs(folderpath)

        # Get frame range
        start_frame = self.first
        if not start_frame:
            start_frame = maya.cmds.playbackOptions(query=True, ast=True)

        end_frame = self.last
        if not end_frame:
            end_frame = maya.cmds.playbackOptions(query=True, aet=True)

        # Enable vrscene export
        maya.cmds.setAttr('vraySettings.vrscene_on', 1)
        maya.cmds.setAttr('vraySettings.vrscene_render_on', 0)
        maya.cmds.setAttr('vraySettings.vrscene_filename', file_path, type="string")
        maya.cmds.setAttr('vraySettings.misc_separateFiles', self.separate_files)

        # Enable animation export
        maya.cmds.setAttr('vraySettings.animType', 1)
        maya.cmds.setAttr('defaultRenderGlobals.startFrame', start_frame)
        maya.cmds.setAttr('defaultRenderGlobals.endFrame', end_frame)
        frame_range = [start_frame, end_frame]

        return file_path, frame_range

    def _clean_config_vrscene(self, exec_context):
        '''
        Clean export configuration (activate render, disable export, disable anim)
        '''
        import maya.cmds

        # Disable vrscene export
        maya.cmds.setAttr('vraySettings.vrscene_on', 0)
        maya.cmds.setAttr('vraySettings.vrscene_render_on', 1)

        # Disable animation export
        maya.cmds.setAttr('vraySettings.animType', 0)

    @Render.exec_name
    def export(self, exec_context):
        '''
        Right click option to export this render entity to vrscene
        '''
        exec_context.build_all_entities()
        # Prepare maya to export render
        file_path, frame_range = self._configure_maya_export_vrscene(exec_context)
        # Create bat launcher
        self._create_bat_file(file_path, frame_range)
        # Launch render using VRAK entities
        self._configure_and_launch_maya_render(exec_context)
        # Clean maya after export
        self._clean_config_vrscene(exec_context)
