'''Je n'ai pas finalisé la gestion des errors je le ferais ce week end si g la forme sinon lundi matin ----> Mon fichier de travail/test est nommé : CH_Character_Tech-Setup.ma '''

import maya.cmds as cmds

'''------------------------- Function Downcase the first character of the string -------------------------'''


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
    '''------------------------------------------- GET DATA SUPA-----------------------------------------------'''
    NODE_SUPA = '*|root_rigAdd|c_rigAdd'
    cmds.select(NODE_SUPA, replace=True)
    listAttrSupa = []
    for attr in cmds.listAttr(userDefined=True, keyable=True, visible=True, hasData=True, output=True):
        listAttrSupa.append(str(attr))

    print('-------------- nb element de la liste supa : ' + str(len(listAttrSupa)) + ' --------------------- ')

    '''------------------------------------------- GET DATA UBI--------------------------------------------------'''
    NODE_UBI = '*|ForSetup_VALID:ROOT_001|ForSetup_VALID:c_rigAdd'
    cmds.select(NODE_UBI, replace=True)

    listAttritbut = []

    for attr in cmds.listAttr(userDefined=True, keyable=True, visible=True, hasData=True, output=True):

        dicAttr = {}

        if '__' not in attr:
            r = attr.split('_', 1)
            s = r[1]
            t = first_lower(s)
            m = first_lower(r[0])
            t = t.replace('_', '')
            ubiAttrName = m + '_' + str(t)

            if ubiAttrName in listAttrSupa:
                '''print("L'attribut : "+ str('ForSetup_VALID:c_rigAdd.'+ubiAttrName) +" est dans la liste --> Je l'efface")'''
                cmds.select(NODE_UBI, replace=True)
                cmds.deleteAttr('ForSetup_VALID:c_rigAdd.' + attr)
            else:
                '''print("L'attribut : "+ str(ubiAttrName) +" n'est pas dans la liste --> Je cree cet attribut")'''
                cmds.select(NODE_SUPA, replace=True)
                cmds.addAttr(NODE_SUPA, attributeType='enum', longName=str(ubiAttrName), enumName='On:Off')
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
            cmds.select(NODE_UBI, replace=True)
            cmds.deleteAttr('ForSetup_VALID:c_rigAdd.' + attr)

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

        cmds.addAttr(NODE_SUPA, attributeType='enum', longName=str(key), enumName=val)


if __name__ == '__main__':
    fix_rig_add()