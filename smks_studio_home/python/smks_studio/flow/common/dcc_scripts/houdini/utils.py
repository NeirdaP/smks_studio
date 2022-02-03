import logging
import os



try:
    import hou
except ImportError as e:
    logging.getLogger("kabaret.smks_studio.houdini").error(
        "Cannot import hou ! You should use this module in Houdini")
    hou = None


def save_file(file_path, save_to_recent_files=False):
    """
    Saves the Houdini scene tp the given path
    :param file_path: str, Location where to save the path
    :param save_to_recent_files: bool, if set to True, will add the file to the open recent menu in Houdini
    """
    import hou

    hou.hipFile.save(file_path, save_to_recent_files)


def import_alembic(alembic_path, geo_node=None):
    """
    Imports given alembic in Houdini, ignored if it's not an alembic
    :param alembic_path: str, alembic path
    :param geo_node: hou.ObjNode, geo node that will contain the alembic
    :return: hou.SopNode, created alembic node
    """

    logger = logging.getLogger("kabaret.smks_studio.houdini")
    if not alembic_path.endswith(".abc"):
        logger.warning("{} is not an alembic, skipping alembic import".format(alembic_path))
        return

    file_name = os.path.splitext(os.path.basename(alembic_path))[0]
    if not geo_node:
        geo_node = create_geo_node(file_name)

    abc_node = geo_node.createNode("alembic", file_name)
    abc_node.parm("fileName").set(alembic_path)

    return abc_node


def import_fbx(fbx_path, name=None):
    """
    Imports given alembic in Houdini
    :param fbx_path: str, path of the fbx to import in Houdini
    :param name: str, name of the created node
    :return: hou.ObjNode, created object node
    """
    import hou
    logger = logging.getLogger("kabaret.smks_studio.houdini")
    if not fbx_path.endswith(".fbx"):
        logger.warning("{} is not an fbx, skipping fbx import".format(fbx_path))
        return

    fbx_node = hou.hipFile.importFBX(fbx_path)[0]
    if not fbx_node:
        logger.warning("fbx {} is empty, skipping fbx import".format(fbx_path))
        return
    if name:
        fbx_node.setName(name)
    # arrange nodes so they are not all on top of each other
    fbx_node.layoutChildren()

    return fbx_node


def import_fbxs(fbxs_paths, worker=None, start_step=0, total_steps=None):
    """
    Imports given fbxs paths list in Houdini
    :param fbxs_paths: list(str), paths of fbxs to import in Houdini
    :param worker: WorkerSession
    :param start_step: int, start step for worker's progress bar
    :param total_steps: int, total steps for worker's progress bar
    :return: list(hou.SopNode), list of created fbx nodes
    """

    if not total_steps:
        total_steps = len(fbxs_paths)
    fbx_nodes = []
    for i, path in enumerate(fbxs_paths):
        if worker:
            worker.set_progress(start_step + i, total_steps, "Importing {}".format(os.path.basename(path)))
        name = os.path.splitext(os.path.basename(path))[0]
        fbx_node = import_fbx(path, name)
        fbx_nodes.append(fbx_node)

    return fbx_nodes


def import_alembics(alembics_paths, worker=None, start_step=0, total_steps=None):
    """
    Imports alembicsin houdini, if given path is not an alembic, skips it
    :param alembics_paths: list, alembics paths
    :param worker: WorkerSession
    :param start_step: int, start step for worker's progress bar
    :param  total_steps: int, total steps for worker's progress bar
    :return: list(hou.SopNode), list of created alembic nodes
    """
    geo_node = create_geo_node("Imported_alembics")
    alembic_nodes = []

    if not total_steps:
        total_steps = len(alembics_paths)

    for i, path in enumerate(alembics_paths):

        if worker:

            worker.set_progress(start_step + i, total_steps,
                                "Importing {}".format(os.path.basename(path)))

        alembic_node = import_alembic(path, geo_node)
        alembic_nodes.append(alembic_node)

    # arrange nodes so they are not all on top of each other
    geo_node.layoutChildren()

    return alembic_nodes


def create_geo_node(name):
    """
    Creates a geo node with the given name
    :param name: str, name of the created node
    :return: hou.ObjNode, created geo node
    """
    import hou
    geo_node = hou.node("/obj/").createNode("geo", name)
    geo_node.setColor(hou.Color(0, 0, 0))
    geo_node.setDisplayFlag(True)
    geo_node.setSelectableInViewport(False)
    return geo_node


def import_files(files_paths, worker=None, start_step=0, additional_steps=0):
    """
    Imports the given file list in Houdini
    Supported file types :
    - abc
    - fbx
    :param files_paths: list(str), files paths to import in Houdini
    :param worker: WorkerSession
    :param start_step: int, starting step of worker's progress bar
    :param additional_steps: int, steps to add to worker's progress bar total steps,
    total step is the length of total supported files
    :return: list(hou.SopNode), imported files nodes
    """
    import hou
    logger = logging.getLogger("kabaret.smks_studio.houdini")
    abc_path_list = []
    fbx_path_list = []
    abc_nodes = []
    fbx_nodes = []

    for fp in files_paths:
        ext = os.path.splitext(fp)[-1]

        if ext == ".abc":
            abc_path_list.append(fp)

        elif ext == ".fbx":
            fbx_path_list.append(fp)

        else:
            logger.warning("file type not supported for '{}', skipping".format(fp))

    total_steps = len(abc_path_list) + len(fbx_path_list) + additional_steps
    if abc_path_list:
        abc_nodes = import_alembics(abc_path_list, worker, start_step, total_steps)

    if fbx_path_list:
        fbx_nodes = import_fbxs(fbx_path_list, worker, len(abc_path_list) + start_step, total_steps)

    # arrange geo nodes so they are not on top of each other

    hou.node("/obj").layoutChildren()

    return abc_nodes + fbx_nodes






