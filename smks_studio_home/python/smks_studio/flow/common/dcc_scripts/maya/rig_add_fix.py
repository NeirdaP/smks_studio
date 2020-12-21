import maya.cmds as cmds

'''------------------------- Function Downcase the first character of the string -------------------------'''

NODE_SUPA = '*C_rigAddShape'
NODE_UBI = '*C_rigAdd'


def first_lower(s):
    if len(s) == 0:
        return s
    else:
        return s[0].lower() + s[1:]


'''------------------------- Function get key/value ------------------------------------------------------'''


def append_value(dict_obj, key, value):
    if key in dict_obj:

        if not isinstance(dict_obj[key], list):
            dict_obj[key] = [dict_obj[key]]

        dict_obj[key].append(value)
    else:

        dict_obj[key] = value


def fix_rig_add():
    """------------------------------------------- GET DATA SUPA-----------------------------------------------"""
    c_rig_add_supa = cmds.ls(NODE_SUPA)
    c_rig_add_ubi = cmds.ls(NODE_UBI)

    if not c_rig_add_supa or not c_rig_add_ubi:
        print("Cannot find %s or %s" % (NODE_SUPA, NODE_UBI))
        return

    c_rig_add_supa = c_rig_add_supa[0]
    c_rig_add_ubi = c_rig_add_ubi[0]

    listAttrSupa = []
    c_rig_add_attrs = cmds.listAttr(
        c_rig_add_supa, userDefined=True, keyable=True, visible=True, hasData=True, output=True)
    if c_rig_add_attrs:
        for attr in c_rig_add_attrs:
            listAttrSupa.append(str(attr))

    print('-------------- nb element de la liste supa : ' + str(len(listAttrSupa)) + ' --------------------- ')

    '''------------------------------------------- GET DATA UBI--------------------------------------------------'''

    listAttritbut = []
    dicAttr = {}

    for attr in cmds.listAttr(c_rig_add_ubi, userDefined=True, keyable=True, visible=True, hasData=True, output=True):
        if '__' not in attr:
            r = attr.split('_', 1)
            s = r[1]
            t = first_lower(s)
            m = first_lower(r[0])
            t = t.replace('_', '')
            ubiAttrName = m + '_' + str(t)

            if ubiAttrName in listAttrSupa:
                cmds.deleteAttr('%s.%s' % (c_rig_add_ubi, attr))
            else:
                cmds.addAttr(str(c_rig_add_ubi), attributeType='enum', longName=str(ubiAttrName), enumName='On:Off')
        else:
            listAttritbut.append(attr)

    listToSort = []
    for attr in listAttritbut:

        r = attr.split("__")
        prefix = str(r[0]).lower()
        prefix = prefix.replace('_', '')
        print(prefix)

        newlistAttrSupa = []

        for name in listAttrSupa:
            name = name.lower()
            name = name.replace('_', '')
            newlistAttrSupa.append(name)

        if prefix in newlistAttrSupa:
            cmds.deleteAttr('%s.%s' % (NODE_UBI, attr))

        else:
            if r[0] not in dicAttr.keys():
                dicAttr[str(r[0])] = str(r[1])
            else:
                '''ici on ajoute au dict'''
                append_value(dicAttr, str(r[0]), str(r[1]))

    for key, value in dicAttr.items():
        val = str(value).replace(',', ':')
        val = val.replace('[', '')
        val = val.replace(']', '')
        val = val.replace("'", '')

        cmds.addAttr(c_rig_add_supa, attributeType='enum', longName=str(key), enumName=val)


if __name__ == '__main__':
    fix_rig_add()