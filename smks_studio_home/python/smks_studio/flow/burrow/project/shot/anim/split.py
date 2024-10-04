# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os

from kabaret import flow
from smks_kabaret.flow import SmksObject, SmksAction

from smks_kabaret.values.choices import SmksMultiChoice
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction
from smks_studio.flow.burrow.products.maya.blast import MayaAnimBlastProduct
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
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

    def get_environment_namespace(self):
        return "Maya", self._layout.get_environment_namespace()

    def split_blast(self, worker, sequence_blast, shot, task_type=None):
        from .layout import LayoutTask
        from smks_studio.flow.common.action.video import ConvertVideo

        if not task_type:
            task_type = LayoutTask
        shot_task = shot.get_task_of_type(task_type, create=True)

        shot_blast = shot_task.get_product_of_type(MayaAnimBlastProduct, create=True)
        worker.message("Split blast to %s" % shot_blast.folder.path())
        original_first, original_last = self._layout.get_shot().montage.get_scene_range()
        first, last = shot.montage.get_range()
        fps = self._sequence.get_settings().image.frame_rate.get()

        if os.path.isfile(sequence_blast.movie.get_direct_read_path()):
            worker.message("Splitting video for %s [%s -> %s]" % (shot_blast.movie.path(), first, last))
            ConvertVideo.convert(sequence_blast.movie.get_direct_read_path(), shot_blast.movie.path(), "mp4",
                                 range=(first, last), frame_rate=fps)

        first, last = first + original_first - 1, last + original_first - 1
        blast_folder = shot_blast.folder

        blast_folder.add_to_versioning()
        blast_version = sequence_blast.folder.get_valid_versions()[0]
        blast_folder.create_new_version(blast_version, False, message="Split from Layout")
        dst = blast_folder.get_version_path(blast_version, in_repo=True)
        worker.message("Send %s to %s" % (sequence_blast.folder.path(), dst))
        sequence_blast.folder.copy_to(dst, first, last)
        blast_folder.do_validate_last_version()

        worker.message("Send %s to prod tracker" % sequence_blast.name())
        shot_blast.send_to_prod_tracker.anim_type.set(shot_blast.send_to_prod_tracker.anim_type.choices()[0])
        shot_blast.send_to_prod_tracker.run(shot_blast.send_to_prod_tracker.OK)

    def delete_unrelated_objects(self, shot_name, worker):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils

        to_keep = set(utils.list_set_content(shot_name) + utils.list_set_content(self._sequence.name()))

        print(to_keep)
        to_delete = [obj for obj in cmds.ls("::*", l=True, leaf=True) if obj not in to_keep]
        worker.message("Deleting other shots objects ({} objects)".format(len(to_delete)))
        print(to_delete)

        if to_delete:
            cmds.delete(to_delete)
            utils.clean_unsed_transforms()

    def run_job(self, worker):
        import maya.cmds as cmds
        import math
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import rigging_anim

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(0, 1, "Split Layout.")

        # INIT
        product = self._layout.default_product()
        work = self._layout.default_work()
        if not product or product.file.modification_date() < work.file.modification_date():
            product = work
        layout_scene = product.get_direct_read_path()

        sequence = self._layout.get_shot()
        sequence_blast = self._layout.get_product_of_type(MayaAnimBlastProduct)
        blast_jobs = []

        # get the list of shots according to the user selection
        shots_names = set(self.split_only_shots.get())
        if shots_names:
            shots = [
                shot for shot in self._layout.get_sequence_shots()
                if shot.name() in shots_names
            ]
        else:
            shots = self._layout.get_sequence_shots()

        # GET SEQ MONTAGE INFO
        nb_steps = len(shots)*2 + 1
        worker.set_progress(1, nb_steps, "Split Layout.")
        shots_start_frame = self._layout.get_settings().global_settings.shots_start_frame.get()
        original_first, original_last = sequence.montage.get_scene_range()
        sequence_name = sequence.name()

        utils.open_scene(layout_scene, loadNoReferences=True, messager=worker.message)

        # clean the sequence manager
        for shot in (cmds.sequenceManager(listShots=True) or []):
            cmds.lockNode(shot, l=False)
            cmds.delete(shot)

        # clean all objects under the TRASH transform group
        trash_objects = cmds.ls("TRASH")
        worker.message("Deleting TRASH with {} objects".format(len(trash_objects)))
        for object in trash_objects:
            cmds.lockNode(object, l=False)
            cmds.delete(object)

        # fetch all references of the scene
        reference_namespaces = set()
        for ref in cmds.ls(rf=True):
            print(ref)
            try:
                reference_namespaces.add(cmds.referenceQuery(ref, namespace=True).replace(':', ''))
            except Exception as e:  # seems opening without references block getting namespaces
                reference_namespaces.add(ref[:-2])
        worker.message("Namespaces in layout: {}".format(reference_namespaces))

        original_last = max(original_last, shots[-1].montage.get_range()[1])
        task_type = self.destination.get_task_type()
        previous_shot = None
        layout_inputs = self._layout.inputs.mapped_items()

        # Store layout inputs actors to retrieve them when making shots anim inputs
        layout_inputs_actors = {}
        for layout_input in layout_inputs:
            if not isinstance(layout_input, AssetActorInput):
                continue
            layout_inputs_actors[layout_input.name()] = layout_input.actor.get()

        # start split
        for i, shot in enumerate(shots):
            current_state = 'Split to {}'.format(shot.name())
            worker.set_progress((i*2) + 1, nb_steps, current_state)

            def messager(message):
                worker.set_progress((i * 2) + 1, nb_steps, '{}:\n{}'.format(current_state, message))

            # get the task which will receive the split (ConfoLayout or Animation)
            destination_task = shot.get_task_of_type(task_type, create=True)

            # connect shots to prod tracker
            if sequence.is_connected_to_prod_tracker():
                try:
                    shot.connect_to_prod_tracker()
                except Exception:
                    import traceback
                    self.logger.debug(traceback.format_exc())
                    self.logger.warning("Cannot update shot {} in kitsu".format(shot.name()))

            work = destination_task.default_work()
            destination_task.inputs.add_input_from_product(product)
            first, last = shot.montage.get_range()

            # we start frames from 1 so we have to substract 1 to the actual range in layout
            # e.g. shot range = 1 -> 52, this shot in the layout is at range
            # [1001 + 1 - 1, 1001 + 52 - 1]
            first, last = first + original_first - 1, last + original_first - 1

            shot_name = shot.name()
            shot_casting = dict((item.namespace.get(), item) for item in shot.casting.mapped_items())

            # saying if reference namespace should be kept or not
            # shot_reference["CM_P020"] = false --> should remove reference with namespace CM_P020
            shot_references = dict()  # type: dict[str, bool]

            worker.message("Casting of {}: {}".format(shot_name, shot_casting.keys()))
            for namespace in reference_namespaces:
                if not namespace[0:-1].endswith('_id'):
                    shot_references[namespace] = namespace + '_id1' in shot_casting
                    continue

                # Get the sequence camera if unique camera option activated otherwise get the shot camera
                shot_references[namespace] = namespace in shot_casting or\
                                             shot_name in namespace or \
                                             sequence_name in namespace

            # shot.load_shot_sounds_in_maya() Disabled until prod need sound, maybe it will need some refacto

            # get the objects who are referenced in the selection set with the shot name or the sequence name
            to_keep = list(set(utils.list_set_content(shot_name) + utils.list_set_content(sequence_name)))
            print(shot_name, sequence_name, to_keep)
            for ref_to_keep in cmds.ls(to_keep, type="reference"):
                try:
                    namespace = cmds.referenceQuery(ref_to_keep, namespace=True).replace(':', '')
                except Exception as e:  # seems opening without references block getting namespaces
                    namespace = ref_to_keep[:-2]
                shot_references[namespace] = True

            preroll = shot.montage.get_preroll() or sequence.montage.get_preroll()
            if preroll and previous_shot:
                preroll = min(preroll, previous_shot.montage.nb_frames.get())

            work.file.add_to_versioning()
            rigging_anim.split_layout(
                layout_scene, work.file.path(), shots_start_frame, first, last,
                shot_references, original_first, original_last,
                to_keep=to_keep,
                preroll=preroll,
                messager=messager
            )

            destination_task.inputs.update_from_casting()

            # Match actors types with layout inputs
            for anim_input in destination_task.inputs.mapped_items():
                if not isinstance(anim_input, AssetActorInput):
                    continue

                actor = layout_inputs_actors.get(anim_input.name())
                if actor:
                    anim_input.actor.set(actor)

            worker.message("Publish %s" % work.file.path())
            work.file.do_publish('Split %s' % layout_scene, False)
            previous_shot = shot

            if sequence_blast and os.path.exists(sequence_blast.get_direct_read_path()):
                worker.set_progress((i * 2) + 1.5, nb_steps, 'Copying Blast')
                try:
                    self.split_blast(worker, sequence_blast, shot, task_type=task_type)
                except Exception as e:
                    worker.warning("Cannot copy blast of {}: {}".format(shot.name(), e))

            if blast_jobs:
                sleep_time = 5*math.log(last-first)
                worker.message("Waiting for previous blast: %s" % sleep_time)
                blast_jobs[-1].wait(sleep_time)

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

    CANCEL, OK, SPLIT_ALL = 'Cancel', 'Split Magueule', 'SPLIT ALL'

    def __init__(self, parent, name):
        super(SubmitSplitAction, self).__init__(parent, name)
        if self.shots.get() is None:
            self.shots.set(self.shots.choices())

    def get_buttons(self):
        return [self.CANCEL, self.OK, self.SPLIT_ALL]

    def _configure_job(self, job, button):
        job.destination.set(self.destination.get())

        if button == self.OK:
            job.split_only_shots.set(self.shots.get())
        elif button == self.SPLIT_ALL:
            job.split_only_shots.set(self.shots.choices())


class SplitGroup(SmksObject):
    _parent = flow.Parent()
    ICON = 'job'

    bake_task = flow.Parent()

    submit = flow.Child(SubmitSplitAction)
    jobs = flow.Child(SplitJobs).ui(sort_by="Date", sort_order="desc", expanded=True)

    def get_task(self):
        return self._parent


class ShotsChoiceValueMirror(ShotsChoiceValue):
    _layout = flow.Parent(2)


class SplitMirror(ActionMirror):
    ICON = 'sitemap'

    destination = flow.Param([], DestinationChoiceValue)
    _layout = flow.Parent()
    shots = flow.Param([], ShotsChoiceValueMirror).ui(default_height=200)

    def __init__(self, parent, name):
        super(SplitMirror, self).__init__(parent, name)
        self.set_mirrored_action(self._layout.split_group.submit)

    def _fill_ui(self, ui):
        pass

    def run(self, button):
        self._mirrored.shots.set(self.shots.get())
        return super(SplitMirror, self).run(button)
