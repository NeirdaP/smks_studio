import os

from smks_studio.utils.python import load_source_as_module

Composition = None  # https://documents.blackmagicdesign.com/UserManuals/Fusion8_Scripting_Guide.pdf
Resolve = None  # https://resolvedevdoc.readthedocs.io/en/latest/UI_intro.html
Fusion = None  # https://documents.blackmagicdesign.com/UserManuals/Fusion8_Scripting_Guide.pdf


media_pool_mapping = dict()


class MediaPoolClip(object):

    def __init__(self, resolve_clip_item, parent=None):
        self.resolve_object = resolve_clip_item
        self.parent = parent


class MediaPoolFolder(object):

    def __init__(self, resolve_folder_item, parent=None):
        self.resolve_object = resolve_folder_item
        self.folder_items = dict()  # type: dict[str, MediaPoolFolder]
        self.clip_items = dict()  # type: dict[str, MediaPoolClip]
        self.parent = parent

    def compute_items(self):
        for folder in self.resolve_object.GetSubFolderList():
            self.folder_items[folder.GetName()] = MediaPoolFolder(folder, self)
        for clip in self.resolve_object.GetClipList():
            self.clip_items[clip.GetName()] = MediaPoolClip(clip, self)

    def make_dirs(self, media_pool, path):
        if not self.folder_items:
            self.compute_items()

        if path.startswith('./'):
            path = path[2:]

        split_path = path.split('/', 1)
        try:
            sub_folder = self.folder_items[split_path[0]]
        except KeyError:
            sub_folder = media_pool.AddSubFolder(self.resolve_object, split_path[0])
            sub_folder = MediaPoolFolder(sub_folder, self)
            self.folder_items[split_path[0]] = sub_folder
        if len(split_path) > 1:
            return sub_folder.make_dirs(media_pool, split_path[1])
        return sub_folder

    def get_folder_item(self, path):
        if not self.folder_items:
            self.compute_items()

        if path.startswith('./'):
            path = path[2:]

        split_path = path.split('/', 1)
        try:
            sub_folder = self.folder_items[split_path[0]]
        except KeyError:
            raise ValueError("Cannot find {} !".format(path))
        if len(split_path) > 1:
            return sub_folder.get_folder_item(split_path[1])
        return sub_folder

    def is_dir(self, path):
        try:
            self.get_folder_item(path)
        except ValueError:
            return False
        return True


def install_resolve_api():
    """
    function provided by DaVinci Resolve
    It installs Resolve Script API
    """
    from .paths import find_resolve_data_directory

    try:
        import DaVinciResolveScript as bmd
    except ImportError:
        pass
    else:
        return bmd

    module_path = find_resolve_data_directory(os.path.join("Support", "Developer", "Scripting", "Modules"))
    resolve_script = os.path.join(module_path, "DaVinciResolveScript.py")

    # check if the default path has it...
    load_source_as_module(resolve_script, "DaVinciResolveScript")
    import DaVinciResolveScript as bmd
    return bmd


def get_resolve_object():
    global Resolve
    if not Resolve:
        Resolve = install_resolve_api()
        Resolve = Resolve.scriptapp('Resolve')
    return Resolve


def get_fusion_object():
    global Fusion
    if not Fusion:
        Fusion = install_resolve_api().scriptapp('Fusion')
    return Fusion


def get_composition_object():
    global Composition
    if not Composition:
        fusion = get_fusion_object()
        resolve = get_resolve_object()
        current_page = resolve.GetCurrentPage()
        resolve.OpenPage("fusion")
        resolve.OpenPage(current_page)
        Composition = fusion.GetCurrentComp()
    return Composition


def get_help(resolve_element):
    global Fusion
    if not Fusion:
        Fusion = install_resolve_api().scriptapp('Fusion')
    return Fusion.GetHelp(resolve_element.ClassName)


def make_dirs(project, folder_path):
    global media_pool_mapping
    if folder_path.startswith('/'):
        folder_path = folder_path[1:]
    media_pool = project.GetMediaPool()
    try:
        project_folder = media_pool_mapping[project.GetName()]
    except KeyError:
        project_folder = MediaPoolFolder(media_pool.GetRootFolder())
        media_pool_mapping[project.GetName()] = project_folder
    return project_folder.make_dirs(media_pool, folder_path)


def is_dir(project, item_path):
    global media_pool_mapping
    if item_path.startswith('/'):
        item_path = item_path[1:]
    try:
        project_folder = media_pool_mapping[project.GetName()]
    except KeyError:
        project_folder = MediaPoolFolder(project.GetMediaPool().GetRootFolder())
        media_pool_mapping[project.GetName()] = project_folder
    return project_folder.is_dir(item_path)


def get_items_of_timeline_track(timeline, track_name):
    track_name = track_name.lower()
    for track_id in range(1, timeline.GetTrackCount("video")+1):
        if timeline.GetTrackName("video", track_id).lower() == track_name:
            return timeline.GetItemListInTrack("video", track_id)
    raise ValueError("The track {} does not exist".format(track_name))


def set_current_folder(project, folder_path, media_pool=None):
    global media_pool_mapping

    if not media_pool:
        media_pool = project.GetMediaPool()

    if folder_path.startswith('/'):
        folder_path = folder_path[1:]
    try:
        project_folder = media_pool_mapping[project.GetName()]
    except KeyError:
        project_folder = MediaPoolFolder(project.GetMediaPool().GetRootFolder())
        media_pool_mapping[project.GetName()] = project_folder
    folder = project_folder.get_folder_item(folder_path)
    media_pool.SetCurrentFolder(folder.resolve_object)
    return folder.resolve_object
