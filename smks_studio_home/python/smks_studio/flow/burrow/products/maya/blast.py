# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from kabaret import flow

from smks_studio.flow.common.file.blast import BlastPlayAction, PublishBlastAction

from ..images import SendToProdTracker
from . import MakeMayaProductJob, MayaProduct


class MayaBlastProduct(MayaProduct):
    FAMILY = "Blast"

    ICON = 'sequence'

    _shot = flow.Parent(5)

    play = flow.Child(BlastPlayAction)
    _publish_blast = flow.Child(PublishBlastAction)
    send_to_prod_tracker = flow.Child(SendToProdTracker)

    def __init__(self, parent, name):
        super(MayaBlastProduct, self).__init__(parent, name)
        self.folder = self.file

    def get_shot(self):
        return self._shot

    def get_scene(self):
        return self.main_source.get().file

    def update_products(self):
        self.folder.update_products_list()
        try:
            self.get_shot().sequence.update_bab()
        except AttributeError:
            pass

    def _injection_provider(self, slot_name, default_type):
        from smks_studio.flow.common.file.versioning import Versionable
        from smks_studio.flow.common.file.reviewable import ReviewableFolder

        if default_type is Versionable:
            return ReviewableFolder
        return super(MayaBlastProduct, self)._injection_provider(slot_name, default_type)

    def _blast(self, job, worker):
        pass

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_assets_module

        super(MayaBlastProduct, self).build(job, worker)

        source = self.main_source.get()
        product_file = self.file.path()

        STEPS = 4

        worker.set_progress(0, STEPS, 'Initializing Scene.')
        if source:
            maya_assets_module.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)
        else:
            maya_assets_module.open_new_scene(product_file, self.get_maya_settings(), worker.message)

        blast_folder = self._blast.folder

        log_info = ['%r=%r' % (key, value) for key, value in blast_info.items()]
        log.debug("Publishing blast:\n\t-" + '\n\t-'.join(log_info))

        # Publish the scene with the auto versions
        anim_scene = self._blast.get_scene()

        vs_system = self.root().project().versioning_system()
        locker, is_you = vs_system.get_locker(anim_scene)
        next_version = blast_folder.compute_new_version(default_prefix='B')
        if locker:
            try:
                anim_scene.do_publish(publish_message, validate)
            except Exception as e:
                raise Exception('ERROR WHILE PUBLISHING ANIM SCENE WITH BLAST: %r' % e)
        log.debug('Creating folder version' + next_version + ':' + blast_folder.dirname.get())

        blast_folder.add_to_versioning()
        blast_folder.create_new_version(next_version, True)
        vs_system.add_version_to_version(anim_scene, next_version, "HEAD")

        worker.set_progress(2, STEPS, 'Processing Scene.')
        self._blast(job, worker)

        worker.set_progress(3, STEPS, 'Publishing Scene.')
        if job.do_publish.get():
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product"
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()

    def get_maya_settings(self):
        return self._task.get_settings().maya.as_dict()

    def on_validate(self, rvs_file):
        import threading
        import time

        self.send_to_prod_tracker.run('')
        time.sleep(2)
        threading.Thread(target=self.update_products).start()
        time.sleep(2)
        super(MayaBlastProduct, self).on_validate(rvs_file)
