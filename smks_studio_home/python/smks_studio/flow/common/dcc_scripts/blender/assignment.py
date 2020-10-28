import json
import bpy
from pprint import pprint

##----------------------------------------------------------------------------------------------------------------##
# FONCTIONS : CREATION DES ELEMENTS DANS BLENDER A PARTIR DES DATAS
##----------------------------------------------------------------------------------------------------------------##

#Renommage du shader
def RenameShader(NewName):
    #print ("Rename du Shader" + NewName)
    #Rennomage du Shader de Base
    bpy.context.object.active_material.name = NewName

#Nouvelle Valeur du Roughness
def RoughnessCreate(NewValueRoughness):
    #print("Nouvelle valeur du roughness")
    #Nouvelle valeur du roughness
    bpy.data.materials["shd_steveTvSpec_eyeSpec"].node_tree.nodes["Principled BSDF"].inputs[7].default_value = 0.5

#Creation de la map DiffColor
def DiffuseColorCreateMap(link):
    
    #Creation du node MIX
    bpy.data.materials["shd_steveTvSpec_eyeSpec"].node_tree.nodes.new("ShaderNodeMixRGB")
  
    #Creation du node RGB
    bpy.data.materials["shd_steveTvSpec_eyeSpec"].node_tree.nodes.new("ShaderNodeRGB")
    
    #Creation du node IMAGE
    bpy.data.materials["shd_steveTvSpec_eyeSpec"].node_tree.nodes.new("ShaderNodeTexImage")
    #bpy.ops.image.open(filepath="E:\system\profiles\mboukhedouma\Desktop\download.jpg")
    
    
    
    
    ## ---------->>>>>>> J'en suis la ou je dois lié les nodes dans le shader...... :=) <<<<<<<<<<<<<<---------------
    

     

##----------------------------------------------------------------------------------------------------------------##
# LECTURE DU FICHIER JSON : RECUPERATION DES DATAS
##----------------------------------------------------------------------------------------------------------------##

path = "E:\system\profiles\mboukhedouma\Desktop\AssignementShaders\STEVE_TV_shading_assignmnent.json"

with open(path) as data_file: #This line throws this error : "Python script fail, look in the console for now..."
    data = json.load(data_file)

#RECUPERATION DU NOM DE LA SHAPE GEO
ObjectName = data['shaders']['shd_steveTvSpec_eyeSpec']['shapes']
for elementMesh in ObjectName:
    #print ("Nom du mesh : " + elementMesh)


    #RECUPERATION DU 'material_name'
    MaterialName = data['shaders']['shd_steveTvSpec_eyeSpec']['material_name']
    #print ("Nom du shader : " + MaterialName)

    #Renomage du Shader Name avec le nom donnée dans le Json
    RenameShader(MaterialName)


#VERIFICATION DE LA PRESENCE DE LA DIFFUSE COLOR DANS LE SHADER
Verification = data['shaders']['shd_steveTvSpec_eyeSpec']['data']['textures']
for elementVerif in Verification:
    
    #RECUPERATION DES DIFFERENTS ELEMENTS DU SHADER A RECUPERER
    #print (elementVerif['channel'])

    #Traitement pour les differents types de channel a pluger dans le shader
    if elementVerif['channel'] == "diffuseColor":
        #print (elementVerif['channel'])
        #RECUPERATION DU LINK DE LA MAP DIFFUSECOLOR
        linkMapDifColor = elementVerif['map']
        #print (linkMapDifColor)
        
        #FONCTION A FAIRE : CREER UNE MAP DIFFUSE COLOR DS LE SHADER
        DiffuseColorCreateMap(linkMapDifColor)


    #RECUPERATION DES ATTRIBUTS DU SHADER --> Roughness
    NewValueRougness = data['shaders']['shd_steveTvSpec_eyeSpec']['data']['attributes']['roughness']
    
    #Mise de la nouvelle valeur de roughness dans le shader
    if ( NewValueRougness != "" ):
        #print(NewValueRougness)
        RoughnessCreate(NewValueRougness)
        
        
        
''""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""""''      
        
        
'''  Si besoin plus tard.  
    if elementVerif['channel'] == "shadingNormal":
        #print (elementNormal['channel'])
        #FONCTION A FAIRE : CREER UNE MAP NORMAL DS LE SHADER
        #NormalCreate():
        
    if elementVerif['channel'] == "specularColor":
        #print (elementSpecColor['channel'])
        #FONCTION A FAIRE : CREER UNE MAP SPECULAIRE DS LE SHADER
        #SpecColorlCreate()
          
    if elementVerif['channel'] == "ambientColor":
       print (elementAmbColor['channel'])
       #FONCTION A FAIRE : CREER UNE MAP AMBIENTCOLOR DS LE SHADER
        AmbColorCreate()

    if elementVerif['channel'] == "opacity":
        print (elementOpacity['channel'])  
        #FONCTION A FAIRE : REGLER L OPACITE
        OpacitySetup():     
   
    def NormalCreate(liste de paramètres):
        print("Creation de la normal map")

    def SpecColorlCreate(liste de paramètres):
        print("Creation de la specular map")      
 '''   