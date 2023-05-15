import maya.cmds as cmds
import os
#import os.path
#from os import path
from functools import partial


class sanity_checks_facial(object):
    def __init__(self):

        #Name of the version
        self.version = 'sanity_checks_facial'
        self.homonyme_set_name="homonyme_set"
        self.iTB_stat = ["status-neutral","status-green","status-orange","status-red"]
        
        # name sanity : label | status | repport | 
        #                 0       1        2
        self.ls_sanities={   "set_exist":    ["bake output exist",self.iTB_stat[0],"nothing yet",],
                                    "set_empty":    ["bake output is empty",self.iTB_stat[0],"nothing yet"],
                                    "rig_facial_root_grp":       ["rig_facial_root_grp exist",self.iTB_stat[0],"nothing yet"],
                                    "homonyms":     ["homonyms",self.iTB_stat[0],"nothing yet"],
                                }
                                    

        self.chB_color=[[.26,.26,.26],[0,.6,0],[.7,.4,0],[.6,.2,0.2]]  
                     
        #kill the script windows if it exist
        if cmds.window(self.version , q=True , exists=True):
            cmds.deleteUI(self.version, window=True)

        # Create Windows
        #---------------
        #---------------
        win = cmds.window(self.version ,titleBarMenu=True , menuBar=True , title=self.version , rtf=True)
        
        
        self.ico_path = 'T:\\TOOLZ\\SCRIPT\\Maya\\MAYA_2022\\sanity_checks\\ico\\'
        
        self.columnLayout_general = cmds.columnLayout(adj=True)
        
        self.paneLayout_01 = cmds.paneLayout( configuration='vertical2',paneSize=[1,30,100] )
        
        self.rowColumnLayout_left = cmds.rowColumnLayout(numberOfColumns=4)
        
        for sanity in self.ls_sanities:

            ctrl_chB_label = "cmds.checkBox( 'chB_"+sanity+"' ,label='"+self.ls_sanities[sanity][0]+"' , v=1 , bgc="+str(self.chB_color[0])+")"
            print(ctrl_chB_label)
            eval(ctrl_chB_label)
            
            #partial(self.display_repport, ctrl_scrollField , value[1])
            
            ctrl_b_run = "cmds.button( 'b_run_"+sanity+"' ,label='run' ,c= partial(self."+sanity+"_fun , '"+sanity+"') )"
            #ctrl_b_run = "cmds.button( 'b_run_"+sanity+"' ,label='run' ,c=partial(self."+sanity+"_fun , '"+sanity+"')  )"
            #ctrl_b_run = "cmds.button( 'b_run_"+sanity+"' ,label='run' ,c=self."+sanity+"_fun)"
            print(ctrl_b_run)
            eval(ctrl_b_run)
            
            ctrl_iTB_stat = "cmds.iconTextButton( 'iTB_stat_"+sanity+"' ,style='iconOnly', image1=self.ico_path+'"+self.ls_sanities[sanity][1]+".png', label='' )"
            print(ctrl_iTB_stat)
            eval(ctrl_iTB_stat)
            
            
            ctrl_b_log= "cmds.button( 'b_log_"+sanity+"' ,label='view log',c=partial(self.view_log , '"+sanity+"'))"
            print(ctrl_b_log)
            eval(ctrl_b_log)
            
        cmds.setParent(self.paneLayout_01)
        self.scrollField_repport = cmds.scrollField( editable=False, wordWrap=True, text='',h=300)
        cmds.setParent(self.columnLayout_general)
        
        self.columnLayout_start = cmds.columnLayout(adj=True)
        self.button_start= cmds.button(label="Start",c=self.launch_all  )
        self.button_start= cmds.button(label="Reset",c=self.reset , bgc=[ 0.6 , 0.4 , 0.4] )
        cmds.setParent(self.columnLayout_general)

        # Show Windows
        cmds.showWindow(win)
        # Resize Windows
        #cmds.window(win , edit=True  , h=700)
        



    def reset(self ,*args):
        print ("def____ reset() ____") 
        controls = cmds.layout(self.rowColumnLayout_left, q=True, ca=True)
        print(controls)
        for i in controls:
            if "iTB_stat_" in i:
                print(i)
                cmds.iconTextButton( i , edit=True, image1= self.ico_path+self.iTB_stat[0]+".png")
            if "chB_" in i:
                print(i)
                cmds.checkBox( i , edit=True, bgc=self.chB_color[0]) 

        
        for i in self.ls_sanities:
            self.ls_sanities[i][2]="nothing yet"
        
        cmds.scrollField(self.scrollField_repport, edit=True, text="" )
        
    def launch_all(self ,*args):
        print ("def____ launch_all() ____") 
        
        for sanity in self.ls_sanities:
            
            ctrl_chB = "cmds.checkBox( 'chB_"+sanity+"' , query=True , v=True )"
            print(ctrl_chB)
            if eval(ctrl_chB)==1:
                print("self."+sanity+"_fun('"+sanity+"')")
                eval("self."+sanity+"_fun('"+sanity+"')")
            
        '''
        controls = cmds.layout(self.rowColumnLayout_left, q=True, ca=True)
        for i in controls:
            if "chB_" in i:
                print(i)
                
                
        self.set_exist_fun(list(self.ls_sanities.keys())[0])
        self.set_empty_fun(list(self.ls_sanities.keys())[1])
        self.rig_hi_fun(list(self.ls_sanities.keys())[2])
        self.homonyms_fun(list(self.ls_sanities.keys())[3])
        '''
        
    def set_exist_fun(self, sanity ,*args):
        print ("def____ set_exist_fun() ____") 

        status="none"
        
        #check if the set_outpu exist, and if its not empty
        #--
        
        set_output_suffix="_bake_output"
        
        #check Asset Name with scene Name
        filepath = cmds.file(q=True, sn=True)
        filename = os.path.basename(filepath)
        base_name, extension = os.path.splitext(filename)
        asset_name = base_name.split("_")[2]
        
        #log = "##checking '"+asset_name+set_output_suffix+"' exist\n##--\n"
        
        if cmds.objExists(asset_name+set_output_suffix)==0:
            iTB_stat=self.iTB_stat[3]
            chB_stat=str(self.chB_color[3])
            self.ls_sanities[sanity][2]="      set dont exist"
            #log=log+"      set dont exist"
            status="error"
        else:
            
            iTB_stat=self.iTB_stat[1]
            chB_stat=str(self.chB_color[1])
            self.ls_sanities[sanity][2]="      set exist"
            status="ok"
            
        #log=log+"\n\n\n"
        
        #self.update_ctrl_stat(list(self.ls_sanities.keys())[0] , iTB_stat , log)
        #self.update_ctrl_stat(sanity , iTB_stat , log)
        self.update_ctrl_stat(sanity , iTB_stat , chB_stat)
        return status

        
  
    def set_empty_fun(self , sanity , *args):
        print ("def____ set_empty_fun() ____") 
        
        status="none"
        
        ctrl_iTB_stat = "cmds.iconTextButton( 'iTB_stat_"+list(self.ls_sanities.keys())[0] +"' , query=True , image1=True )"
        ic_stat = eval(ctrl_iTB_stat)
        
        if "neutral" in ic_stat:
            status = self.set_exist_fun(list(self.ls_sanities.keys())[0])

        ctrl_iTB_stat = "cmds.iconTextButton( 'iTB_stat_"+list(self.ls_sanities.keys())[0] +"' , query=True , image1=True )"
        ic_stat = eval(ctrl_iTB_stat)
        print (ic_stat)
        
        if "green" in ic_stat:

                #check if the set_outpu exist, and if its not empty
                #--
                
                set_output_suffix="_bake_output"
                
                #check Asset Name with scene Name
                filepath = cmds.file(q=True, sn=True)
                filename = os.path.basename(filepath)
                base_name, extension = os.path.splitext(filename)
                asset_name = base_name.split("_")[2]
                
                log = "##checking '"+asset_name+set_output_suffix+"' empty\n##--\n"
                
                if cmds.sets( (asset_name+set_output_suffix) , q=True ) is None:
                    iTB_stat=self.iTB_stat[3]
                    chB_stat=str(self.chB_color[3])
                    self.ls_sanities[sanity][2]="      set is Empty"
                    status="error"
                else:
                    iTB_stat=self.iTB_stat[1]
                    chB_stat=str(self.chB_color[1])
                    self.ls_sanities[sanity][2]="      set seems good"
                    status="ok"

            
                self.update_ctrl_stat(sanity , iTB_stat , chB_stat)
        

    def rig_facial_root_grp_fun(self , sanity , *args):
        print ("def____ rig_facial_root_grp_fun() ____")     
        status="none"

        stock_root=[]

        # Get a list of all DAG objects in the scene
        dag_objects = cmds.ls(dagObjects=True, noIntermediate=True)

        # Loop through the list and select only the root-level objects
        for obj in dag_objects:
            if cmds.listRelatives(obj, parent=True) is None:
                #cmds.select(obj, add=True)
                ls_shapes=cmds.listRelatives(obj, c=True , type="shape")
                #print(ls_shapes)
                if ls_shapes is not None:
                    for shape in ls_shapes:
                        print(cmds.nodeType(shape))
                        if cmds.nodeType(shape) != "camera":
                            print("pouet")
                            stock_root.append(obj)
                            #cmds.select(obj, add=True)
                else:
                    #cmds.select(obj, add=True)
                    stock_root.append(obj)
                        
        print(stock_root)    
        if len(stock_root)>1:
            iTB_stat=self.iTB_stat[3]
            chB_stat=str(self.chB_color[3])
            self.ls_sanities[sanity][2]="      Too Many nodes in the Outliner Root"
            status="error"  
                     
        if len(stock_root)==1: 
            #check if the root group named "rig_facial_root_grp"
            if "rig_facial_root_grp" == stock_root[0]:
                iTB_stat=self.iTB_stat[1]
                chB_stat=str(self.chB_color[1])
                self.ls_sanities[sanity][2]="      'rig_facial_root_grp' Exist"
                status="ok"                  
            else:
                iTB_stat=self.iTB_stat[3]
                chB_stat=str(self.chB_color[3])
                self.ls_sanities[sanity][2]="      No 'rig_facial_root_grp' Founded"
                status="error"                 
    
        self.update_ctrl_stat(sanity , iTB_stat , chB_stat)
               
                   
    def homonyms_fun(self , sanity ,*args):
        print ("def____ homonyms_fun() ____") 
        
        
        root_group_name="rig_facial_root_grp"
        
        #check Asset Name with scene Name
        filepath = cmds.file(q=True, sn=True)
        filename = os.path.basename(filepath)
        base_name, extension = os.path.splitext(filename)
        asset_name = base_name.split("_")[2]
    
        
        ctrl_iTB_stat = "cmds.iconTextButton( 'iTB_stat_"+list(self.ls_sanities.keys())[0] +"' , query=True , image1=True )"
        
        ic_stat = eval(ctrl_iTB_stat)
        #print(ic_stat)
        
        if "neutral" in ic_stat:
            status = self.set_exist_fun(list(self.ls_sanities.keys())[0])
            
        
        ctrl_iTB_stat = "cmds.iconTextButton( 'iTB_stat_"+list(self.ls_sanities.keys())[0] +"' , query=True , image1=True )"
        ic_stat = eval(ctrl_iTB_stat)
        #print (ic_stat)
        
        
        if "green" in ic_stat:
            
            ctrl_iTB_stat = "cmds.iconTextButton( 'iTB_stat_"+list(self.ls_sanities.keys())[1] +"' , query=True , image1=True )"
            ic_stat = eval(ctrl_iTB_stat)
            
            if "neutral" in ic_stat:
                status = self.set_empty_fun(list(self.ls_sanities.keys())[1])

            ctrl_iTB_stat = "cmds.iconTextButton( 'iTB_stat_"+list(self.ls_sanities.keys())[1] +"' , query=True , image1=True )"
            ic_stat = eval(ctrl_iTB_stat)
            #print (ic_stat)

        
            if "green" in ic_stat:
                
                
                print ("go")
                # Get a list of all meshes in the scene
                #transforms = cmds.ls(type='transform')
                
                cmds.select(root_group_name)
                cmds.select(hi=True)
                transforms = cmds.ls(sl=True,type='transform')
                transforms_02 = cmds.ls(sl=True,type='transform')
                ls_excludes=[]
                ls_homonymes=[]
                ls_homonymes_02=[]
                cmds.select(d=True)


                for transform in transforms:
                    #print(transform.split("|")[-1])
                    
                    if transform.split("|")[-1] not in ls_excludes:
                        ls_excludes.append(transform.split("|")[-1])
                    else:
                        ls_homonymes.append(transform.split("|")[-1]) 
                #ls_homonymes_02 = ls_homonymes        
                #print(ls_homonymes)

                
                for ls_homonyme in ls_homonymes:
                    for transform_set in transforms_02:
                        #print (transform_set)
                        #ls_tmp = cmds.listRelatives(transform_set, children=True , fullPath=True)
                        #if ls_tmp is not None:
                            #if cmds.nodeType(ls_tmp[0])=="mesh" :
                                if ls_homonyme.split("|")[-1] in transform_set:
                                    ls_homonymes_02.append(transform_set) 
                
                cmds.select(ls_homonymes_02)
                    
                #create set with homonyme
                #--
                #check if set already exist!
                if cmds.objExists(self.homonyme_set_name)==1:
                    cmds.delete(self.homonyme_set_name)
                    
                
                
                if len(ls_homonymes_02)>0:

                    iTB_stat=self.iTB_stat[3]
                    chB_stat=str(self.chB_color[3])
                    self.ls_sanities[sanity][2]=("Founded some Homonymes in the Scene. Please Check \"homonyme_set\"")
                    status="error"
                    homonyme_set = cmds.sets(name=self.homonyme_set_name)
                    for homonyme in ls_homonymes_02:
                        #print (homonyme)
                        cmds.sets(homonyme , edit=True , add = homonyme_set)
                else:
                    #print("len:")
                    #print(len(ls_homonymes_02))
                    iTB_stat=self.iTB_stat[1]
                    chB_stat=str(self.chB_color[1])
                    self.ls_sanities[sanity][2]="      no homonyms founded"
                    status="ok"
            else:
                iTB_stat=self.iTB_stat[0]
                chB_stat=str(self.chB_color[0])
                self.ls_sanities[sanity][2]=""
                status="none"
                
            self.update_ctrl_stat(sanity , iTB_stat , chB_stat)
      
                        
    '''
    def homonyms_fun(self , sanity , *args):
        print ("def____ set_homonyms_fun() ____")
        
        status="none"
        
        cmds.select(d=True)
        
        # Get a list of all meshes in the scene
        transforms = cmds.ls(type='transform')
        #print(transforms)
        ls_homonymes=[]

        for transform in transforms:
            #print (transform)
            ls_tmp = cmds.listRelatives(transform, children=True , fullPath=True)
            #print(ls_tmp)
            if ls_tmp is not None:
                #if cmds.nodeType(ls_tmp[0])=="mesh" :
                #print (transform)
                if "|" in transform:
                    ls_homonymes.append(transform)  
                              
        #print(ls_homonymes)
        #check if set already exist!
        if cmds.objExists(self.homonyme_set_name)==1:
            cmds.delete(self.homonyme_set_name)
        
        
        if len(ls_homonymes)>0:
            iTB_stat=self.iTB_stat[3]
            chB_stat=str(self.chB_color[3])
            self.ls_sanities[sanity][2]="      Founded some Homonyms in the Scene. Please Check \"homonyme_set\""
            status="error"

            homonyme_set = cmds.sets(name=self.homonyme_set_name)
            for homonyme in ls_homonymes:
                print (homonyme)
                cmds.sets(homonyme , edit=True , add = homonyme_set)
        else:
            iTB_stat=self.iTB_stat[1]
            chB_stat=str(self.chB_color[1])
            self.ls_sanities[sanity][2]="      No homonyme founded"
            status="ok"
            
    
        self.update_ctrl_stat(sanity , iTB_stat , chB_stat)
    '''                
    #def update_ctrl_stat(self , sanity_name , iTB_stat , log ,*args):
    def update_ctrl_stat(self , sanity_name , iTB_stat , chB_stat ,*args):
        print ("def____ update_ctrl_stat() ____") 

        ctrl_iTB_stat = "cmds.iconTextButton( 'iTB_stat_"+sanity_name+"' , edit=True , image1=self.ico_path+'"+iTB_stat+".png' )"
        print(ctrl_iTB_stat)
        eval(ctrl_iTB_stat)
        
        ctrl_chB = "cmds.checkBox( 'chB_"+sanity_name+"' , edit=True , bgc="+chB_stat+" )"
        print(ctrl_chB)
        eval(ctrl_chB)
        
    def view_log(self , sanity_name ,*args):
        print ("def____ view_log() ____")

        pre_str="## "+self.ls_sanities[sanity_name][0]+"\n##--\n"
        print(pre_str)
        
        print("self.ls_sanities['"+sanity_name+"'][2]")
        print(eval("self.ls_sanities['"+sanity_name+"'][2]"))
        
        cmds.scrollField(self.scrollField_repport, edit=True, text=pre_str+eval("self.ls_sanities['"+sanity_name+"'][2]") )
        
sanity_checks_facial()





