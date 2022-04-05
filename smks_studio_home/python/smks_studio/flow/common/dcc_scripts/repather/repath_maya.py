"""
Script to run in Maya or an initialized mayapy
You can use smks_studio.flow.common.dcc_scripts.maya.script_executor.run_script_with_mayapy to run_it
It repath references path according to given parameters
Needs smks_studio in PYTHONPATH
Usage:
    mayapy -m repath_maya scene_path path_to_replace replacing_path
"""
import sys

if __name__ == '__main__':
    scene = sys.argv[1]
    to_replace = sys.argv[2]
    replacing = sys.argv[3]

    from smks_studio.flow.common.dcc_scripts.maya import utils

    utils.open_scene(scene, loadReferenceDepth="none")
    if utils.repath_paths(to_replace, replacing):
        utils.save_scene(scene)
