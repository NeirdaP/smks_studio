# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from . import utils


def init_shad_render(maya_settings, setup_scene, shad_render_scene, messager=None):
    messager = messager or utils.print_message

    utils.open_new_scene(shad_render_scene, maya_settings, messager)
    utils.add_reference(setup_scene, namespace='Setup', messager=messager)
    utils.save_scene(messager)
