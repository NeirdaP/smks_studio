import bpy
import os
import webbrowser

#GET FILE NAME
pathFile= bpy.path.basename(bpy.context.blend_data.filepath)
fileName = pathFile.split('-')[0]

def checkModel(fileName):
    fileName = fileName + ':MODEL.001'
    return fileName

def checkRoot(fileName):
    fileName = fileName + '_ROOT.001'
    return fileName

def checkObject(fileName):
    fileName = fileName + ':MSH_'
    return fileName

def delDuplicateColName(x):
  return list(dict.fromkeys(x))

def checkNumeric(data):
    result = data
    return Result

'''
print('')
print('*'*50)
print('*'*21 +' START '+'*'*22)
print('*'*50)
'''

reportingError = []
reportingWarning = []
reportingOk = []


for collection in bpy.data.collections:
    
    if collection.name == checkModel(fileName):
        
        #print('OK ' + collection.name)
        msg = '<tr class="ok"><td>OK</td><td>'+collection.name+'</td><td>main collection</td></tr>'
        reportingOk.append(msg)
               
        for obj in collection.all_objects:
            if checkRoot(fileName) == obj.name:
                #print('OK ', obj.name)
                msg = '<tr class="ok"><td>OK</td><td>'+obj.name+'</td><td>Sub-Collection</td></tr>'
                reportingOk.append(msg)
                 
           
            listAllObject = [] #Create empty list for collection name
            for obj in obj.children:
                 
                if checkObject(fileName) not in obj.name: 
                    #print(obj.name +' --> The format is not regular : --> missing "' + fileName + '" in "' + obj.name +'" >>>> ERROR')
                    msg = '<tr class="error"><td>ERROR</td><td>'+ obj.name +'</td><td>The format is not regular : missing "'+fileName+ '" in "' + obj.name +'"</td></tr>'
                    reportingError.append(msg)         
                elif checkRoot(fileName) not in collection.all_objects:
                    #print('ERROR '+ checkRoot(fileName) +' Missing')
                    msg = '<tr class="error"><td>ERROR</td><td>'+ obj.name +'</td><td>'+checkRoot(fileName)+' is missing</td></tr>'
                    reportingError.append(msg)
                    listAllObject = [] #Create empty list for collection name
                else:
                    #print('OK : '+obj.name +' "' + fileName + '" is in "' + obj.name +'"')
                    listAllObject.append(obj.name) #SET LIST ALL OBJECT     
                    msg = '<tr class="ok"><td>OK</td><td>'+ obj.name +'</td><td>"'+fileName+ '" is in "' + obj.name +'"</td></tr>'
                    reportingOk.append(msg)
              
                 
            #-------------------------------------------------------------------------------------------------------------#
                      
            listSubObjWithSide = [] 
            listSubObjWithoutSide = []

            for element in listAllObject:
                nbUnderscore = element.count('_')
                if (nbUnderscore == 3):
                    element = element.rsplit('_', 1)
                    listSubObjWithSide.append(str(element[0]))
                else:
                    element = element.rsplit('.', 1)
                    listSubObjWithoutSide.append(str(element[0]))

            #LIST SUBOBJECT WITH [Side*]_option
            listSubObjWithSide = delDuplicateColName(listSubObjWithSide)
            listSubObjWithSide = sorted(listSubObjWithSide) #LIST OBJECTS WITH [Side*]_option

            #LIST SUBOBJECTS WITHOUT [Side*]_option
            listSubObjWithoutSide = delDuplicateColName(listSubObjWithoutSide)
            listSubObjWithoutSide = sorted(listSubObjWithoutSide) #LIST OBJECTS WITHOUT [Side*]_option


            #LIST OBJECTS MATCHING WITH [Side*]_option AND ALL OBJECTS
            matching = sorted([s for s in listAllObject if any(xs in s for xs in listSubObjWithSide)])

            listCheckFinal = {}
            listTemp = []
            listCurrentData = []
            listPrefixWithDuplic = []

            for elemt in listSubObjWithSide:                        
                for i in range(len(matching)):    
                    if elemt in matching[i]:
                                         
                        suffix = matching[i].rsplit('_', 1)[1].split('.')[0]
                        prefix = matching[i].rsplit('_', 1)[0]
                        listCurrentData = []

                        if prefix not in listTemp:
                            listTemp.append(prefix)
                            listCurrentData.append([suffix])
                            listCheckFinal[elemt] = listCurrentData
                        else:
                            #get existing key      
                            if len(listCheckFinal[elemt]) > 0:   
                                listCheckFinal[elemt][0].append(suffix)
                                
                if len(listCheckFinal[elemt][0])== 2 :
                    
                    if (listCheckFinal[elemt][0][0] == 'L' and listCheckFinal[elemt][0][1] == 'R') or (listCheckFinal[elemt][0][0] == 'R' and listCheckFinal[elemt][0][1] == 'L'):
                        #print('Side Value L and R --> ' + str(elemt) +' --> ERROR')
                        msg = '<tr class="ok"><td>OK</td><td>'+  elemt +'</td><td>Side Value is ok : "' + str(elemt) + '"</td></tr>'
                        reportingOk.append(msg)
                    elif (listCheckFinal[elemt][0][0] == 'Dn' and listCheckFinal[elemt][0][1] == 'Up') or (listCheckFinal[elemt][0][0] == 'Up' and listCheckFinal[elemt][0][1] == 'Dn'):
                        #print('Side Value Up and Dn --> ' + str(elemt) +' --> ERROR')
                        msg = '<tr class="ok"><td>OK</td><td>'+  elemt +'</td><td>Side Value is ok : "' + str(elemt) + '"</td></tr>'
                        reportingOk.append(msg)
                    elif (listCheckFinal[elemt][0][0] == 'Dn' and listCheckFinal[elemt][0][1] != 'Up') or (listCheckFinal[elemt][0][0] == 'Up' and listCheckFinal[elemt][0][1] != 'Dn'):
                        #print('Side Value Up and Dn --> ' + str(elemt) +' --> ERROR')
                        msg = '<tr class="error"><td>ERROR</td><td>'+  elemt +'</td><td>Side Value missing in : "' + str(elemt)  + ' and ' + str(listCheckFinal[elemt][0]) + '"</td></tr>'
                        reportingError.append(msg)
                    elif (listCheckFinal[elemt][0][0] == 'L' and listCheckFinal[elemt][0][1] != 'R') or (listCheckFinal[elemt][0][0] == 'R' and listCheckFinal[elemt][0][1] != 'L'):
                        #print('Side Value L and R --> ' + str(elemt) +' --> ERROR')
                        msg = '<tr class="error"><td>ERROR</td><td>'+  elemt +'</td><td>Side Value missing in : "' + str(elemt) + ' And ' + str(listCheckFinal[elemt][0]) + '"</td></tr>'
                        reportingError.append(msg)
                    else:
                        #print('ERROR : Side Value missing with "' + str(elemt) + '"')
                        msg = '<tr class="error"><td>ERROR</td><td>'+ elemt +'</td><td>Side Value error : '+ str(listCheckFinal[elemt][0]) +'</td></tr>'
                        reportingError.append(msg)
                                              
                elif len(listCheckFinal[elemt][0])== 4 and 'Dn' and 'Up' and 'L' and 'R' not in listCheckFinal[elemt][0]:
                    
                    #print('ERROR : Side Value missing with "' + str(elemt) + '"')
                    msg = '<tr class="error"><td>ERROR</td><td>'+ elemt +'</td><td>Side Value error : '+ str(listCheckFinal[elemt][0]) +'</td></tr>'
                    reportingError.append(msg)
                    
                else:
                    
                    #print('Side Value Up and Dn --> ' + str(elemt) +' --> ERROR')
                    msg = '<tr class="ok"><td>OK</td><td>'+  elemt +'</td><td>Side Value is ok : "' + str(elemt) + '"</td></tr>'
                    reportingOk.append(msg)
                                              
            #-------------------------------------------------------------------------------------------------------------#      
                           
            #Create Dict for save the number of element
            for elemt in listAllObject:
                elemtSplit = elemt.split('.')[0]
                numeric = elemt.split('.')[1]
                listPrefixWithDuplic.append(elemtSplit)
   
                if len(numeric) == 3 :
                    #print('Ok with format numeric : '+ numeric)
                    msg = '<tr class="Ok"><td>OK</td><td>'+ str(elemt) +'</td><td>Ok with numeric value : ' + numeric +'</td></tr>'
                    reportingError.append(msg)
                else :   
                    #print('Error with format numeric : '+ numeric)
                    msg = '<tr class="error"><td>ERROR</td><td>'+ str(elemt) +'</td><td>Error with numeric value : ' + numeric +'</td></tr>'
                    reportingError.append(msg)
                
            
            #check number of duplicate name
            my_dict = {i:listPrefixWithDuplic.count(i) for i in listPrefixWithDuplic}
            
            for elemt in sorted(set(my_dict)):
                for i in range(my_dict[elemt]):
                    chkElemt = elemt +'.'+str('{:03d}'.format(i+1))
                    if chkElemt not in listAllObject:
                        #print('ERROR : Missing ' +str(elemt) +'.'+str('{:03d}'.format(i+1)))
                        msg = '<tr class="error"><td>ERROR</td><td>'+ chkElemt +'</td><td>Missing ' +str(elemt) +'.'+str('{:03d}'.format(i+1)) +'</td></tr>'
                        reportingError.append(msg)
                    else:
                        #print('OK Numeric Value "'+ str('{:03d}'.format(i+1))+'" '+ chkElemt)
                        msg = '<tr class="Ok"><td>OK</td><td>'+ chkElemt +'</td><td>The numeric value is : ' + str(elemt) +'.'+str('{:03d}'.format(i+1)) +'</td></tr>'
                        reportingOk.append(msg)
                        
            

            #-------------------------------------------------------------------------------------------------------------#
            #Check if the texture map are from regular path And Hi Folder:     
            for texture in bpy.data.textures:
                if "image" in dir(texture) and texture.image is not None:
                    
                    #print('Check the texture map path : '+ texture.name + ' path :'+texture.image.filepath +' >>> OK')
                    resFile = texture.image.filepath.rsplit('\\', 2)[1]
                    path = texture.image.filepath
                    
                    #print(texture.image.filepath)
                    
                    if os.path.exists(path):
                        
                        msg = '<tr class="Ok"><td>OK</td><td>'+  ' - '  +'</td><td>image file path is "'+ path +'"</td></tr>'
                        reportingOk.append(msg)       

                        if resFile != 'Hi':
                            msg = '<tr class="error"><td>ERROR</td><td>'+ ' - '  +'</td><td>not the "Hi" path image folder, the current folder is :"'+ path.replace('\\', '\n') +'"</td></tr>'
                            reportingError.append(msg)
                            #print(msg)
                        elif resFile == 'Hi':
                            msg = '<tr id="Ok"><td>OK</td><td>'+ ' - ' +'</td><td>the "Hi" path image folder is regular the current folder is :"'+ path +'"</td></tr>'
                            reportingOk.append(msg)
                            #print(msg)
                       
                    else:                 
                        msg = '<tr class="error"><td>ERROR</td><td>'+ ' - ' +'</td><td>missing :"'+ path +'"</td></tr>'
                        reportingError.append(msg)
                        #print(msg)
                        
        for e in bpy.data.libraries:
            if e.library == None:
                msg = '<tr class="error"><td>ERROR</td><td>'+ ' - ' +'</td><td>Blend file missing :"'+ str(e.name) +'"</td></tr>'
                reportingError.append(msg)
                #print('Error with Link Data Library : 'str(e.name))
        
            
    elif fileName in collection.name:
        
        #print('WARNING '+collection.name)
        msg = '<tr class="warning"><td>WARNING</td><td>'+ fileName +'</td><td>'+ collection.name +' is not the main collection</td></tr>'
        reportingWarning.append(msg)


reportingError =''.join(reportingError)
reportingWarning =''.join(reportingWarning)
reportingOk =''.join(reportingOk)

#print(reportingError)
#print(reportingWarning)
#print(reportingOk)

text = '''
<style>
table.GeneratedTable {
  width: 85%;
  background-color: #ffffff;
  border-collapse: collapse;
  border-width: 2px;
  border-color: #917388;
  border-style: solid;
  color: #363636;
}

table.GeneratedTable td, table.GeneratedTable th {
  border-width: 2px;
  border-color: #917388;
  border-style: solid;
  padding: 3px;
}

table.GeneratedTable thead {
  background-color: #adadad;
}

.error{
    font-size: 12px;
    background-color: #FFF2F1;
    color: #ca3431;
}

.Ok{
    font-size: 12px;
    background-color: #F1FFF1;
    color: #4ACF26;
}

.warning{
    font-size: 12px;
    background-color: #fcecc7;
    color: #CF9226;
}

</style>

<table class="GeneratedTable">
  <thead>
    <tr>
      <th>Statut</th>
      <th>Object Name</th>
      <th>Description</th>
    </tr>
  </thead>
  <tbody>
    '''+str(reportingError)+str(reportingWarning)+str(reportingOk)+'''
  </tbody>
</table>
'''

file = open('C:/ResultSanityCheck.html','w')
file.write(text)
file.close()

url = 'C:/ResultSanityCheck.html'
webbrowser.register('chrome',
    None,
    webbrowser.BackgroundBrowser("C://Program Files (x86)//Google//Chrome//Application//chrome.exe"))
webbrowser.get('chrome').open_new(url)