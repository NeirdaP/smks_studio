from smks_studio.flow.supa_nexus.dpa.file.product import Product
from smks_studio.flow.common.file.json_file import JsonFile
from kabaret import flow


class SceneDescriptionJson(Product):
    """
    Subclass this class to get a SceneDescription Writer/Reader
    """

    INGEST_PRIORITY = 300
    FAMILY = 'SceneDescription'
    asset = flow.Parent(4)
    task = flow.Parent(2)

    def __init__(self, parent, name):
        super(SceneDescriptionJson, self).__init__(parent, name)
        self._scene_description = dict()

    @classmethod
    def type_name(cls):
        return "Scene Description Json"

    @classmethod
    def apply_asset_info(cls, sd_reference_id, scene_reference_id, asset_dict):
        """
        apply info from asset_dict for object corresponding to reference_id
        """
        raise NotImplementedError()

    @classmethod
    def apply_scene_info(cls, scene_info):
        """
        apply scene info
        """
        raise NotImplementedError()

    def get_scene_info(self):
        """
        :return: a dict with scene base info without casting
        :rtype: dict
        """
        raise NotImplementedError()

    def get_asset_info(self, reference_id, asset_name):
        """
        :return: a dict listing all assets of the scene
        :rtype: dict
        """
        raise NotImplementedError()

    def _injection_provider(self, slot_name, default_type):
        return JsonFile

    def open_scene(self):
        """
        Open the scene to serialize
        """
        raise NotImplementedError()

    def build(self, job, worker):
        import json
        from smks_studio.utils.file import file_modification_date

        super(SceneDescriptionJson, self).build(job, worker)
        source = self.main_source.get()
        product_file = self.file.path()

        self.open_scene()

        sd = dict(
            task=self.task.name(),
            scene_info=self.get_scene_info(),
            date=file_modification_date(source.get_direct_read_path()),
            path=source.get_direct_read_path(),
            casting=dict()
        )
        for item in self._asset.casting.mapped_items():
            casted = item.casted.get()
            reference_id = item.reference_id.get()
            try :
                sd["casting"][reference_id] = self.get_asset_info(reference_id, casted.name())
            except RuntimeError:
                raise RuntimeError(reference_id + " is invalid in the scene" )
            
            if not sd["casting"][reference_id]:
                worker.warning("Cannot find any object corresponding to %s" % reference_id)

            sd["casting"][reference_id].update({
                'oid': casted.oid(),
                'name': casted.name(),
            })

        with open(product_file, 'w') as json_file:
            json.dump(sd, json_file, indent=4)

        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Json Generation", job.do_validate.get())

    def read_sd(self, version=None):
        """
        :return: scene description from json file
        """
        import json
        if version is None:
            product_file = self.file.get_direct_read_path()
        else:
            product_file = self.file.get_version_path(version=version)
        if not product_file:
            raise ValueError('The scene description .json file does not exist.')
        with open(product_file, 'r') as fp:
            self._scene_description = json.load(fp)
        return self._scene_description

    def read_and_apply(self, reader, sd_version=None, asset_visitor=None, id_matching=None,
                       messager=None):
        """
        TODO: you did shit with that Steeve, why didn't you use classmethod ?? (a message from Firegreen)
        :param SceneDescriptionJson reader: SceneDescription Reader implementing apply functions for a specific DCC
        :param asset_visitor: function called for each asset
        :param dict id_matching: dict of matching ids (id_in_scene_description -> real_id)
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils
        if not id_matching:
            id_matching = dict()

        messager = messager if messager is not None else utils.print_message

        scene_description = self.read_sd(sd_version)
        reader.apply_scene_info(scene_description["scene_info"])
        messager("Apply Scene Description from {} including {} assets".format(
            self.get_direct_read_path(), len(scene_description["casting"])
        ))
        for reference_id, asset in scene_description["casting"].items():
            reader.apply_asset_info(reference_id, id_matching.get(reference_id, reference_id),
                                    asset)
            if asset_visitor and callable(asset_visitor):
                asset_visitor(id_matching.get(reference_id, reference_id), asset)
