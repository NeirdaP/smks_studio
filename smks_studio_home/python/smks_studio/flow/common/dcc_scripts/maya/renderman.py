"""
Utils module for renderman_for_maya
"""
import six
from functools import partial

try:
    import maya.cmds as cmds
    import maya.utils as mu
except ImportError:
    raise Exception("Renderman module should be used inside maya")

try:
    import rfm2
except ImportError:
    print("WARNING: please load renderman before using this module", __name__)
    try:
        cmds.loadPlugin("RenderMan_for_Maya")
    except ImportError:
        raise Exception("Cant use Renderman module without renderman plugin loaded")
    else:
        import rfm2

FMT_NMSG = "{}.msg"


def set_as_current_renderer():
    """
    Sets renderman as the current renderer
    """
    cmds.setAttr("defaultRenderGlobals.currentRenderer", "renderman", type="string")


def get_aov_ui():
    try:
        return rfm2.ui.aov.get_object("URG_rmanGlobals_displaysConfigForm")
    except:
        return rfm2.ui.aov.AovUI(None, None, None)


def set_preset_display_params(display, data):
    """
    Sets the parameters on the nodes of a newly created display. We run this
    function using maya.utils.executeDeferred() to allow the node's
    postContructor() to run and finish the nodes' setup before we start making
    modifications.

    Args:
    - dspy (str): name of the display node
    - data (dict): {param: value} dict to configure the display and the display
                driver.
    """
    if "display" in data:
        for attr, val in six.iteritems(data["display"]):
            node_attr = "{}.{}".format(display, attr)

            # just warn the user if the attribute doesn't exist.
            if not cmds.objExists(node_attr):
                continue

            # this attribute is connected to the display driver node and
            # requires special treatment.
            if attr == "displayType":
                # rfm_log().info('>> %s', node_attr)
                driver_descs = rfm2.config.cfg().get_node_descriptions_by_type(
                    "displaydriver"
                )
                driver_types = [d.name for d in driver_descs]
                connected_node = cmds.listConnections(node_attr, s=True, d=False)
                try:
                    node_type = cmds.nodeType(connected_node[0])
                except TypeError:
                    # nothing connected: the postConstructor hasn't executed
                    # yet: let's go back for a spin !
                    mu.executeDeferred(
                        partial(set_preset_display_params, display, data))
                    return
                else:
                    # We have a connection, create a different display driver
                    # if necessary.
                    if node_type == val:
                        continue
                    if val in driver_types:
                        driver = cmds.shadingNode(
                            val,
                            asRendering=True,
                            skipSelect=True
                        )
                        cmds.connectAttr(FMT_NMSG % driver, node_attr, force=True)
                continue

            # This is a regular attribute: set its value.
            data_type = cmds.getAttr(node_attr, type=True)
            if data_type == "string":
                cmds.setAttr(node_attr, val, type="string")
            else:
                cmds.setAttr(node_attr, val)

    if "driver" in data:
        node_attr = "{}.displayType".format(display)
        driver_node = cmds.listConnections(node_attr, s=True, d=False)
        # nothing connected: the postConstructor hasn't executed yet: let's go
        # back for a spin !
        if not driver_node:
            print("EXECUTE DEFERRED")
            mu.executeDeferred(
                partial(set_preset_display_params, display, data))
            return
        # we have a connection: let's go...
        driver = driver_node[0]
        for attr, val in six.iteritems(data["driver"]):
            node_attr = "{}.{}".format(driver, attr)

            if not cmds.objExists(node_attr):
                continue

            # This is a regular attribute: set its value.
            data_type = cmds.getAttr(node_attr, type=True)
            if data_type == "string":
                cmds.setAttr(node_attr, val, type="string")
            else:
                cmds.setAttr(node_attr, val)


def set_display_type(display_type, display):
    """
    Change the display type used by the specified display node.
    :param str display_type: name of the type.
    :param display:  name of the display node.
    :return: display type node
    :rtype: str
    """
    type_node = cmds.shadingNode(
        display_type, shared=False, skipSelect=True,
        asRendering=True, name="{}_{}".format(display_type, display)
    )

    cmds.connectAttr(
        "{}.msg".format(type_node),
        "{}.displayType".format(display),
        force=True
    )

    return type_node


def add_displays(displays):

    for display, params in displays.items():
        add_display(display, params)


def add_display(display, display_params):
    """
    Adds a display in the aovs tab of renderman in the render settings, with the given display_channels
    Keep in mind you have to give the exact name for available renderman's display channels,
    otherwise it will create a custom display channel
    You can find renderman's available display channels here:
    https://renderman.pixar.com/resources/RenderMan_20/appnote.24.html
    And here for LPEs
    https://renderman.pixar.com/resources/RenderMan_20/risLPEs.html
    :param str display: name of the display to add
    :return: display name
    :rtype: str
    """

    display_node = rfm2.ui.aov.new_display("rmanGlobals", dspy_name=display)
    for attr, data in display_params["params"].items():

        data_type = data["type"]
        value = data["value"]
        try:
            if data_type == "message":
                if attr == "displayType":
                    cmds.connectAttr(value, "{}.message".format(display_node))
                    print("connected {} to {}.message".format(value, display_node))
                elif attr == "displayChannels":
                    pass
            elif type(value) in (float, int, bool):
                cmds.setAttr("{}.{}".format(display_node, attr), value)
                print("set attribute {}.{} to {}".format(display_node, attr, value))
            else:
                cmds.setAttr("{}.{}".format(display_node, attr), value, type=data_type)
                print("set attribute {}.{} to {} with data type {}".format(display_node, attr, value, data_type))
        except Exception as e:
            print(e)
            continue
