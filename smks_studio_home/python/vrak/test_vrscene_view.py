'''

    this is a test-run for the vrsceneview and pyvrscene modules

'''

import vrak.vrsceneview as vrsceneview
import vrak.pyvrscene.vrscene_loader as vrscene_loader


print('')
scene_path = r'L:\__TEMP__\VRAK\lightlinking_VRAK_fixed.vrscene'
scene_path = r'L:\__TEMP__\VRAK\matID.vrscene'
scene_path = r'L:\__TEMP__\VRAK\toto_dee.vrscene'
scene = vrscene_loader.load_vrscene(scene_path)
vrsceneview.main(scene)
