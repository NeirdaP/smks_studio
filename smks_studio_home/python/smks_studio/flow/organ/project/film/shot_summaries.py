# lib imports

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject


class Summaries(SmksObject):
    
    shot = flow.Parent()
    
    ICON = 'asset'
    
    bake_status = flow.Computed(cached=False).ui(editor='textarea', html=True)
    asset_for_anim = flow.Computed(cached=False).ui(editor='textarea', html=True)
    hair_status = flow.Computed(cached=False).ui(editor='textarea', html=True)
    cfx_status = flow.Computed(cached=False).ui(editor='textarea', html=True)
    
    def compute_child_value(self, child_value):
        if child_value == self.asset_for_anim:
            self._compute_asset_for_anim()
        
        elif child_value == self.bake_status:
            self._compute_bake_status()
            
        elif child_value == self.cfx_status:
            self._compute_cfx_status()
            
        elif child_value == self.hair_status:
            self._compute_hair_status()
            
        else:
            super(Summaries, self).compute_child_value(child_value)

    def _compute_asset_for_anim(self):
        casting = self.shot.casting
        
        anim_bake = self.shot.bake.scene
        infos = []
        seen_assets = set()
        for name in casting.mapped_names():
            casting_item = casting.get_mapped(name)
            try:
                asset = casting_item.asset.get()
            except:
                continue
            if asset in seen_assets:
                continue
            seen_assets.add(asset)
            if anim_bake.path_is_older_than_path(asset.shad_anim.for_anim_scene):
                infos.append('<font color=red>For anim newer: %r</font>' % (name,))
        
        if infos:
            self.asset_for_anim.set('\n'.join(infos))
        else:
            self.asset_for_anim.set('Looks good :D')
    
    def _compute_bake_status(self):
        bake_abc = self.shot.bake.archive
        bake_scene = self.shot.bake.scene
        
        self.bake_status.set(
            'Archive: '+bake_abc.summary()+'<br><br>'
            +'Scene: '+bake_scene.summary()+'<br><br>'
        )

    def _compute_cfx_status(self):
        
        casting = self.shot.casting
        
        infos = []
        for name in casting.mapped_names():
            casting_item = casting.get_mapped(name)
            infos.append(name+casting_item.cfx.summary())
            
        self.cfx_status.set('<br><br>'.join(infos))
        
    def _compute_hair_status(self):

        casting = self.shot.casting
        
        infos = []
        for name, casting_item in casting.items():
            infos.append(name+casting_item.hair.summary())
            
        self.hair_status.set('<br><br>'.join(infos))

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.SUP)
