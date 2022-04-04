import sys

if __name__ == '__main__':
    scene = sys.argv[1]
    to_replace = sys.argv[2]
    replacing = sys.argv[3]

    from smks_studio.flow.common.dcc_scripts.nuke import utils

    utils.open_file(scene)
    utils.repath_paths(to_replace, replacing)
    utils.save_file(scene)
