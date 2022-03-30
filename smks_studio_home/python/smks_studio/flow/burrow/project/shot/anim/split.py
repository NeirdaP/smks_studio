# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os

from kabaret import flow
from smks_kabaret.flow import SmksObject, SmksAction

from smks_kabaret.values.choices import SmksMultiChoice
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction
from smks_studio.flow.burrow.products.maya.blast import MayaBlastProduct

from smks_studio.utils.flow_utils import ActionMirror


class DestinationChoiceValue(flow.values.ChoiceValue):
    """
    Destination choice when splitting Layout
    """
    def __init__(self, parent, name):
        from smks_studio.flow.burrow.project.shot.anim import AnimTask
        from smks_studio.flow.burrow.project.shot.anim.layout import ConfoLayoutTask
        super(DestinationChoiceValue, self).__init__(parent, name)
        self._choices = {
            "Animation": AnimTask,
            "Confo Layout": ConfoLayoutTask
        }

    def choices(self):
        return self._choices.keys()

    def get_task_type(self):
        """
        Gets the task type of the current choice
        :return: Type of current choice
        """
        return self._choices.get(self.get())


class SplitJob(MayaLocalJob):

    _split_group = flow.Parent(2)
    _layout = flow.Parent(3)
    _sequence = flow.Parent(5)
    destination = flow.Param(None, DestinationChoiceValue).ui(editable=False)
    split_only_shots = flow.Param(None).ui(editable=False)
    split_only_blasts = flow.BoolParam().ui(editable=False)
    skip_confo_blasts = flow.BoolParam().ui(editable=False)

    def split_blast(self, worker, sequence_blast, shot):
        from .layout import LayoutTask
        from smks_studio.flow.common.action.video import ConvertVideo

        shot_layout = None
        for task in shot.tasks.mapped_items():
            if task.name().lower() == "layout":
                shot_layout = task
                break
        if not shot_layout:
            shot_layout = shot.add_task("Layout", LayoutTask)

        shot_blast = shot_layout.get_product_of_type(MayaBlastProduct, create=True)
        worker.message("Split blast to %s" % shot_blast.folder.path())
        original_first, original_last = self._layout.get_shot().montage.get_scene_range()
        first, last = shot.montage.get_range()
        fps = self._sequence.get_settings().image.frame_rate.get()

        if os.path.isfile(sequence_blast.movie.get_direct_read_path()):
            worker.message("Splitting video for %s [%s -> %s]" % (shot_blast.movie.path(), first, last))
            ConvertVideo.convert(sequence_blast.movie.get_direct_read_path(), shot_blast.movie.path(), "mp4",
                                 range=(first, last), frame_rate=fps)

        first, last = first + original_first, last + original_first
        blast_folder = shot_blast.folder

        blast_folder.add_to_versioning()
        blast_version = sequence_blast.folder.get_valid_versions()[0]
        blast_folder.create_new_version(blast_version, False)
        dst = blast_folder.get_version_path(blast_version, in_repo=True)
        worker.message("Send %s to %s" % (sequence_blast.folder.path(), dst))
        sequence_blast.folder.copy_to(dst, first, last)
        blast_folder.do_publish("Split from Layout", also_validate=True)

    def run_job(self, worker):
        import maya.cmds as cmds
        import math
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import rigging_anim

        from .layout import LayoutTask
        from smks_studio.flow.burrow.project.shot.anim import AnimTask

        # with profiling("MAYA_SPLIT"):
        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(0, 1, 'Split Layout.')

        # INIT
        product = self._layout.default_product()
        layout_scene = product.get_direct_read_path()
        sequence = self._layout.get_shot()
        layout_casting = sequence.casting
        sequence_blast = self._layout.get_product_of_type(MayaBlastProduct)
        blast_jobs = []

        shots = dict((shot.name(), shot) for shot in self._layout.get_sequence_shots())
        shots_names = self.split_only_shots.get()
        if shots_names:
            shots = [shots[name] for name in shots_names]

        # GET SEQ MONTAGE INFO
        nb_steps = len(shots)*2 + 1
        worker.set_progress(1, nb_steps, 'Split Layout.')
        shots_start_frame = self._layout.get_settings().global_settings.shots_start_frame.get()
        original_first, original_last = sequence.montage.get_scene_range()
        sequence_name = sequence.name()

        if not self.split_only_blasts.get():
            utils.open_scene(layout_scene)

            # Get all objects relatives to sequence/shot (e.g. sounds and cameras)
            sequence_elements = []  # TODO: LAYOUT CAMERA
            for object in cmds.ls(["*", "*::*"]):
                object_l = object.lower()
                if sequence_name in object_l:
                    sequence_elements.append(object)

            # Delete seq manager and Trash objects
            if not cmds.sequenceManager(listShots=True):
                raise ValueError('The Maya Layout Product has not been generated correctly. '
                                 'Check the outputs of the Layout Sequence')
            for shot in cmds.sequenceManager(listShots=True):
                cmds.lockNode(shot, l=False)
                cmds.delete(shot)

            for object in cmds.ls("TRASH"):
                cmds.lockNode(object, l=False)
                cmds.delete(object)

            utils.repath_all_with_smart_paths()

        for i, shot in enumerate(shots):
            destination_task = shot.get_task_of_type(self.destination.get_task_type(), create=True)

            work = destination_task.default_work()
            destination_task.inputs.add_input_from_product(product)
            first, last = shot.montage.get_range()

            # we start frames from 1 so we have to substract 1 to the actual range in layout
            # e.g. shot range = 1 -> 52, this shot in the layout is at range [1001 + 1 - 1, 1001 + 52 - 1]
            first, last = first + original_first - 1, last + original_first - 1

            layout_casting_namespaces = set()
            for ref in cmds.ls(rf=True):
                try:
                    layout_casting_namespaces.add(cmds.referenceQuery(ref, namespace=True).replace(':', ''))
                except Exception as e:
                    print(e)
            worker.message("Namespaces in layout: {}".format(layout_casting_namespaces))
            if not self.split_only_blasts.get():
                shot_name = shot.name().lower()
                anim_casting = dict((item.namespace.get(), item) for item in shot.casting.mapped_items())

                references = dict()
                for namespace in layout_casting_namespaces:
                    references[namespace] = namespace in anim_casting or shot_name in namespace.lower()

                worker.set_progress((i*2) + 1, nb_steps, 'Split to %s' % shot.name())
                work.file.add_to_versioning()

                # Keep only elements of this shot  # TODO: LAYOUT CAMERA
                to_delete = []
                for object in sequence_elements:
                    object_l = object.lower()
                    if shot_name not in object_l:
                        to_delete.append(object)

                shot.load_shot_sounds_in_maya()
                rigging_anim.split_layout(
                    layout_scene, work.file.path(), shots_start_frame, first, last,
                    references, original_first, original_last,
                    to_delete=to_delete, split_visitor=work.synchronize_casting_from_scene, messager=worker.message
                )

                worker.message("Publish %s" % work.file.path())
                work.file.do_publish('Split %s' % layout_scene, False)

            if sequence_blast and os.path.exists(sequence_blast.get_direct_read_path()):
                worker.set_progress((i * 2) + 1.5, nb_steps, 'Copying Blast')
                self.split_blast(worker, sequence_blast, shot)

            if blast_jobs:
                sleep_time = 5*math.log(last-first)
                worker.message("Waiting for previous blast: %s" % sleep_time)
                blast_jobs[-1].wait(sleep_time)

            if not self.skip_confo_blasts.get():
                shot_blast = destination_task.get_product_of_type(MayaBlastProduct, create=True)
                worker.set_progress((i*2) + 2, nb_steps, 'Blast %s' % shot_blast.folder.path())
                job = shot_blast.generate(force=True, do_publish=True, do_validate=True,
                                    publish_message="Auto Blast from Split")
                blast_jobs.append(job)

        for job in blast_jobs:
            worker.message("Waiting for blast %s" % job.oid())
            job.wait()

        try:
            confo = self._sequence.get_task("Confo_Layout")
        except flow.MappedNameError:
            pass
        else:
            confo.bab.build()
            confo.bab.send_to_prod_tracker(True)


class SplitJobs(SingleRunningJobs):

    ALLOW_MULTIPLE_RUNNING = True

    @classmethod
    def mapped_type(cls):
        return SplitJob


class ShotsChoiceValue(SmksMultiChoice):
    _layout = flow.Parent(3)

    def unfiltered_choices(self):
        return [shot.name() for shot in self._layout.get_sequence_shots()]


class SubmitSplitAction(RunJobAction):
    _layout = flow.Parent(2)

    destination = flow.Param([], DestinationChoiceValue)
    shots = flow.Param([], ShotsChoiceValue).ui(default_height=200)
    only_blasts = flow.BoolParam()
    skip_confo_blasts = flow.BoolParam()

    CANCEL, OK, SPLIT_ALL = 'Cancel', 'Split Magueule', 'SPLIT ALL'

    def __init__(self, parent, name):
        super(SubmitSplitAction, self).__init__(parent, name)
        if self.shots.get() is None:
            self.shots.set(self.shots.choices())

    def get_buttons(self):
        return [self.CANCEL, self.OK, self.SPLIT_ALL]

    def _configure_job(self, job, button):
        job.destination.set(self.destination.get())
        job.split_only_blasts.set(self.only_blasts.get())
        job.skip_confo_blasts.set(self.skip_confo_blasts.get())

        if button == self.OK:
            job.split_only_shots.set(self.shots.get())
        elif button == self.SPLIT_ALL:
            job.split_only_shots.set(self.shots.choices())


class SplitGroup(SmksObject):
    _sequence = flow.Parent()
    ICON = 'job'

    bake_task = flow.Parent()

    submit = flow.Child(SubmitSplitAction)
    jobs = flow.Child(SplitJobs).ui(sort_by="Date", sort_order="desc", expanded=True)


class ShotsChoiceValueMirror(ShotsChoiceValue):
    _layout = flow.Parent(2)


class SplitMirror(ActionMirror):
    ICON = 'sitemap'

    destination = flow.Param([], DestinationChoiceValue)
    _layout = flow.Parent()
    shots = flow.Param([], ShotsChoiceValueMirror).ui(default_height=200)
    only_blasts = flow.BoolParam()
    skip_confo_blasts = flow.BoolParam()

    def __init__(self, parent, name):
        super(SplitMirror, self).__init__(parent, name)
        self.set_mirrored_action(self._layout.split_group.submit)

    def _fill_ui(self, ui):
        pass

    def run(self, button):
        self._mirrored.shots.set(self.shots.get())
        self._mirrored.only_blasts.set(self.only_blasts.get())
        self._mirrored.skip_confo_blasts.set(self.skip_confo_blasts.get())
        return super(SplitMirror, self).run(button)