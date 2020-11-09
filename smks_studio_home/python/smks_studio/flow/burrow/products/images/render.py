# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_kabaret.utils import copy_child

from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.file.file import Versionable, File, Folder

from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.file.render_folder import RenderFolder

from smks_studio.flow.common.action.edit_action import ExploreEditAction
from smks_studio.flow.common.browsing.browser import PDPlayer, DJVPlayer, MrViewer

from smks_studio.flow.supa_nexus.dpa.file.product import FolderProduct


class ExploreRenderLayersAction(ExploreEditAction):

    def _get_edited_path(self, button):
        render_layers = self._file
        path = self._get_longest_existing_dir_path(
            render_layers.path().replace('//', '/')
        )
        return path


class LayerChoice(flow.values.ChoiceValue):
    STRICT_CHOICES = False

    _open_render = flow.Parent()

    def __init__(self, parent, name):
        super(LayerChoice, self).__init__(parent, name)
        self._folders_cache = dict()
        self.set(None)
        self.set_default_value(None)

    def refresh(self):
        self._folders_cache = dict()
        self.set(None)
        self.choices(update=True)

    def choices(self, update=False):
        if not self._folders_cache or update:
            self._folders_cache = dict()
            layer_name = self._open_render.folder.get()

            if not self._open_render.get_layers().has_mapped_name(layer_name):
                return dict()
            layer = self._open_render.get_layers().get_mapped(layer_name)
            self._folders_cache = layer.products(update=update)
            if not self._folders_cache:
                logging.getLogger('kabaret.smks_studio').debug("No available sequence")
                return dict()
            if not self.get():
                self.set_default_value(next(iter(self._folders_cache.keys())))
                for pass_folder in RenderFolder.DEFAULT_PASS:
                    if pass_folder in self._folders_cache:
                        self.set_default_value(pass_folder)
                        break
                self.set(self._default_value)
        return sorted(self._folders_cache.keys())

    def get_folder(self):
        if not self._folders_cache:
            if not self.choices(True):
                raise RuntimeError("Cannot find any folders")
        folder = self._folders_cache[self.get()][1]
        if os.path.isfile(folder):
            folder = os.path.dirname(folder)
        return folder.replace('\\', '/')


class RenderChoice(flow.values.ChoiceValue):
    STRICT_CHOICES = False
    _open_render = flow.Parent()

    def __init__(self, name, parent):
        super(RenderChoice, self).__init__(name, parent)
        self.layers = []
        self.set(None)
        self.set_default_value(None)

    def choices(self, update=False):
        if not self.layers or update:
            self.layers = []
            layers = self._open_render.get_layers()
            renders = layers.mapped_names()
            if renders:
                for render_name in renders:
                    try:
                        layer = layers.get_mapped(render_name)
                    except flow.MappedNameError:
                        layers.update_items()
                    else:
                        products = layer.products(update=update)
                        if products:
                            self.layers.append(layer.name())
        return self.layers


class OpenRenderLayer(PDPlayer):

    _layers = flow.Parent()

    folder = flow.Param("", RenderChoice).watched(True)
    layer = flow.Param("", LayerChoice)

    CANCEL_BTN = 'Cancel'

    def action_brief(self):
        return "Open images sequence with PDPlayer"

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        content = self.folder.choices(update=True)
        if content:
            self.layer.refresh()
            self.layer.touch()
            self.message.set("Choose a folder:")
            return [self.CANCEL_BTN, 'PDPlayer']
        self.message.set("No folder to open :(...")
        return [self.CANCEL_BTN]

    def _get_edited_path(self, button):
        return self.layer.get_folder()

    def get_layers(self):
        return self._layers

    def child_value_changed(self, child_value):
        if child_value is self.folder:
            self.layer.refresh()
            self.layer.touch()
        else:
            super(OpenRenderLayer, self).child_value_changed(child_value)


class RenderFolders(flow.Map, FolderMixin):
    ICON = 'folder'

    _basename = flow.Param('')
    render = flow.Parent()

    explore = flow.Child(ExploreRenderLayersAction)
    open_render = flow.Child(OpenRenderLayer).ui(hidden=True)

    @classmethod
    def mapped_type(cls):
        return RenderFolder

    def __init__(self, parent, name):
        super(RenderFolders, self).__init__(parent, name)
        
    def path_basename(self):
        return self._basename.get() or super(RenderFolders, self).path_basename()

    def mapped_names(self, page_num=0, page_size=None):
        if not self._mapped_names.len():
            self.update_items()
        return super(RenderFolders, self).mapped_names()

    def update_items(self):
        item_names = self._mapped_names.get()

        self._mapped_names.revert_to_default()
        self._mapped_types.set({})

        for name in item_names:
            try:
                self._mng.destroy_child(name)
            except flow.MissingChildError:
                pass

        path = self.path()
        if not os.path.isdir(path):
            return

        prefix = self.mapped_type().get_layer_folder_prefix_for_layers(self)
        folders = [i for i in os.listdir(path) if os.path.isdir(os.path.join(path, i))]
        for f in folders:
            if f.startswith(prefix):
                self.add_folder(f)

    def make_key(self, name):
        return 'F_' + name.replace('.', '').replace('-', '_')

    def add_folder(self, basename, mapped_type=None):
        name = self.make_key(basename)
        folder = self.add(name, mapped_type)
        folder.basename.set(basename)
        return folder

    def get_folder(self, basename, create=False):
        name = self.make_key(basename)
        try:
            return self.get_mapped(name)
        except flow.MappedNameError:
            if create:
                return self.add_folder(basename)
            raise KeyError("There is no folder with name %r" % basename)

    def has_mapped_name(self, name):
        if not name.startswith('F_'):
            name = self.make_key(name)
        return super(RenderFolders, self).has_mapped_name(name)

    def get_mapped(self, name):
        if not name.startswith('F_'):
            name = self.make_key(name)
        return super(RenderFolders, self).get_mapped(name)

    def columns(self):
        return ['Layer Name', 'Validated']

    def rows(self):
        rows = []
        vs_system = self.root().project().versioning_system()
        prefix = self.mapped_type().get_layer_folder_prefix_for_layers(self)
        prefix_len = len(prefix)
        for item in self.mapped_items():
            row = {
                'Layer Name': item.path_basename()[prefix_len:],
                'Validated': not vs_system.is_validated(item) and 'X' or '',
            }
            style = {'icon': item.ICON}
            row['_style'] = style
            self._fill_row_style(style, item, row)
            rows.append((item.oid(), row))
        return rows

    def get_all_layers(self):
        return [self.get_mapped(name) for name in self.mapped_names()]

    def object_from_path(self, path):
        for child in self.mapped_items():
            try:
                result = child.object_from_path(path)
            except (AttributeError, TypeError):
                pass
            else:
                if result:
                    return result
        return None

    def default_product(self, direct_path=False):
        """
        :return: [layer_name, first_frame_path, start, end, oid]
        """
        if self.has_mapped_name('Render_RGB'):
            return self.get_mapped('Render_RGB').default_product(direct_path)
        if self.has_mapped_name('Out'):
            return self.get_mapped('Out').default_product(direct_path)
        return self.mapped_items()[0].default_product(direct_path)

    def products(self, direct_path=False, update=False):
        """
        :return: dict of (layer_name, [layer_name, first_frame_path, start, end, oid])
        """
        products = dict()
        for layer in self.mapped_items():
            for key, product in layer.products(direct_path, update).items():
                products[layer.name() + '.' + key] = product
        return products

    def products_names(self):
        """
        :return: dict of (layer_name, [layer_name, first_frame_path, start, end, oid])
        """
        products = []
        for layer in self.mapped_items():
            for key in layer.products().keys():
                products.append(layer.name() + '.' + key)
        return products


class RenderProduct(FolderProduct):
    FAMILY = 'Rendered'

    update_action = copy_child(FolderProduct.update_action).ui(hidden=True)
    files_list = flow.HashParam().ui(hidden=True)

    def _injection_provider(self, slot_name, default_type):
        if default_type == Versionable:
            return RenderFolders
        return super(FolderProduct, self)._injection_provider(slot_name, default_type)
