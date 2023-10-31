'''
    
    Utility package used to render from python 
    (because smedge does not let me config ure job env and can run python jobs but not nuke job)

    The __main__ execution prepares the env and run Nuke to the script where the Write
    node must have a 'beforeRender' callback that will use the env to configure the path and options
    of the write node.
    pfewww!
     
'''
from __future__ import print_function

import os
import logging
import sys


def check_cache_path(cache_path):
    '''
    Ensure the cache path exists.
    '''
    logger = logging.getLogger('kabaret.organ.nuke')
    if not os.path.exists(cache_path):
        drive, path = os.path.splitdrive(cache_path)
        if os.path.exists(drive):
            try:
                os.makedirs(cache_path)
            except Exception as err:
                logger.warning('CACHE PATH %r cannot be created (error %r)\n'
                                                                'We will be using nuke default...' %
                                                                (cache_path, err))
        else:
            logger.warning('CACHE PATH %r cannot be created (missing drive %r)\n'
                                                            'We will be using nuke default...' %
                                                            (cache_path, drive))

    elif not os.path.isdir(cache_path):
        logger.warning(
            "This path cant be used for nuke cache, it is not a folder"
        )


def set_resolution(write_node, width, height):
    import nuke

    nuke.selectAll()
    nuke.invertSelection()

    if not write_node.inputs():
        raise RuntimeError("Write Node is disconnected")
    input = write_node.input(0)
    if input.Class() == "Reformat":
        reformat = input
    else:
        input.setSelected(True)
        reformat = nuke.createNode("Reformat")
    reformat['type'].setValue("to box")
    reformat['box_width'].setValue(int(width))
    reformat['box_height'].setValue(int(height))
    reformat['box_fixed'].setValue(True)


def print_nuke(*args):
    """
    in write node callback, print() function does not work
    this function write explicitly in stdout
    """
    sys.stdout.write(" ".join(str(a) for a in args) + "\n")


def prepare_write_node(write_node):
    # TODO: SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_SEQUENCE should be obsolete
    import nuke  # @UnresolvedImport
    from .out_config import OutConfig
    from ..utils import set_enum_value

    out_config_name = os.environ.get("SMKS_RENDER_OUT_CONFIG_NAME") or \
                      os.environ.get('SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_CONFIG_NAME')
    print_nuke("Render config name", out_config_name)
    print_nuke('Preparing Write Node', write_node.name())

    out_sequence = os.environ.get("SMKS_RENDER_OUT_PATH_%s" % write_node.name()) or os.environ.get("SMKS_RENDER_OUT_PATH")
    print_nuke("SMKS_RENDER_OUT_PATH_%s" % write_node.name(), out_sequence)
    extension = write_node['file_type'].value()

    if not extension and out_config_name:
        config = OutConfig.get_config(out_config_name)
        config.apply(write_node)
        extension = write_node['file_type'].value()

        if extension is not None:
            extension = extension.strip()

    if out_sequence:
        out_sequence = out_sequence.replace('__MUSTERENV_EQUAL__', '=')
        if out_sequence is None:
            raise Exception(
                "Could not configure the write node %r to render, no sequence path found in env :/".format(
                    write_node.name()
                )
            )

        out_sequence = out_sequence.replace('#', '%04d')

        if not out_config_name:
            if not out_sequence.endswith(extension):
                out_sequence += '.' + extension
        if "exr" in extension:
            write_node["metadata"].setValue("all metadata")
        if extension and not out_sequence.endswith(extension):
            out_sequence += "." + extension

        print_nuke('Organ setting output path:', out_sequence)
        write_node['file'].fromUserText(out_sequence)
    else:
        print("Write Disabled", write_node)
        write_node["disable"].setValue(1)

    width = os.environ.get("SMKS_RENDER_OUT_WIDTH") or os.environ.get('SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_WIDTH')
    height = os.environ.get("SMKS_RENDER_OUT_HEIGHT") or os.environ.get('SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_HEIGHT')
    if width and height:
        set_resolution(write_node, width, height)

    color_space = os.environ.get('SMKS_NUKE_RENDER_OUT_COLOR_SPACE')
    if color_space and nuke.root()["colorManagement"].value() == "OCIO":
        pass
        # disable for know, find a way to configure colorspace according to extensions
        # if "ACES" in color_space:
            # set_enum_value(write_node["colorspace"], color_space)
            # color_space = "ACES/" + color_space
        # else:
            # set_enum_value(write_node["colorspace"], color_space)
            # color_space = "Output/Output - " + color_space
        # write_node['colorspace'].setValue(color_space)
    write_node["views"].setValue("main")
    print(write_node)


def get_main_script():
    ret = __file__
    if ret.endswith('.pyc'):
        ret = ret[:-1]
    return ret
