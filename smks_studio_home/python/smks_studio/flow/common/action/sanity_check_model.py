import maya.cmds as cmds


def to_check_list():
    to_check = {
        "Output": [
            {"Sets Output": sets_output_fnc}
        ],
        "Nomenclature": [
            {"Homonyms": homonyms_fnc},
            {"Shapes Names": shapes_names_fnc}
        ]
    }

    return to_check


def sets_output_fnc():
    output_set = cmds.ls('*_output*', type="objectSet")
    if output_set is not None and not output_set:
        print("Output set doesn't exist")
        return False
    else:
        node = cmds.listRelatives(output_set[0], children=True)
        if node:
            print("Check OK")
            return True
        else:
            print("Output set is empty")
            return False


def homonyms_fnc():
    object_select = cmds.ls(long=True, geometry=True)
    short_name_nodes = [node.split("|")[-2] for node in object_select]
    duplicated = dict()

    for transforms in range(len(object_select)):
        index = short_name_nodes[transforms]
        if short_name_nodes.count(index) > 1:
            if not duplicated.get(index, None):
                duplicated[index] = list()
            duplicated[index].append(object_select[transforms])

    print(duplicated)
    return duplicated


def shapes_names_fnc():
    shapes_select = cmds.ls(long=True, geometry=True)
    short_name_transforms = [node.split("|")[-2] for node in shapes_select]
    short_name_shapes = [node.split("|")[-1] for node in shapes_select]
    different = list()

    for transform in short_name_transforms:
        transform_to_shape = "{}Shape".format(transform)
        if short_name_shapes[short_name_transforms.index(transform)] != transform_to_shape:
            different.append(shapes_select[short_name_transforms.index(transform)])

    print(different)
    return different
