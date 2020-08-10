Nomenclature
============

Please prefer english word for your object names (check `wordreference <https://www.wordreference.com>`_ or
`linguee <https://www.linguee.com/english-french>`_). If you want describe your object with several words, use the
the `camelCase <https://en.wikipedia.org/wiki/camelCase>`_.

Type
----
To have straight forward names, you should put the type of the object in the name suffix like this:

Groupe
^^^^^^
 * **name_grp**: shoes_grp, shirt_grp, ...
 * **composedName_grp**: electricGuitar_grp, teaPot_grp

Mesh
^^^^
 * **name_msh**: shoes_msh, shirt_msh, ...
 * **composedName_msh**: electricGuitar_msh, teaPot_msh

Location
--------
For differentiating objects according to its location, use a prefix:

Horizontal
^^^^^^^^^^
 * **r_name** for right: r_shoes_grp
 * **l_name** for left: l_shoes_grp
 * **c_name** for center: c_shoes_grp (supposing you have three feet)
 
Vertical
^^^^^^^^
 * **topName/highName**: highTeeth_grp
 * **bottomName/lowName**: lowTeeth_msh

**Example**

 * l_highLashes_msh
 * r_brow_msh
 * eyelashes_msh_grp
 * highTeeth_msh

These nomenclatures are recommendation, it make the setupper work easier and may make scripts run correctly.
