'''



'''
import os

from vrak.entities._base_entities import Executable, Param, BoolParam, Render

from .factories import SmksVrakEntityFactory


#---- DESACTIVATED: we are using the neopipe to submit... @SmksVrakEntityFactory.register
class SmedgeSubmit(Executable):
    render_entity = flow.Param('RENDERS/All')
    scene_path = flow.Param('_AUTO_')
    job_name = flow.Param('_AUTO_')
    start = flow.Param('_AUTO_')
    end = flow.Param('_AUTO_')
    packed_size = flow.Param(5)
    pool = flow.Param('SUPA_ALL')
    paused = BoolParam(True)
    priority = flow.Param(10)
    
    def get_stage_path(self, app):
        stage_path = app.session().stage().filename()
        return stage_path
    
    def get_range(self, app):
        start = self.start
        if start == '_AUTO_':
            try:
                import maya.cmds
            except ImportError:
                raise Exception('Could not guess start frame (works only inside maya)')
            start = maya.cmds.playbackOptions(min=True, q=True)
        try:
            start = int(start)
        except:
            raise Exception('Bad value for start: %r (should be an int)' % (start,))
        

        end = self.end
        if end == '_AUTO_':
            try:
                import maya.cmds
            except ImportError:
                raise Exception('Could not guess end frame (works only inside maya)')
            end = maya.cmds.playbackOptions(max=True, q=True)
        try:
            end = int(end)
        except:
            raise Exception('Bad value for end: %r (should be an int)' % (end,))
        
        return start, end
        
    def get_scene_path(self, app):
        scene_path = self.scene_path
        if scene_path == '_AUTO_':
            stage_path = self.get_stage_path(app)
            if stage_path:
                return stage_path.rsplit('.', 1)[0]+'.ma'
            try:
                import maya.cmds
            except ImportError:
                raise Exception('Could not guess the scene path (no stage file name and not under maya)')
            return maya.cmds.file(q=True, sn=True)

        return scene_path
    
    def get_render_entity(self, app):
        render_path = self.render_entity
        if not render_path:
            raise Exception('The "render_entity" parameter is not set')

        path = str(render_path)
            
        try:
            render = self.get_entity_from_path(app, path)
        except Exception, err:
            raise Exception('Could not find an entity from path %r. (%r)' % (render_path, err))

        if render.etype != Render:
            raise Exception('The entity %r is not a VRAK "Render" entity.' % (render,))
                
        return render

    def get_camera_name(self, render):
        try:
            cam = render.get_camera()
        except AttributeError:
            try:
                cam = render.camera
            except AttributeError:
                raise ValueError(
                    'The entity %r does not have a get_camera() method, nor a "camera" attribute. '
                    'Could not get the camera to submit to smedge.' % (
                        render.eid
                    )
                )
        return cam
    
    def get_named_scene_path(self, scene_path):
        return None
    
        import smks.named
        named_scene_path = smks.named.Store.from_path(scene_path)
        print '---->', scene_path, '->', named_scene_path
        print '-->', named_scene_path.path
        return named_scene_path
    
    def get_render_dir(self, named_scene_path):
        return 'P:/PROJECTS/BDS/System/Admin/Repository/BDS008/Image/Lighting/S001/P027'

    def get_submit_cmd(self, app):
        try:
            stage_path = self.get_stage_path(app)
            scene_path = self.get_scene_path(app)
            render = self.get_render_entity(app)
            camera_name = self.get_camera_name(render)
        except Exception, err:
            raise Exception('Could not build submit command (%s)' % (err,))

        submit_exe = r'I:\bin\Smedge3\submit.exe'
        render_exe = r'D:\Autodesk\Maya2012\bin\Render.exe'
        job_name = self.job_name or '%s %s' % (os.path.basename(stage_path), render.eid)
        pool = self.pool
        try:
            priority = int(self.priority)
        except:
            priority = 0
        range = '%i-%i' % (self.get_range(app))
        try:
            packet_size = int(self.packet_size)
        except:
            raise Exception('Bad value for packet size: %r (should be an int)')
        paused = self.paused
        
        #named_scene_path = self.get_named_scene_path(scene_path)
        render_dir = ''#self.get_render_dir(scene_path)
        image_name = 'BDS008_S001_P027-Lighting-Render_<Layer>/V8=BDS008_S001_P027-Lighting-Render_<Layer>/BDS008_S001_P027-<Layer>'
        image_type = 'png'
                
        log_path = 'P:/PROJECTS/BDS/System/Logs/smedge_jobs/BDS008/dee/SUPA-08/tests'
        
        cam_flag = ''
        if camera_name:
            cam_flag = '-cam '+camera_name
        
        from . import smedge_submit_hooker
        hooker_path = os.path.dirname(os.path.abspath(smedge_submit_hooker.__file__)).replace('\\', '/')
        hooker_name = smedge_submit_hooker.__name__.rsplit('.', 1)[-1]
        smks_admin_path = os.environ['SMKS_ADMIN_PATH']
        smks_proj = os.environ['SMKS_PROJ']
        pre_render_cmd = (
            'python \\\\\\"'
                'import sys; sys.path.insert(0, %r); '
                'import pprint; pprint.pprint(sys.path); '
                'import %s as hooker; '
                'hooker.smedge_pre_render_cmd(%r, %r, %r, %r); '
            '\\\\\\";' % (hooker_path, hooker_name, stage_path, render.eid, smks_admin_path, smks_proj)
        )
        
        cmd = (
            submit_exe+' script '
            '-type vr4m '
            '-executable '+render_exe+' '
            '-name "'+job_name+'" '
            '-scene '+scene_path+' '
            '-paused '+(paused and 'yes' or 'no')+' '
            '-pool '+pool+' '
            '-priority '+str(priority)+' '
            '-cpus 0 '
            '-range '+range+' '
            '-packetsize '+str(packet_size)+' '
            '-extra "'
                '-rd '+render_dir+' '
                '-im '+image_name+' '
                '-of '+image_type+' '
                ''+cam_flag+' '
                '-preRender \\"'+pre_render_cmd+'\\" '
            '" '
            '-DetectErrors 0 '
            '-CheckReturnValue 0 '
            '-OutputPath '+log_path+' '
        )
        return cmd

    def get_report(self, app):
        ret = super(SmedgeSubmit, self).get_report(app)
        
        render = None
        try:
            render = self.get_render_entity(app)
        except Exception, err:
            render_infos = '<B><font color=#FF0000>%s</font>' % (err,)
            camera_name = 'Render Entity not found, cannot lookup camera name'
        else:
            render_infos = 'Found: %s (%s)' % (render.eid, render.__class__.__name__)
            try:
                camera_name = self.get_camera_name(render)
            except Exception, err:
                camera_name = '<B><font color=#FF0000>%s</font>' % (err,)
        
        ret += (
            '<p>'
            'Executing this Entity will submit to Smedge a job that renders the specified scene with the specified Render Entity.<br>'
            'If the scene_path parameter has the value "_AUTO_", the path of the maya scene is guessed:<b>'
            '<ul>'
            '  <li>The current maya scene is used if VRAK is running inside maya</li>'
            '  <li>The name of the current loaded stage is used, with the extension replaced by ".ma"</li>'
            '</ul>'
            '</p>'
            '<p>'
            '<table border=1 cellpadding=5>'
                '<tr><td align=right>Scene Path</td><td>%s</td></tr>'
                '<tr><td align=right>Render Entity</td><td>%s</td></tr>'
                '<tr><td align=right>Camera Name</td><td>%s</td></tr>'
            '</table>'
            '</p>'
        )%(
            self.get_scene_path(app),
            render_infos,
            camera_name,
        )
         
        try:
            cmd = self.get_submit_cmd(app)
        except Exception, err:
            cmd = '<B><font color=#FF0000>%s</font>' % (err,)
        else:
            cmd = cmd.replace('<', '&lt;').replace('>', '&gt;')
        ret += '<p><b>Submit Command:</b><br>%s</p>' % (cmd,)
        
        return ret

    @Executable.exec_name
    def submit(self, exec_context):
        cmd = self.get_submit_cmd(exec_context.app)
        print 'Executing cmd:\n', cmd
        exit_status = os.system(cmd)

