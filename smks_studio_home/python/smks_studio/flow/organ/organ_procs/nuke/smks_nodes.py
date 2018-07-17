'''

    

'''

_ORIGINAL_CREATE_NODES = None

def install():
    print('')
    print('Installing Organ Custom Nodes')
    global _ORIGINAL_CREATE_NODES
    if _ORIGINAL_CREATE_NODES is not None:
        return
    import nuke
    _ORIGINAL_CREATE_NODES = nuke.createNode
    nuke.createNode = SmksCreateNode
    print ("Organ Custom Nodes installed")
  
def SmksCreateNode(node_class, knobs="", inpanel=True):
    global _ORIGINAL_CREATE_NODES

    node = _ORIGINAL_CREATE_NODES(node_class, knobs, inpanel)
    if node_class == "Write":
        configure_write_node(node)
    return node
        
        

def configure_write_node(node):
    node['beforeRender'].setValue('import smks_studio.flow.organ.organ_procs.nuke.py_render as R; R.prepare_write_node(nuke.thisNode())')