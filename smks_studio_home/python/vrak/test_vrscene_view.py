'''

    this is a test-run for the vrsceneview and pyvrscene modules

'''

import vrak.vrsceneview as vrsceneview
import vrak.pyvrscene.vrscene_loader as vrscene_loader


scene_paths = [
    r'L:\__TEMP__\VRAK\lightlinking_VRAK_fixed.vrscene',
    r'L:\__TEMP__\VRAK\matID.vrscene',
    r'L:\__TEMP__\VRAK\toto_dee.vrscene'
]
scene = vrscene_loader.load_vrscene(scene_paths[0])
vrsceneview.main(scene)
