from smks_studio.flow.supa_nexus.dpa.file.product import Product
from smks_studio.flow.common.file.json_file import JsonFile
from kabaret import flow


class AssetDescriptionJson(Product):
    """
    This product is a Json which describes an asset content, it provides some predefined
    structures filled by methods you can override. Here is the basic structure of this json
    {
        task: <str: task name>,
        date: <timestamp: scene last modification date>,
        path: <str: scenepath>,
        meshes: <dict: dict of all meshes> (filled by self.get_asset_meshes()),
        materials: <dict: dict of all materials> (filled by self.get_asset_materials()),
        textures: <dict: dict of all textures> (filled by self.get_asset_textures()),
        extra: = <any: extra information> (filled by self.get_extra_description()),
        libraries: <dict: dict of all referenced scene> (filled by self.get_asset_libraries())
    }
    Subclass this class to get a SceneDescription Writer/Reader
    you can read a description wrote by a certain type with another like this:
    my_maya_description_product.read_and_apply(MayaSceneDescription, ...)
    """

    INGEST_PRIORITY = 300
    TYPENAME = 'AssetDescription'
    asset = flow.Parent(4)
    task = flow.Parent(2)

    def __init__(self, parent, name):
        super(AssetDescriptionJson, self).__init__(parent, name)
        self._scene_description = dict()

    @classmethod
    def type_name(cls):
        return "Asset Description Json"

    def _injection_provider(self, slot_name, default_type):
        return JsonFile

    # Note: For now this description will be read-only
    # @classmethod
    # def apply_asset_info(cls, scene_reference_id, asset_dict):
    #     """
    #     apply info from asset_dict for object corresponding to reference_id
    #     """
    #     raise NotImplementedError()

    def get_asset_meshes(self):
        """
        :return: a dict listing all meshes of the scene
        :rtype: dict
        """
        raise NotImplementedError()

    def get_asset_materials(self, meshes):
        """
        :return: a dict listing all materials of the scene
        :rtype: dict
        """
        raise NotImplementedError()

    def get_asset_textures(self, materials):
        """
        :return: a dict listing all materials of the scene
        :rtype: dict
        """
        raise NotImplementedError()

    def get_extra_description(self):
        """
        :return: a dict listing extra info of the scene
        :rtype: dict
        """
        return dict()

    def get_asset_libraries(self):
        """
        :return: a dict listing all libraries of the scene
        :rtype: dict
        """
        raise NotImplementedError()

    def open_scene(self):
        """
        Open the scene to serialize
        """
        raise NotImplementedError()

    def build(self, job, worker):
        import json
        from smks_studio.utils.file import file_modification_date

        super(AssetDescriptionJson, self).build(job, worker)
        source = self.main_source.get()
        product_file = self.file.path()

        self.open_scene()

        sd = dict(
            task=self.task.name(),
            date=file_modification_date(source.get_direct_read_path()),
            path=source.get_direct_read_path(),
            meshes=dict(),
            materials=dict(),
            textures=dict(),
            libraries=dict()
        )

        sd["meshes"] = self.get_asset_meshes()
        sd["materials"] = self.get_asset_materials(sd["meshes"])
        sd["textures"] = self.get_asset_textures(sd["materials"])
        sd["extra"] = self.get_extra_description()
        sd["libraries"] = self.get_asset_libraries()

        with open(product_file, 'w') as json_file:
            json.dump(sd, json_file, indent=4)

        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Json Generation", job.make_prod_ready.get())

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
            raise ValueError('The scene description .json file does not exists.')
        with open(product_file, 'r') as fp:
            self._scene_description = json.load(fp)
        return self._scene_description

    def read_and_apply(self, reader, reference_id, sd_version=None):
        """
        :param AssetDescriptionJson reader: SceneDescription Reader implementing apply functions for a specific DCC
        :param asset_visitor: function called for each asset
        :param dict id_matching: dict of matching ids (id_in_scene_description -> real_id)
        """
        scene_description = self.read_sd(sd_version)
        # reader.apply_asset_info(reference_id, asset)
        raise NotImplementedError("TODO: AssetDescriptionJson is read-only")
