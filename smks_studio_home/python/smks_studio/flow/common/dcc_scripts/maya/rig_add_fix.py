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
<<<<<<< HEAD
    fileName = maya.cmds.file(query=True, sceneName=True, shortName=True)

    ''' If 'CH_' in the title is a CHARACTERS file --> Do this '''
=======
 
    fileName = cmds.file(query=True, sceneName=True, shortName=True)
    
    ''' If 'CH_' in the title is a CHARACTERS file --> Do this '''  
>>>>>>> a0074f6ce9bbce837e5af3b6ccd6778f9f3ceea9
    if 'CH_' in fileName:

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
        for attr in cmds.listAttr(userDefined=True, hasData=True, output=True):
            if attr[0].isupper() == True:
                listAttrUbi.append(str(attr))

        # print('-------------- nb element de la liste supa : ' + str(len(listAttrUbi)) + ' --------------------- ')
        # print('liste attribut Ubi: ' + str(listAttrUbi))

        listAttrUbiBlender = []

        for attr in listAttrUbi:

            if '__' not in attr:
                r = attr.split('_', 1)
                s = r[1]
                t = first_lower(s)
                m = first_lower(r[0])
                t = t.replace('_', '')
                ubiAttrName = m + '_' + str(t)

                if ubiAttrName in listAttrSupa:

                    print("L'attribut : " + str(
                        'ForSetup_VALID:c_rigAdd.' + ubiAttrName) + " est dans la liste --> Je l'efface de la liste Ubi")
                    cmds.select(NODE_UBI, replace=True)
                    cmds.deleteAttr('ForSetup_VALID:C_rigAdd.' + attr)

                else:

                    objtype = cmds.getAttr(NODE_UBI + '.' + attr, type=True)  # get type of attribute
                    enumNames = cmds.getAttr(NODE_UBI + '.' + attr)  # get value of attribute

                    print("L'attribut : " + str(
                        'ForSetup_VALID:c_rigAdd.' + ubiAttrName) + ' de type : ' + objtype + " n'est pas dans la liste --> Je cree cet attribut dans la liste Supa")
                    cmds.select(NODE_SUPA, replace=True)

                    '''
                    print(ubiAttrName)
                    print(attr)
                    print(objtype)
                    '''

                    if cmds.objExists(NODE_SUPA + '.' + attr) == False:
                        if objtype == 'enum' and cmds.objExists(NODE_SUPA + '.' + attr) == False:
                            cmds.deleteAttr(NODE_UBI + '.' + attr)
                            cmds.addAttr(NODE_SUPA, longName=ubiAttrName, attributeType=objtype, enumName=enumNames,
                                         k=True)
                        elif objtype == 'double' and cmds.objExists(NODE_SUPA + '.' + attr) == False:
                            cmds.deleteAttr(NODE_UBI + '.' + attr)
                            objName = cmds.addAttr(NODE_SUPA, longName=ubiAttrName, attributeType=objtype,
                                                   defaultValue=enumNames, keyable=True, minValue=0.0, maxValue=1.0)
                        elif objtype == 'boolean' and cmds.objExists(NODE_SUPA + '.' + attr) == False:
                            cmds.deleteAttr(NODE_UBI + '.' + attr)
                            cmds.addAttr(NODE_SUPA, longName=ubiAttrName, attributeType=objtype, defaultValue="On:Off",
                                         k=True)
                        elif objtype == 'enum' and cmds.objExists(NODE_SUPA + '.' + ubiAttrName) == False:
                            cmds.deleteAttr(NODE_UBI + '.' + ubiAttrName)
                            cmds.addAttr(NODE_SUPA, longName=ubiAttrName, attributeType=objtype, enumName=enumNames,
                                         k=True)
                        elif objtype == 'double' and cmds.objExists(NODE_SUPA + '.' + ubiAttrName) == False:
                            cmds.deleteAttr(NODE_UBI + '.' + ubiAttrName)
                            cmds.addAttr(NODE_SUPA, longName=ubiAttrName, attributeType=objtype, defaultValue=enumNames,
                                         k=True)
                        elif objtype == 'boolean' and cmds.objExists(NODE_SUPA + '.' + ubiAttrName) == False:
                            cmds.deleteAttr(NODE_UBI + '.' + ubiAttrName)
                            cmds.addAttr(NODE_SUPA, longName=ubiAttrName, attributeType=objtype, defaultValue="On:Off",
                                         k=True)

                        else:
                            print('Verifier : ' + str(attr) + ' de type : ' + str(objtype) + '-' + str(
                                cmds.objExists(NODE_UBI + '.' + attr)))
            else:
                # print('Traitement pour les attributs blender : ' +str(attr))
                listAttrUbiBlender.append(attr)

        newlistAttrSupa = []
        dicAttr = {}

        for attr in listAttrUbiBlender:

            # print(attr)
            r = attr.split("_", 1)
            r[0] = r[0].lower()

            if '__' in r[1]:
                r[1] = r[1][0].lower() + r[1][1:]
                # print('depart : '+str(r))
                rSplit = r[1].split('__', 1)
                rSplit[0] = rSplit[0].replace('_', '')
                # print('prefix : '+str(rSplit[0]))
                # print('Nom complet: '+str(r[0])+'_'+str(rSplit[0]))
                name = str(r[0]) + '_' + str(rSplit[0])
                value = rSplit[1]
                # print('name : '+name)
                # print('list : '+ str(newlistAttrSupa))
                newlistAttrSupa.append([name, value])

        for ele in newlistAttrSupa:
            append_value(dicAttr, ele[0], ele[1])

        # print(dicAttr)
        # print(listAttrSupa)

        for key, value in dicAttr.items():
            # print(key)
            value = ':'.join(value)
            # print(value)
            if key not in listAttrSupa:
                cmds.addAttr(NODE_SUPA, attributeType='enum', longName=key, enumName=value, k=True)
                # print('ajouter : ' + str(key))

    elif 'LB_' in fileName:

        NODE_UBI = '*|ForSetup_VALID:ROOT|ForSetup_VALID:C_rigAdd'
        if cmds.objExists(NODE_UBI) is False:
            raise RuntimeError('Error the node "{0}" do not exist'.format(NODE_UBI))

        listAttrUbi = []
        cmds.select(NODE_UBI, replace=True)
        for attr in cmds.listAttr(userDefined=True, hasData=True, output=True):
            listAttrUbi.append(str(attr))

        NODE_SUPA = '*|C_rigAdd'
        if cmds.objExists(NODE_SUPA) is False:
            raise RuntimeError('Error the node "{0}" do not exist'.format(NODE_SUPA))

        listAttrSupa = []
        cmds.select(NODE_SUPA, replace=True)
        for attr in cmds.listAttr(userDefined=True, hasData=True, output=True):
            if cmds.objExists(NODE_SUPA + '.' + attr) == False:
                listAttrSupa.append(str(attr))

        print(listAttrSupa)

        for attr in listAttrUbi:
            if attr not in listAttrSupa:
                print('ok on ajoute l attribut')
                cmds.addAttr(NODE_SUPA, minValue=0, maxValue=1, longName=attr, attributeType='double', k=True)
            else:
                # print('non c pas la peine')
                pass

    else:

        print('Warning this file is not correct')


if __name__ == '__main__':
    fix_rig_add()