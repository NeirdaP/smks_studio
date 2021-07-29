// Default includes, to acces Qt/QML
// and Substance Painter APIs
import QtQuick 2.7
import Painter 1.0
import "parameters.js" as Parameters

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
			var destinationExport = Parameters.export_path;
			var project = Parameters.project;
			const words = destinationExport.split('/');
			alg.log.info(destinationExport);

			alg.mapexport.exportDocumentMaps(project, destinationExport, "png");
	}
}