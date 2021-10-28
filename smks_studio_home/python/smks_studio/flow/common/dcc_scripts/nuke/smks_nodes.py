def install():
    # NOTE: Here we set to "nuke" the attribute _ORIGINAL_CREATE_NODES which
    # is its original createNode function. It's ugly, but well, no matter :p...
    import nuke
    try:
        _ = nuke._ORIGINAL_CREATE_NODES
        return
    except AttributeError:
        pass
    nuke._ORIGINAL_CREATE_NODES = nuke.createNode
    nuke.createNode = SmksCreateNode


def SmksCreateNode(node_class, knobs="", inpanel=True):
    import nuke
    import smks_nodes

    node = nuke._ORIGINAL_CREATE_NODES(node_class, knobs, inpanel)
    if node_class == "Write":
        smks_nodes.configure_write_node(node)
    return node


def configure_write_node(node):
    # TODO: change module for common.dcc_scripts
    node['beforeRender'].setValue('import smks_studio.flow.common.dcc_scripts.nuke.py_render as R; R.prepare_write_node(nuke.thisNode())')