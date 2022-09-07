import os
import logging

import kabaret.flow as flow

from smks_studio.flow.organ.muster import maya_render_vrak_hooker
from smks_studio.flow.organ.muster.submit import JobSettingsGroup
# from smks_studio.flow.organ.action.maya import MayaEnv2015  # Obsolete
from smks_studio.flow.organ.file.browsing.browser import PDPlayer
from smks_studio.flow.organ.file.file import ExploreEditAction


def ensure_folder_exists(muster, session, project_name, pack_name, output_folder, asset_name, dept):
    folders = muster._get_folders(session)

    job_path = [project_name, pack_name] + output_folder.split('_') + [asset_name, dept]

    folder_id = muster._get_folder(session, job_path, folders)
    if folder_id is None:
        return muster.create_folder(session, job_path, folders)
    return folder_id


def submit_vray_job(
        project, pack_name, delivery_folder, dept, project_tools_path,
        scene_path, vrak_path, output_path, maya_project_path,
        render_eids, cam_name,
        first, last, step, image_extension, image_width, image_height, env,
        pools='SUPA_ALL', priority=1, packet_size=5, paused=True
):
    '''
    NB: output_path must be in WORK and not a versionned folder, it will contain versionned folder.
    '''

    logger = logging.getLogger('kabaret.smks_studio.muster')

    muster = project.muster
    session = muster.get_session()

    # Muster API in no unicode compatible :/
    dept = str(dept)
    output_path = str(output_path)
    maya_project_path = str(maya_project_path.replace('\\', '/'))
    pools = str(pools)
    render_eids = [str(i) for i in render_eids]
    cam_name = cam_name
    image_extension = str(image_extension)

    project_name = str(project.name())

    # Set the version on the files we render:
    scene_path = str(scene_path)

    vrak_path = str(vrak_path)

    scene_basename = os.path.split(scene_path)[-1].split('.', 1)[0]

    logger.debug('-------------- VRay Job --------')
    logger.debug('dept        : %r' % dept)
    logger.debug('scene_path  : %r' % scene_path)
    logger.debug('vrak_path   : %r' % vrak_path)
    logger.debug('output_path : %r' % output_path)
    logger.debug('maya_project_path: %r' % maya_project_path)
    logger.debug('cam name   : %r' % cam_name)
    logger.debug('render eids : %r' % render_eids)
    logger.debug('range       : %r, %r, %r' % (first, last, step))
    logger.debug('extension   : %r' % image_extension)
    logger.debug('width       : %r' % image_width)
    logger.debug('height      : %r' % image_height)
    logger.debug('env         : %r keys' % len(env))
    logger.debug('pools       : %r' % pools)
    logger.debug('priority    : %r' % priority)
    logger.debug('packet_size : %r' % packet_size)
    logger.debug('paused      : %r' % paused)
    logger.debug('--------------------------------')

    env_str = muster.dict_to_env_str(env)

    job_ids = []
    parent_id = ensure_folder_exists(muster, session, project_name,
                                     pack_name, delivery_folder,
                                     os.path.basename(scene_path).split('_', 1)[0], dept)

    for render_eid in render_eids:
        render_name = render_eid.rsplit('/', 1)[-1]
        img_basename = scene_basename + '-Render_' + render_name
        output_folder = os.path.join(output_path, img_basename)

        if not os.path.exists(output_folder):
            os.makedirs(output_folder)

        job_name = '%s %s %s' % (
            project_name,
            scene_basename,
            render_name
        )
        logger.debug(' -> ' + job_name)
        newJob = muster._MClientAPI.MJob()
        newJob.setName(str(job_name))

        newJob.setParentId(-1)
        newJob.setDependMode(muster._MClientAPI.MJob.kJobDependSuccess)
        newJob.setJobType(muster._MClientAPI.MJob.kJobTypeJob)

        newJob.setPriority(priority)
        newJob.setPacketType(muster._MTemplateAPI.kTemplateMultiframe)
        newJob.setPacketSize(packet_size)

        newJob.setTemplateID(37)  # this is maya-vray
        # newJob.setMaximumNodes(4)
        newJob.setIncludedPools(pools)  # like "pool1,pool2"
        newJob.setProject(project_name)
        newJob.setDepartment(dept)

        ''' Template specific attributes '''
        newJob.attributeSetString('job_file', scene_path)
        newJob.attributeSetString('job_project', maya_project_path)
        newJob.attributeSetString('output_folder', output_folder)
        newJob.attributeSetString('frames_range', '%r-%r' % (first, last))
        newJob.attributeSetFloat('by_frame', step)
        newJob.attributeSetInt('step_by', step)
        newJob.attributeSetInt('MAYADIGITS', 1)

        newJob.attributeSetString('environmental_variables', env_str)

        image_name = os.path.join(output_folder, img_basename).replace('\\', '/')

        pre_render_cmd = maya_render_vrak_hooker.get_muster_pre_render_cmd(
            vrak_path, render_eid, project_name, project_tools_path,
        )
        # pre_render_cmd = '"python \\"import sys; import pprint; pprint.pprint(sys.path)\\"'
        extra = '-im %s -of "%s" -x %s -y %s -cam %s -preRender %s' % (
            image_name,
            image_extension,
            image_width,
            image_height,
            cam_name,
            pre_render_cmd,
        )
        newJob.attributeSetString('ADD_FLAGS', str(extra))

        newJob.attributeSetInt('overridestatus', paused and 2 or 1)

        if parent_id is not None:
            newJob.setParentId(parent_id)

        err = muster._MClientAPI.ActionSendJob(session, newJob)
        if err.getErrorCode() != 0:
            muster.submit_error(scene_path, err.getDescription())
        else:
            job_id = newJob.getJobId()
            logger.debug('  -> ' + str(job_id))
            muster._log('Job Submitted', 'ID=%r (%s)' % (job_id, scene_path))
            job_ids.append(job_id)

    muster._log('Submited', '%i Vray Job(s) for %s' % (len(job_ids), scene_path))
    return job_ids


class SubmitRenderAction(flow.Action):

    ICON = 'muster8'

    CANCEL, OK = 'Cancel', 'Submit'

    muster_group = flow.Parent()

    with flow.group('Image Settings'):
        width = flow.Computed()
        height = flow.Computed()
        extension = flow.Computed()
    with flow.group('Range'):
        start = flow.Computed()
        end = flow.Computed()
        step = flow.Computed()
    job_settings = flow.Child(JobSettingsGroup)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set('Submit rendering to Muster')
        return self.CANCEL, self.OK

    def run(self, button):
        if button == self.CANCEL:
            return

        if not os.path.isfile(self.muster_group.get_scene_path()) or not os.path.isfile(self.muster_group.get_vrak_path()):
            self.message.set("<font color='#F05656'>Files are not set !</font>")
            return self.get_result(close=False)

        first, last, step = self.muster_group.get_playback_range()
        width, height = self.muster_group.get_output_resolution()
        pack = self.muster_group.render_group.asset_action_framing.asset_actions.asset.pack
        submit_vray_job(self.root().project(), pack.name(), pack.output_folder.get(),
                        'Lighting', self.muster_group.get_project_tools_path(),
                        self.muster_group.get_scene_path(), self.muster_group.get_vrak_path(),
                        self.muster_group.get_output_path(), self.muster_group.get_maya_project_path(),
                        self.muster_group.get_render_eids(), self.muster_group.get_cam_name(), first, last, step,
                        self.muster_group.get_output_extension(), width, height, self.muster_group.get_render_env(),
                        self.job_settings.pool.get(), self.job_settings.priority.get(),
                        self.job_settings.packet_size.get(), self.job_settings.paused.get())

    def compute_child_value(self, child_value):
        if child_value is self.width:
            self.width.set(self.muster_group.get_output_resolution()[0])
        elif child_value is self.height:
            self.height.set(self.muster_group.get_output_resolution()[1])
        elif child_value is self.extension:
            self.extension.set(self.muster_group.get_output_extension())
        elif child_value is self.start:
            self.start.set(self.muster_group.get_playback_range()[0])
        elif child_value is self.end:
            self.end.set(self.muster_group.get_playback_range()[1])
        elif child_value is self.step:
            self.step.set(self.muster_group.get_playback_range()[2])
        else:
            super(SubmitRenderAction, self).compute_child_value(child_value)


class OpenRenderedAction(PDPlayer):

    render_group = flow.Parent()

    def _get_edited_path(self, button):
        for root, dirs, files in os.walk(self.render_group.get_output_path()):
            for filename in files:
                if filename.endswith(('.exr', '.png')):
                    return root
        return self.render_group.get_output_path()

class OpenRenderedOCCAction(PDPlayer):

    render_group = flow.Parent(2)

    def _get_edited_path(self, button):
        blasts, rgbs, occs = self.render_group.get_layers_frames(override_length=1)
        return occs[0]

class ExploreRenderedAction(ExploreEditAction):

    render_group = flow.Parent()

    def _get_edited_path(self, button):
        return self.render_group.get_output_path()


class AbstractMusterRenderGroup(flow.Object):

    exists = flow.Computed().ui(editor='bool')

    submit_render = flow.Child(SubmitRenderAction)
    open_rendered = flow.Child(OpenRenderedAction)
    open_AO = flow.Child(OpenRenderedOCCAction)
    explore_rendered = flow.Child(ExploreRenderedAction)

    def get_output_path(self):
        """
        :return: path of the rendered images
        """
        return 'Not Implemented /!\\'

    def get_output_resolution(self):
        """
        :return: tuple of number defining the resolution of the rendered images (width, height)
        """
        raise NotImplementedError()

    def get_output_extension(self):
        """
        :return: rendered images extension (str)
        """
        raise NotImplementedError()

    def get_frame_range(self):
        """
        :return: tuple of number defining the range of the rendered sequences (start, end)
        """
        raise NotImplementedError()

    def get_scene_path(self):
        """
        :return: path of the input scene path
        """
        raise NotImplementedError()

    def get_vrak_path(self):
        """
        :return: path of the input vrak path
        """
        raise NotImplementedError()

    def get_cam_name(self):
        """
        :return: the name of the cam used for the render
        """
        raise NotImplementedError()

    def get_render_eids(self):
        """
        :return: the list of eids to render
        """
        raise NotImplementedError()

    def get_render_env(self):
        env = MayaEnv2015({})

        project = self.root().project()
        project_tools_path = project.get_tools_path()
        env.set_project_tools_path(project_tools_path)
        maya_project_path = self.get_maya_project_path()
        env.set_maya_project_path(maya_project_path)

        ret = env.get_env()
        ret['_SMKS_FOR_RENDER_ENV_'] = 'TRUE'
        return ret

    def get_project_tools_path(self):
        return self.root().project().get_tools_path()

    def get_maya_project_path(self):
        return self.root().project().get_maya_project_path()

    def compute_child_value(self, child_value):
        if child_value is self.exists:
            if os.path.exists(self.get_output_path()):
                self.exists.set(any(['Render_RGB' in dirname for dirname in os.listdir(self.get_output_path())]))
            else:
                self.exists.set(False)
        else:
            super(AbstractMusterRenderGroup, self).compute_child_value(child_value)


class MusterRenderGroup(AbstractMusterRenderGroup):

    render_group = flow.Parent()
    dirname = flow.Computed()

    def compute_child_value(self, child_value):
        if child_value is self.dirname:
            self.dirname.set(
                os.path.join(
                    self.render_group.path(),
                    'RenderOut'
                )
            )
        else:
            super(MusterRenderGroup, self).compute_child_value(child_value)

    def get_output_path(self):
        return self.dirname.get()

    def get_output_resolution(self):
        return 1920, 1080

    def get_output_extension(self):
        return 'exr'

    def get_frame_range(self):
        first, last = self.render_group.get_playback_range()
        return first, last, 1

    def get_scene_path(self):
        return self.render_group.scene.filename.get()

    def get_vrak_path(self):
        return self.render_group.stage.filename.get()

    def get_cam_name(self):
        return 'cam_id0:camera'

    def get_render_eids(self):
        return ['Renderers/RGB']
