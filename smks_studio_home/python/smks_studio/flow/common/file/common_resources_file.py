import kabaret.flow as flow


class InitializeCommonResourceAction(flow.Action):
    """
    Initialize the common resources using the BASE_RESOURCES path from SUPALIB
    common resources are copied from BASE_RESOURCES using a shutil copy, added to versioning, published with the
    'init_version' label and made prod ready.
    """
    ICON = 'build'

    _common_resource_scene = flow.Parent()
    _common_resource = flow.Parent(2)

    DEFAULT_MESSAGE = 'Initialize:'
    CANCEL, OK = 'Cancel', 'Initialize'

    def get_buttons(self):
        scene = self._common_resource_scene
        path = scene.path()
        self.message.set("Initialize %r" % path)
        return [self.CANCEL, self.OK]

    def run(self, button):
        import shutil
        import os

        if button is self.CANCEL:
            return

        scene = self._common_resource_scene
        path = scene.path()
        file_name = os.path.basename(path)

        if not os.path.exists(os.path.dirname(path)):
            os.makedirs(os.path.dirname(path))

        source_file = r"L:\[KABARET_PROJECT_TEMPLATE]\COMMON_RESOURCES\{0}".format(file_name)

        if not os.path.exists(source_file):
            raise RuntimeError(
                "BASE RESOURCE file do not exists : {0}".format(source_file)
            )

        shutil.copyfile(
            source_file,
            r"{0}\{1}".format(os.path.dirname(path), file_name)
        )

        self._common_resource_scene.add_to_versioning()
        self._common_resource_scene.do_publish('init version')
        self._common_resource_scene.make_last_version_prod_ready()
