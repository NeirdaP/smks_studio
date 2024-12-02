"""
Nuke file
"""
import os
import functools
import kabaret.flow as flow

# smks_studio.flow.organ imports
from smks_kabaret.flow import SmksMap
from smks_studio.flow.common.action.nuke import NukeEdit
from smks_studio.flow.common.file.file import File
from smks_kabaret.flow import SmksAction
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.jobs.local_job import RunJobAction, NukeLocalJob, SingleRunningJobs


nuke_render_step = 0
nuke_render_end = 0
render_progression_visitor = None


def print_progression(step, end):
    print("Nuke Rendering {}/{}".format(step, end))


def nuke_render_progression():
    global nuke_render_step, nuke_render_end, render_progression_visitor
    nuke_render_step += 1

    if not render_progression_visitor:
        render_progression_visitor = print_progression

    render_progression_visitor(nuke_render_step, nuke_render_end)


class NukeScript(File):

    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/compositing"

    ICON = 'nuke'

    nuke_edit = flow.Child(NukeEdit).ui(label='Open in Nuke')  # type: NukeEdit

    def path_extension(self):
        return 'nk'

    def get_edit_action(self):
        return self.nuke_edit

    @classmethod
    def type_name(cls):
        from smks_studio.utils.python.string import titlelized
        return titlelized(cls.__name__)

    def get_context_node(self):
        from smks_kabaret.utils import find_attr_in_parents
        get_context_node = find_attr_in_parents(self, "get_context_node")
        if get_context_node:
            return get_context_node()
        return None

    def render_local(self, render_folders, write_nodes, start, end, version, settings=None,
                     progression_visitor=None):
        """
        :param render_folders:
        :param write_nodes:
        :param start:
        :param end:
        :param version:
        :param settings:
        :param (int, int) -> None progression_visitor: visitor which is called to
        inform about the rendering progression, it takes the current step and the maximum steps
        """
        from smks_studio.flow.common.dcc_scripts.nuke.utils import nuke
        from smks_studio.flow.common.dcc_scripts.nuke.py_render import out_config

        global nuke_render_step, nuke_render_end, render_progression_visitor

        vs_system = self.root().project().versioning_system()
        script_object = self

        if not settings:
            settings = self._parent.get_settings()
        width = settings.image.width.get()
        height = settings.image.height.get()
        image_extension = settings.compo_render.extension.get()
        color_space = settings.image.get_render_colorspace()

        vs_system.add_version_to_version(script_object, version, vs_system.get_valid_version())

        script_basename = os.path.split(script_object.path())[-1].split('.', 1)[0].split('=', 1)[-1]

        os.environ['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_WIDTH'] = str(width)
        os.environ['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_HEIGHT'] = str(height)
        os.environ['SMKS_RENDER_OUT_CONFIG_NAME'] = image_extension
        os.environ['SMKS_NUKE_RENDER_OUT_COLOR_SPACE'] = color_space

        nuke_render_step = 0
        nuke_render_end = (end - start) * len(write_nodes)
        render_progression_visitor = progression_visitor

        nuke.removeAfterFrameRender(nuke_render_progression)
        nuke.addAfterFrameRender(nuke_render_progression)

        for render_node_name in write_nodes:
            print("Rendering", render_node_name)
            output_folder = render_folders.get_folder_from_scene_name_and_render_name(
                script_basename, render_node_name, True
            )
            img_basename = os.path.basename(output_folder.path())

            # Dirty solution to shorten the path name (otherwise it exceeds the 260characters limits)
            img_basename_splitted_1 = '_'.join(img_basename.split('_')[:2])
            img_basename_splitted_2 = '_'.join(img_basename.split('_')[3:])
            joined_img_basename = '_'.join([img_basename_splitted_1, img_basename_splitted_2])
            img_basename = joined_img_basename

            if version:
                destination_folder = output_folder.ensure_version_exists(version, in_repo=True)
            else:
                layer_version = output_folder.compute_new_version()
                destination_folder = output_folder.ensure_version_exists(layer_version,
                                                                         in_repo=True)

            image_name = os.path.join(destination_folder, img_basename) + '.%04d'
            if image_extension:
                image_name += '.' + out_config.get_config_extension(image_extension)

            os.environ['SMKS_RENDER_OUT_PATH_{}'.format(render_node_name)] = image_name
            node = nuke.toNode(render_node_name)
            nuke.render(node, start, end)


class AddTemplateAction(SmksAction):

    ICON = 'add'
    _map = flow.Parent()
    template_name = flow.SessionParam("")

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.template_name.set("%s%03d" % (self._map.mapped_type().__name__, len(self._map) + 1))
        return super(AddTemplateAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return
        self._map.add(self.template_name.get())
        self._map.touch()


class NukeTemplates(SmksMap, FolderMixin):
    ICON = 'nuke'
    add_template = flow.Child(AddTemplateAction)

    """
    TODO: pouvoir glisser une compo nuke dans la liste de template
    _remove_asset = flow.Child(RemoveAssetFromCasting)
    _add_missing = flow.Child(AddMissingAssetToCasting)
    """

    def path_dirname(self):
        return os.path.join(super(NukeTemplates, self).path_dirname(), "COMMON_RESSOURCES")

    def columns(self):
        return ['Name', 'Type', 'Summary']

    def _fill_row_cells(self, row, item):
        try:
            row['Name'] = os.path.relpath(item.file.path(), self.path())
        except:
            row['Name'] = os.path.relpath(item.path(), self.path())
        row['Type'] = item.type_name()
        row['Summary'] = item.summary()

    @classmethod
    def mapped_type(cls):
        return NukeTemplate


class InitNukeTemplateJob(NukeLocalJob):

    _jobs = flow.Parent()
    _action = flow.Parent(2)
    _scene = flow.Parent(3)

    def get_environment_namespace(self):
        return "Nuke", self.name()

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.nuke import utils

        self._scene.add_to_versioning()
        scene_path = self._scene.path().replace("\\", "/")
        NB_STEPS = 1

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Initializing Nuke Template Scene.')
        utils.save_scene(scene_path)
        self._scene.do_publish("Publishing Nuke Template")
        self._scene.touch()


class InitNukeTemplateJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitNukeTemplateJob


class InitializeTemplateAction(RunJobAction):
    ICON = 'init-file'
    CANCEL, FORCE = 'Sorry Dee and Steeve...', 'Nobody care ! Override !'

    _file = flow.Parent()
    _init_jobs = flow.Child(InitNukeTemplateJobs)

    def allow_context(self, context):
        return True

    def _get_jobs(self, button):
        return self._init_jobs

    def needs_dialog(self):
        if os.path.exists(self._file.path()):
            self.message.set('Compo Scene Already exists...<br/>dummy...')
            return True
        else:
            return False

    def get_buttons(self):

        if os.path.exists(self._file.path()):
            self.set_warning_message("The file %s already exists !" % self._file.path())
            return [self.CANCEL, self.FORCE]
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.FORCE or not os.path.exists(self._file.path()):
            self._file.touch()
            super(InitializeTemplateAction, self).run(button)

    def _configure_job(self, job, button):

        pass


class NukeTemplate(NukeScript):
    scene = flow.Parent()
    initialize = flow.Child(InitializeTemplateAction)
