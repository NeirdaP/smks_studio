import nuke  # @UnresolvedImport


def get_nuke():
    return nuke


def get_node(node_name):
    return nuke.toNode(node_name)


def all_nodes(node_type='*'):
    return nuke.allNodes(node_type)


def add_on_create(callback, node_type='*'):
    nuke.addOnCreate(callback, nodeClass=node_type)


def remove_on_create(callback, node_type='*'):
    nuke.removeOnCreate(callback, nodeClass=node_type)


def clear_script():
    nuke.scriptClear()


def set_range(first, last):
    nuke.root()['first_frame'].setValue(first)
    nuke.root()['last_frame'].setValue(last)


def create_read(path, frame_range=(0, 0)):
    read = nuke.nodes.Read()
    read['file'].setValue(path)
    if frame_range[1] > frame_range[0]:
        read['first'].setValue(int(frame_range[0]))
        read['last'].setValue(int(frame_range[1]))
    return read


def create_viewer(name='Viewer', input=None):
    v = nuke.nodes.Viewer(name=name)
    if input:
        v.setInput(0, input)
    v['viewerProcess'].setValue(nuke.root()["monitorLut"].value().split('/', 1)[-1])
    return v
