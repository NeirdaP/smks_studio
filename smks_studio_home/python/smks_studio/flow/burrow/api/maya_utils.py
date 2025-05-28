

def filter_set_content(set_name, all_descendants=True, object_types=None):
    from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
    return maya_utils.filter_set_content(set_name, all_descendants, object_types)

