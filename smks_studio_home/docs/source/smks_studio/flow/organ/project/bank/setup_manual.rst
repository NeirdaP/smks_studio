Le rigging fait suite à la vérification et à la livraison d'une scène de Mod  VALID (validée) par la personne en charge du modelling.
Il se fait dans la Scène de Setup, accessible via Kabaret.

Scène de Setup
^^^^^^^^^^^^^^
Commence par initialiser la scène de setup:

.. image:: /images/setup_init.png

Utilise de préférence l’initialisation avec référence vers la scène de Mod (Initialize With Mod Ref).
Cela permettra à la personne en charge du modeling de continuer à mettre à jour la scène de mod en modifiant
les UVs par exemple, en parallèle du setup.

Tâche toutefois de te tenir informé de toutes les modifications faites sur la scène de mod, car elles peuvent avoir un
impact destructeur sur ton travail dans la scène de Setup si elles sont trop radicales
(changement d'échelle du personnage ou renumbering d'un mesh par exemple).

Si cela arrive, il faudra temporairement re-valider la précédente version de la mod,
afin de retrouver un état stable de ta scène de Setup et ainsi pouvoir
sauvegarder toutes les informations sensibles qui sautent lors de la mise à jour
(export des skin weights dans un mesh tampon ou un système de particules avec yzWeightsTool par exemple)
avant de remettre à jour avec la nouvelle version.
Tu peux ensuite ouvrir la scène de Setup dans Maya, à l'aide du bouton "Open in Maya".

Une fois la scène ouverte, vérifie que l'outliner contient ce genre d'arborescence:

 * mod:msh_grp
 * mod:<asset_name>_BKSN : mod:Veggi_BKSN, mod:Angry_BKSN

.. image:: /images/setup_scene.png

.. seealso:: La nomenclature est primordiale au bon déroulement du travail en équipe. Please check the :doc:`./nomenclature` page

Tools
^^^^^
Le Framework de Rigging est constitué de deux menus d'outils appelés "amMenu" (MEL) et "__Rig__" (Python).
De nombreux outils y sont disponibles pour faciliter le rigging en général.

 * __Rig__ > Rigging > Rigging Panel
 * amMenu > Rigging > Rigging Tools

.. image:: /images/setup_tools_example.png


Rigging de props
################

Les props sont riggés en fonction des besoins et sont en général "actorisés", à l'aide de l'outil d'actorisation.

Rigging de personnage
#####################
Les personnages sont riggés à l'aide de l'autorig de Supamonks appelé Automonk.

Automonk
^^^^^^^^
Il est accessible par le menu amMenu:

 * amMenu > Rigging > AutoMonk
 * __Rig__ > Rigging > Automonk

Placement du Body Template
##########################

.. figure:: /images/body_template.png
   :align: right
   :figwidth: 40%

La première étape de l'utilisation de l'Automonk consiste à générer le bodyTemplate et à en placer les sphères
appelées "Guides") dans le modèle. Cette étape permet de contraindre la création d'un squelette de base,
contraint par les guides et relativement propre pour la suite des événements.

*Note*: Par défaut seul un demi template est généré et tout membre qui comporte un côté (side) sera réfléchi en miroir, lors de la génération du rig à moins qu'un Guide Flag ne lui spécifie le contraire.

Tout d'abord, choisis le Preset à l'aide du Menu "Presets" tout en haut de l'interface parmi ces choix:

 * Biped
 * Quadruped
 * Insect
 * Arachnid
 * From Scene

Dans l'onglet "Body Template" de l'interface de l'AutoMonk, règle le nombre "Amount" de membre de chaque sorte
prédéfinie dont tu as besoin (nombre de bras, de jambes) ou règle cette valeur à 0 pour désactiver la génération
de ce type de membre.

Ces membres (appelés "Limbs") serons parentés entre eux par ordre de préférence
(le bras enfant de la clavicule si elle existe, sinon de la colonne si elle existe, sinon du root).

Le mode "From Scene" permet de régler automatiquement les différents sliders en fonction d'un
body Template déjà présent dans la scène, après détection du nombre de jambes, de bras,
de pieds présents sur ce Body Template.


Cas particulier
###############
Dans le cas de mon personnage, qui n'a que 4 doigts à chaque main, je désactive le metacarpalRing et le fingerRing
qui ne me seront d'aucune utilité, en réglant leur Amount à 0.


Ajout de nouveaux membres (limbs)
#################################

Rename Body Part
****************

.. figure:: /images/automonk.png
   :align: right
   :figwidth: 40%

Il est possible d'ajouter des membres en plus de ceux créés par défaut, à l'aide de la rubrique *Add Body Part* de l'onglet
*Body Template Editing*.

Il est vivement conseillé d'utiliser cette méthode, plutôt que de les rajouter à la main par la suite. Cela permet de ne
pas avoir à tout recommencer en cas de régénération du rig après mise à jour du Body Template (ré-ajustement de
l'épaule ou des yeux après une première génération par exemple).

Reparent Body Part
******************

Add Body Part
*************

Lock / Unlock Guides
********************

Add / Remove Guide Flags
************************

Les "guide flags" permettent de modifier le comportement de l'autorig, lors de la génération du rig.

 * Add noFk flag: désactive la création de contrôleurs Forward Kinematics (FK)
 * Add noMirror flag: désactive le mirroring par défaut des membres non centraux
 * Add amIk flag: active le rigging Ik de ce limb lor de la génération du rig
 * Add amRibbon flag: active la création d'un ribbon sur ce limb lors de la génération
 * Add amAim flag: active la création d'un contrôleur de visée lors de la génération

Reorient Template Joints
************************

Les joints de limbs ne comportant qu'un seul segment (comme les métacarpes et la clavicule, par défaut) ne sont pas orientés.
Cet outil permet de définir leur orientation avant la génération du rig. Il suffit de sélectionner l'objet vers lequel
tu souhaites que le joint pointe (le long de son axe X), puis sélectionner le joint que tu veux orienter,
et enfin un objet Up pertinent pour orienter le roll du joint.

Convert to Base Joints
**********************
Ce bouton permet de faire disparaître les guides pour ne laisser que les joints guidés, libres de toute contrainte.


Génération du Rig
#################
Attention, cette étape est irréversible et il est vivement conseillé de sauvegarder et publier la version du
Body Template au préalable!
Une fois le BodyTemplate prêt, génère le rig à l'aide du bouton "autoMonk" dans l'onglet "Rig Generation".


Import du rig facial
^^^^^^^^^^^^^^^^^^^^
Tu peux utiliser l'interface file_ui pour importer la scène de facial de l'asset.

Déclinaison de personnage
^^^^^^^^^^^^^^^^^^^^^^^^^
Tu peux utiliser l'interface amPublishDeclination_UI pour décliner un asset en différents
sous-assets dont certaines propriétés seraient communes et d'autre varieraient d'une déclinaison
à l'autre (ajout de différents costumes, changement de couleurs, variation légère du design par blendshapes, etc...).
