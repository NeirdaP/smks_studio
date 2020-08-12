The creation of an asset starts with its modeling, the creation of model without neither shading nor setup.
You can start this process outside from the workflow with ZBrush, Blender or your favourite modeling tool, once you
have the base of your work, you have to initialise the mod maya scene and import your work (if you have one) with an
OBJ, FBX or alembic file.

To manipulate a file in Kabaret, you have some actions either in the corresponding task section or in the file section.

.. image:: /images/mod_example.png
   :align: center

.. image:: /images/mod_example2.png
   :align: center

BKSN
^^^^
The mod scene is the base for the asset and its content will be used until the lighting but the workflow transform
this content to fit the other process. In particular, during the bake, the pipe filter the animation scene to get
only meshes (removing the rigging elements) and to do this, it use some `Selection Set` to retrieve the elements which
must be in the lighting scene. For each asset, artists have to list these elements and put it in these
specifics `Selection Set` called BKSN. Use to the "**Add to BKSN**" action to do this, it will create the Set with
the well formatted name.

**Note**: Generally you should put all your geometries in a `transform` named "msh_grp" and put this transform in the
BKSN.

Tools
^^^^^
When you open Maya with kabaret, you will have a specific context according to the scene you open. Beside the kabaret
context, you also have the **Supa Tools** where you can find useful tools for your work:

.. image:: /images/supasave_example.gif
   :align: center
   :height: 400px

* Add to BKSN: create a BKSN set, it is used by the workflow to tell what should be baked for the lighting
* SupaSave: Publish your work from maya
* Open Library: Open the supamonks library and use some generic assets


* Actorize
* Clean Mesh
* CometRename


Good Practice
^^^^^^^^^^^^^
Before publish your work please check following points:

 * Have a "msh_grp" transform which contains all your meshes
 * Clean Historic
 * Mesh and Pivot at the centre of the world
 * Transforms to 0
 * Normals Directions
 * :doc:`Nomenclature <./nomenclature>`

