"""
Utils module for renderman_for_maya
"""
try:
    import maya.cmds as cmds
except ImportError:
    raise Exception("Renderman module should be used inside maya")

try:
    import rfm2
except ImportError:
    raise Exception("Cant use Renderman module without renderman plugin loaded")


def set_as_current_renderer():
    """
    Sets renderman as the current renderer
    """
    cmds.setAttr("defaultRenderGlobals.currentRenderer", "renderman", type="string")


def add_display(display, display_channels):
    """
    Adds a display in the aovs tab of renderman in the render settings, with the given display_channels
    Keep in mind you have to give the exact name for available renderman's display channels,
    otherwise it will create a custom display channel
    You can find renderman's available display channels here:
    https://renderman.pixar.com/resources/RenderMan_20/appnote.24.html
    And here for LPEs
    https://renderman.pixar.com/resources/RenderMan_20/risLPEs.html
    :param str display: name of the display to add
    :param list[str] display_channels: list of names of the display channels to add to the display
    :return: display name
    :rtype: str
    """
    rfm2.ui.aov.new_display("rmanGlobals", dspy_name=display)

    for channel in display_channels:
        rfm2.ui.aov.new_displaychannel(channel, reuse=True)
        rfm2.ui.aov.connect_displaychannel(channel, display)
        rfm2.ui.aov.configure_preset_displaychannel(channel, channel)
