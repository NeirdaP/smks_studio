
import os

import smks_studio.flow.common.dcc_scripts.houdini.playblast.playblast_manager
from kabaret import flow

from smks_studio.flow.burrow.products.houdini import HoudiniProduct
from smks_studio.flow.common.file.blast import BlastPlayAction, PublishBlastAction
from smks_studio.flow.common.file.versioning import Versionable
from smks_studio.flow.common.file.reviewable import ReviewableFolder
from smks_studio.flow.common.file.video import Video
from smks_studio.flow.burrow.products.images import SendShotToProdTracker


class HoudiniFxBlastProduct(HoudiniProduct):
    FAMILY = "Blast"

    ICON = 'sequence'

    _shot = flow.Parent(4)
    _task = flow.Parent(2)

    play = flow.Child(BlastPlayAction)
    _publish_blast = flow.Child(PublishBlastAction)
    send_to_prod_tracker = flow.Child(SendShotToProdTracker)

    movie = flow.Child(Video)

    with flow.group("settings"):
        auto_send_to_prod_tracker = flow.BoolParam(True)

    def __init__(self, parent, name):
        super(HoudiniFxBlastProduct, self).__init__(parent, name)
        self.folder = self.file

    def _injection_provider(self, slot_name, default_type):
        if default_type is Versionable:
            return ReviewableFolder
        return super(HoudiniFxBlastProduct, self)._injection_provider(slot_name, default_type)

    def get_shot(self):
        return self._shot

    def get_scene(self):
        work = self.main_source.get() or self._task.default_work()
        return work.file

    def update_products(self):
        self.folder.update_products_list()
        try:
            self.get_shot().sequence.update_bab()
        except AttributeError:
            pass

    def update_from_source(self, source, wait_timeout=0):
        return

    def _blast(self, job, worker, camera, sounds, blast_path, scene_path, start, end, width, height):
        from smks_studio.flow.common.dcc_scripts.playblast import playblast_manager
        manager = smks_studio.flow.common.dcc_scripts.houdini.playblast.playblast_manager.HoudiniBlastManager(None, None, None, None,
                                                                                                              camera, blast_path, scene_path)

        display_types = ('NURBSSurfaces', 'PolyMeshes', 'HUD')
        display_options = [('AmbiantOcclusionDisplayOption', True), ('MotionBlurDisplayOption', False),
                                 ('DepthOfFieldDisplayOption', False), ('AntiAliasingDisplayOption', False)]
        hud_options = {'blockSize': u'small', 'text_color': (0.6, 0.6, 0.6), 'text_background': None,
                             'labelFontSize': u'large'}
        return manager.blast(type=playblast_manager.SEQ, camera=camera, sounds=sounds, start=start, end=end,
                             width=width, height=height, scale=1, bg_color=None, supa_distord_compatible=False,
                             display_types=display_types, display_options=display_options, hud_options=hud_options)

    def build(self, job, worker):
        import tempfile
        import shutil
        import glob

        from smks_studio.utils.file import get_frame_id

        from smks_studio.flow.common.dcc_scripts.houdini import utils as houdini_utils

        source = self.main_source.get() or self.get_scene()

        STEPS = 4

        worker.set_progress(0, STEPS, 'Initializing Scene.')

        source_path = source.get_direct_read_path()

        if source:
            houdini_utils.open_file(source_path, worker.message)
        else:
            houdini_utils.new_scene()

        blast_folder = self.folder
        # Publish the scene with the auto versions
        try:
            fx_scene = source.get_work_file()
        except AttributeError:
            fx_scene = source

        worker.set_progress(2, STEPS, 'Processing Scene.')

        first, last = self._shot.montage.get_scene_range()

        local_path = os.path.join(tempfile.mkdtemp(), os.path.basename(fx_scene.path()).split('.', 1)[0])
        os.makedirs(local_path)
        worker.message("Blast into {}".format(local_path))
        worker.message("\tRange: {} {}".format(first, last))
        self._blast(job, worker, None, None, local_path, source.get_direct_read_path(), first-2, first+5, 1920*0.5, 1080*0.5)
        blast = self._blast(job, worker, None, None, local_path, source.get_direct_read_path(), first-5, last, 1920, 1080)
        blast.start = first
        blast.end = last

        worker.message("Blast path: {}".format(blast.path))

        # Create Folder in server + version it
        vs_system = self.root().project().versioning_system()
        next_version = blast_folder.compute_new_version(default_prefix="B")

        worker.message('Creating folder version' + next_version + ':' + blast_folder.dirname.get())
        blast_folder.add_to_versioning()
        blast_folder.create_new_version(next_version, False)
        dst = blast_folder.get_version_path(next_version, in_repo=True)
        vs_system.add_version_to_version(fx_scene, next_version, "HEAD")

        # check all files to send to server
        src_path = blast.seq_path()
        src_pattern = blast.seq_pattern()
        meta_file = blast.meta_file

        sounds_files = blast.sounds_files or []
        if sounds_files:
            sounds_files = [file for file in sounds_files if os.path.isfile(file)]

        worker.message('Listing Blast files to copy:')
        worker.message(src_path)
        worker.message(src_pattern)
        if meta_file:
            worker.message(meta_file)
            if sounds_files:
                worker.message(sounds_files)

        # COPY
        to_copy = []
        for file in glob.glob1(src_path, src_pattern):
            try:
                frame_id = get_frame_id(file)
            except ValueError:
                frame_id = 0
            if first <= frame_id <= last:
                to_copy.append(os.path.join(src_path, file))
        to_copy += sounds_files

        for copy_file in to_copy:
            worker.message('Copying %s -> %s' % (copy_file, dst))
            shutil.copy(copy_file, dst)
        if meta_file:
            worker.message('Copying %s -> %s' % (meta_file, dst))
            shutil.copy(meta_file, dst)

        # PUBLISH
        if job.do_publish.get():
            worker.message("Publishing Blast")
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product"
            if blast_folder.can_publish()[0]:
                blast_folder.do_publish(message, also_validate=True)
            else:
                blast_folder.do_validate_last_version()
            blast_folder.touch()
        try:
            update_prod_tracker = job.update_prod_tracker.get()
        except AttributeError:
            update_prod_tracker = True

        if update_prod_tracker:
            self._task.add_comment("Auto Blast {}".format(next_version))

    def get_task(self):
        return self._task
