

REM ---------------------------------------------------------------------------
REM %1 = 1er parametre de commande. Pour donner des droit a juste un seul dossier.
REm %2 = 2éme parametre de commande. Pour donner les droit au sous-dossier du reste des dossiers.
REM
REM Supprime tout et donne les droit au Grp "Domain Admins" et GG-Arcueil-Tech
icacls "%1" /inheritance:r /grant:r "Domain Admins":(OI)(CI)(F)
icacls "%1" /inheritance:r /grant:r GG-Arcueil-Tech:(OI)(CI)(F)

REM Donne les droit au Grp GG-Arcueil-Utilisateurs (en lecture) en suppriment les droit au sous-dossier + fichier
icacls "%1" /grant:r GG-Arcueil-Utilisateurs:(RX,WD,AD)

REM Donne les droit au Grp GG-Arcueil-Utilisateurs (en tout sauf modification de droit) sur les Sous-dossier + fichier.
icacls "%1" /grant:r GG-Arcueil-Utilisateurs:(OI)(CI)(IO)(M,DC) /T

REM Donne droit normal au Grp GG-Arcueil-Utilisateurs (en tout sauf modification de droit) sur le Dossier + Sous-Dossier + Fichier.
Rem icacls "%2" /grant:r GG-Arcueil-Utilisateurs:(OI)(CI)(M,DC) /T
Rem icacls "%2" /grant:r "Domain Admins":(OI)(CI)(F) /T
Rem icacls "%2" /grant:r GG-Arcueil-Tech:(OI)(CI)(F) /T

Rem Normalement pas besion de cela !
REM icacls "Q:\testeToto\Bob1" /grant:r "Domain Admins":(OI)(CI)(F) /T
REM icacls "Q:\testeToto\Bob1" /grant:r GG-Arcueil-Tech:(OI)(CI)(F) /T

