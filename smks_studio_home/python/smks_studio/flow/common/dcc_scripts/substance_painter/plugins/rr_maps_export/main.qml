// Default includes, to acces Qt/QML
// and Substance Painter APIs
import QtQuick 2.7
import Painter 1.0

// Root object for the plugin
PainterPlugin
{
	// Disable update and server settings
	// since we don't need them
	tickIntervalMS: -1 // Disabled Tick
	jsonServerPort: -1 // Disabled JSON server

	// Implement the OnCompleted function
	// This event is used to build the UI
	// once the plugin as been loaded by Substance Painter
	Component.onCompleted:
	{
		// Create a toolbar button
		var InterfaceButton = alg.ui.addToolBarWidget("toolbar.qml");

		// Connect the function to the button

		if( InterfaceButton )
		{
			InterfaceButton.clicked.connect( setExportPath );
		}

	}

	function setExportPath(){
			// Q:\RRSpecial\ASSETS\CHARS\*********\Surfacing\WORKS ----> répertoire source
			// Q:\RRSpecial\ASSETS\CHARS\*********\Surfacing\OUTPUTS\********_Textures\hi ----> répertoire destination

			//Path Source of Substance Painter file
			var SourceFileSpp = alg.fileIO.urlToLocalFile( alg.project.url() );
			var fileParts = SourceFileSpp.replace('\\', '/').split('/');
			var sourceRoot = fileParts.slice(0, 4).join('/');
			var sourceDir = fileParts.slice(0, -1).join('/');
			var sourceBasename = fileParts[fileParts.length-1];
			var sourceWithoutExt = sourceBasename.split('.').slice(0, -1).join('.');

			alg.log.info("Chemin source : " + SourceFileSpp);
			alg.log.info("Nom Fichier : " + sourceBasename);
			alg.log.info("Nom Fichier : " + sourceWithoutExt);
			alg.log.info("Nom du Dossier : " + sourceDir + " " + sourceRoot);

			var asset_name = sourceWithoutExt.split('-');// Erase 'Tech-surfacing_textures'
		    asset_name = asset_name[0];
			asset_name = asset_name.slice(3, asset_name.length);
			alg.log.info("Nom Asset : " + asset_name);

			var destinationExport = sourceRoot + '/' + asset_name +"/Surfacing/OUTPUTS/" + asset_name + "_Textures/hi";
			alg.log.info(destinationExport);
			alg.mapexport.exportDocumentMaps("RR_SPECIAL", destinationExport, "png");
	}
}