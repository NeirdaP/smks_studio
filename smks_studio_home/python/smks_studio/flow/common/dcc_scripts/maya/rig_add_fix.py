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


def fix_rig_add():
    NODE_SUPA = '*|c_rigAdd'
    listAttrSupa = []
    cmds.select(NODE_SUPA, replace=True)
    for attr in cmds.listAttr(userDefined=True, keyable=True, visible=True, hasData=True, output=True):
        listAttrSupa.append(str(attr))
        # print('-------------- nb element de la liste supa : ' + str(len(listAttrSupa)) + ' --------------------- ')
    # print('liste attribut Supa: ' + str(listAttrSupa))

    NODE_UBI = '*|ForSetup_VALID:ROOT|ForSetup_VALID:C_rigAdd'
    listAttrUbi = []
    cmds.select(NODE_UBI, replace=True)
    listAttrUbiAll = cmds.listAttr(userDefined=True, hasData=True, output=True)
    # print('-------------- nb element de la liste supa : ' + str(len(listAttrUbi)) + ' --------------------- ')
    print('liste attribut Ubi: ' + str(listAttrUbiAll))

    for attr in listAttrUbiAll:

        dicAttr = {}
        # print(attr)
        # print(listAttrSupa)

        if '__' not in attr:
            r = attr.split('_', 1)
            s = r[1]
            t = first_lower(s)
            m = first_lower(r[0])
            t = t.replace('_', '')
            ubiAttrName = m + '_' + str(t)

            # print('ubi : ' + str(ubiAttrName))
            # print('liste Supa : ' + str(listAttrSupa))
            # print('monk : ' + str(listAttrSupa))

            if ubiAttrName in listAttrSupa:

                # print(ubiAttrName)
                # print("L'attribut : " + str('ForSetup_VALID:c_rigAdd.' + ubiAttrName) + " est dans la liste --> Je l'efface de la liste Ubi")
                cmds.select(NODE_UBI, replace=True)
                cmds.deleteAttr('ForSetup_VALID:C_rigAdd.' + attr)
            else:
                cmds.select(NODE_SUPA, replace=True)
                '''get type of attribute'''
                objtype = cmds.getAttr(NODE_UBI + '.' + attr, type=True)
                '''get value of attribute'''
                enumNames = cmds.getAttr(NODE_UBI + '.' + attr)

                # print("L'attribut : " + str(ubiAttrName) + 'de type --->'+ objtype +" n'est pas dans la liste --> Je cree cet attribut dans la liste Supa")

                print('Type : ' + objtype)
                # print('Valeur : ' + str(enumNames))
                # print('Attribut Name Ubi: ' + attr)
                # print('Attribut Name Supa: ' + ubiAttrName)

                if objtype == 'enum':
                    cmds.deleteAttr(NODE_UBI + '.' + attr)
                    cmds.addAttr(NODE_SUPA, longName=ubiAttrName, attributeType=objtype, enumName=enumNames)
                elif objtype == 'double':
                    cmds.deleteAttr(NODE_UBI + '.' + attr)
                    cmds.addAttr(NODE_SUPA, longName=ubiAttrName, attributeType=objtype, defaultValue=enumNames)
                elif objtype == 'boolean':
                    cmds.deleteAttr(NODE_UBI + '.' + attr)
                    cmds.addAttr(NODE_SUPA, longName=ubiAttrName, attributeType=objtype, defaultValue="On:Off")
                else:
                    continue
        else:
            listAttrUbi.append(attr)

    # print('liste ubi.................... ' + str(listAttrUbi))
    newlistAttrSupa = []

    for attr in listAttrUbi:

        r = attr.split("__")
        prefix = str(r[0]).lower()
        prefix = prefix.replace('_', '')

        for name in listAttrSupa:
            name = name.lower()
            name = name.replace('_', '')
            newlistAttrSupa.append(name)

        if prefix in newlistAttrSupa:
            cmds.select(NODE_UBI, replace=True)
            # cmds.deleteAttr( NODE_UBI+'.'+ attr)
        else:

            if r[0] not in dicAttr.keys():
                dicAttr[str(r[0])] = str(r[1])
            else:
                r = attr.split('_', 1)
                s = r[1]
                t = first_lower(s)
                m = first_lower(r[0])
                t = t.replace('_', '')
                ubiAttrName = m + '_' + str(t)

                '''add to the dictonary'''
                append_value(dicAttr, ubiAttrName, str(r[1]))

    for key, value in dicAttr.items():
        value = ':'.join(value)
        cmds.addAttr(NODE_SUPA, attributeType='enum', longName=key, enumName=value)


if __name__ == '__main__':
    fix_rig_add()