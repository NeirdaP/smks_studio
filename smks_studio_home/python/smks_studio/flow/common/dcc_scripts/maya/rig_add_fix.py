import maya.cmds as cmds


def first_lower(s):
    if len(s) == 0:
        return s
    else:
        return s[0].lower() + s[1:]


def append_value(dict_obj, key, value):
    if key in dict_obj:
        if not isinstance(dict_obj[key], list):
            dict_obj[key] = [dict_obj[key]]
        dict_obj[key].append(value)
    else:
        dict_obj[key] = value


def fix_rig_add(messager):
    messager("fixing rig add")
 
    file_name = cmds.file(query=True, sceneName=True, shortName=True)
    # If 'CH_' in the title is a CHARACTERS file --> Do this

    if 'CH_' in file_name:

        NODE_SUPA = '*|c_rigAdd'
        NODE_UBI = '*|ForSetup_VALID:ROOT|ForSetup_VALID:C_rigAdd'

        if cmds.objExists(NODE_UBI) and cmds.objExists(NODE_SUPA):

            list_attr_supa = []
            cmds.select(NODE_SUPA, replace=True)
            for attr in cmds.listAttr(userDefined=True, keyable=True, visible=True, hasData=True, output=True):
                list_attr_supa.append(str(attr))

            list_attr_ubi = []
            cmds.select(NODE_UBI, replace=True)
            for attr in cmds.listAttr(userDefined=True, hasData=True, output=True):
                if attr[0].isupper():
                    list_attr_ubi.append(str(attr))

            list_attr_ubi_blender = []

            for attr in list_attr_ubi:

                if '__' not in attr:
                    r = attr.split('_', 1)
                    s = r[1]
                    t = first_lower(s)
                    m = first_lower(r[0])
                    t = t.replace('_', '')
                    ubi_attr_name = m + '_' + str(t)

                    if ubi_attr_name in list_attr_supa:

                        print("L'attribut : ", 'ForSetup_VALID:c_rigAdd.', ubi_attr_name,
                              " est dans la liste --> Je l'efface de la liste Ubi")
                        cmds.select( NODE_UBI, replace=True)
                        cmds.deleteAttr('ForSetup_VALID:C_rigAdd.' + attr)

                    else:

                        obj_type = cmds.getAttr(NODE_UBI+'.'+attr, type=True)  # Get type of attribute
                        enum_names = cmds.getAttr(NODE_UBI+'.'+attr)  # Get value of attribute

                        print("L'attribut : ", 'ForSetup_VALID:c_rigAdd.', ubi_attr_name, ' de type : ', obj_type,
                              " n'est pas dans la liste --> Je cree cet attribut dans la liste Supa")
                        cmds.select(NODE_SUPA, replace=True)

                        if not cmds.objExists(NODE_SUPA+'.' + attr):
                            if obj_type == 'enum' and not cmds.objExists(NODE_SUPA+'.' + attr):
                                cmds.deleteAttr(NODE_UBI+'.' + attr)
                                cmds.addAttr(NODE_SUPA, longName=ubi_attr_name, attributeType=obj_type,
                                             enumName=enum_names, k=True)
                            elif obj_type == 'double' and not cmds.objExists(NODE_SUPA+'.' + attr):
                                cmds.deleteAttr(NODE_UBI+'.' + attr)
                                obj_name = cmds.addAttr(NODE_SUPA, longName=ubi_attr_name, attributeType=obj_type,
                                                        defaultValue=enum_names,
                                                        keyable=True, minValue=0.0, maxValue=1.0)
                            elif obj_type == 'boolean' and not cmds.objExists(NODE_SUPA+'.' + attr):
                                cmds.deleteAttr(NODE_UBI+'.' + attr)
                                cmds.addAttr(NODE_SUPA, longName=ubi_attr_name, attributeType=obj_type,
                                             defaultValue="On:Off", k=True)
                            elif obj_type == 'enum' and not cmds.objExists(NODE_SUPA+'.' + ubi_attr_name):
                                cmds.deleteAttr(NODE_UBI+'.' + ubi_attr_name)
                                cmds.addAttr(NODE_SUPA, longName=ubi_attr_name, attributeType=obj_type,
                                             enumName=enum_names, k=True)
                            elif obj_type == 'double' and not cmds.objExists(NODE_SUPA+'.' + ubi_attr_name):
                                cmds.deleteAttr(NODE_UBI+'.' + ubi_attr_name)
                                cmds.addAttr(NODE_SUPA, longName=ubi_attr_name, attributeType=obj_type,
                                             defaultValue=enum_names, k=True)
                            elif obj_type == 'boolean' and not cmds.objExists(NODE_SUPA+'.' + ubi_attr_name):
                                cmds.deleteAttr(NODE_UBI+'.' + ubi_attr_name)
                                cmds.addAttr(NODE_SUPA, longName=ubi_attr_name, attributeType=obj_type,
                                             defaultValue="On:Off", k=True)
                            else:
                                print('Verifier : ', str(attr),
                                      ' de type : ', str(obj_type),
                                      '-', str(cmds.objExists(NODE_UBI + '.' + attr)))
                else:
                    list_attr_ubi_blender.append(attr)

            new_list_attr_supa = []
            dict_attr = {}

            for attr in list_attr_ubi_blender:
                r = attr.split("_", 1)
                r[0] = r[0].lower()

                if '__' in r[1]:
                    r[1] = r[1][0].lower() + r[1][1:]
                    r_split = r[1].split('__', 1)
                    r_split[0] = r_split[0].replace('_', '')
                    name = str(r[0])+'_'+str(r_split[0])
                    value = r_split[1]
                    new_list_attr_supa.append([name, value])

            for ele in new_list_attr_supa:
                append_value(dict_attr, ele[0], ele[1])

            for key, value in dict_attr.items():
                value = ':'.join(value)
                if key not in list_attr_supa:
                    cmds.addAttr(NODE_SUPA, attributeType='enum', longName=key, enumName=value, k=True)
                                       
    elif 'LB_' in file_name:

        NODE_UBI = '*|ForSetup_VALID:ROOT|ForSetup_VALID:C_rigAdd'
        NODE_SUPA = '*|c_rigAdd'

        if cmds.objExists(NODE_UBI) and cmds.objExists(NODE_SUPA):

            list_attr_ubi = []
            cmds.select(NODE_UBI, replace=True)
            for attr in cmds.listAttr(userDefined=True, hasData=True, output=True):
                list_attr_ubi.append(str(attr))

            list_attr_supa = []
            cmds.select(NODE_SUPA, replace=True)
            for attr in cmds.listAttr(userDefined=True, hasData=True, output=True):
                if not cmds.objExists(NODE_SUPA+'.' + attr):
                    list_attr_supa.append(str(attr))

            for attr in list_attr_ubi:
                if attr not in list_attr_supa:
                    cmds.addAttr(NODE_SUPA, minValue=0, maxValue=1, longName=attr, attributeType='double', k=True)
                else:
                    pass
    elif 'PR_' in file_name:
        pass
    elif 'CAM_' in file_name:
        pass
    else:
        print('Warning this asset is not correct')


if __name__ == '__main__':
    fix_rig_add()