# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

def conform_object_name(name):
    dst_name = name

    if 'CTRL_WORLD' in name:
        dst_name = "WORLD"
    else:
        if name.startswith('MSH_') or ":MSH_" in name:
            dst_name = name.replace('MSH_', 'msh_')
        if name.startswith('CTRL_') or ":CTRL_" in name:
            dst_name = name.replace('CTRL_', 'C_')
        if name.startswith('GRP_') or ":GRP_" in name:
            dst_name = name.replace('GRP_', 'grp_')
    return dst_name