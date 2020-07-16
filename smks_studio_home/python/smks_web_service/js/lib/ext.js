CSInterface = parent.CSInterface;

function extend(obj, src) {
    for (var key in src) {
        if (src.hasOwnProperty(key)) obj[key] = src[key];
    }
    return obj;
}

function print_event(event) {
    console.log(event);
} 

function onLoad() {
    var csInterface = new CSInterface();
    
    var appName = csInterface.hostEnvironment.appName;
    
    loadJSX();

    updateThemeWithAppSkinInfo(csInterface.hostEnvironment.appSkinInfo);
    // Update the color of the panel when the theme color of the product changed.
    csInterface.addEventListener(CSInterface.THEME_COLOR_CHANGED_EVENT, onAppThemeColorChanged);

    var extScript = "smks_context.on_loaded()";
	evalScript(extScript);
}



/**
 * Update the theme with the AppSkinInfo retrieved from the host product.
 */
function updateThemeWithAppSkinInfo(appSkinInfo) {
	
    //Update the background color of the panel
	var panelBackgroundColor = appSkinInfo.panelBackgroundColor.color;
	var bg_color_value = "rgb(" + Math.round(panelBackgroundColor.red) + ", " + Math.round(panelBackgroundColor.green) + ", " + Math.round(panelBackgroundColor.blue) + ")"
    document.body.bgColor = bg_color_value;
        
    var styleId = "ppstyle";
    
    var csInterface = new CSInterface();
	var appName = csInterface.hostEnvironment.appName;
    
    if(appName == "PHXS"){
	    addRule(styleId, "button, select, input[type=button], input[type=submit]", "border-radius:10px;");
	}
	if(appName == "PHXS" || appName == "PPRO" || appName == "PRLD") {
		////////////////////////////////////////////////////////////////////////////////////////////////
		// NOTE: Below theme related code are only suitable for Photoshop.                            //
		// If you want to achieve same effect on other products please make your own changes here.    //
		////////////////////////////////////////////////////////////////////////////////////////////////
		
	    
	    var background_propery = "background: " + bg_color_value + ";";
	    
	    var isPanelThemeLight = panelBackgroundColor.red > 127;
	    var fontColor, disabledFontColor;
	    var borderProperties;
	    var inputBackgroundColor;
		
		fgColor = toHex(reverseColor(panelBackgroundColor));
		fontColor = "color: " + fgColor + ";";
        borderProperties = "border-color: " + fgColor + ";";

	    if(isPanelThemeLight) {
	    	disabledFontColor = "color:" + toHex(panelBackgroundColor, -70) + ";";
	    	inputBackgroundColor = toHex(panelBackgroundColor, 54) + ";";
	    } else {
	    	disabledFontColor = "color:" + toHex(panelBackgroundColor, -30) + ";";
	    	inputBackgroundColor = toHex(panelBackgroundColor, -20) + ";";
	    }
	    
	    //Update the default text style with pp values
		addRule(styleId, "body", background_propery);
	    addRule(styleId, "*", "font-size:" + appSkinInfo.baseFontSize + "px;" + fontColor + "background-color:" + toHex(panelBackgroundColor) + ";");
	    addRule(styleId, "button, select, input[type=text], input[type=button], input[type=submit]", borderProperties);
	    addRule(styleId, "button, select, input[type=button], input[type=submit]", background_propery);
	    addRule(styleId, "[disabled]", disabledFontColor);
	    addRule(styleId, "input[type=text]", "background-color: " + inputBackgroundColor) + ";";


	} else {
		// For AI, ID and FL use old implementation	
		addRule(styleId, ".default", "font-size:" + appSkinInfo.baseFontSize + "px" + "; color:" + reverseColor(panelBackgroundColor) + "; background-color:" + toHex(panelBackgroundColor, 20));
	    addRule(styleId, "button", "border-color: " + toHex(panelBgColor, -50));
	}
}

function addRule(stylesheetId, selector, rule) {
    var stylesheet = document.getElementById(stylesheetId);
    
    if (stylesheet) {
        stylesheet = stylesheet.sheet;
           if( stylesheet.addRule ){
               stylesheet.addRule(selector, rule);
           } else if( stylesheet.insertRule ){
               stylesheet.insertRule(selector + ' { ' + rule + ' }', stylesheet.cssRules.length);
           }
    }
}


function reverseColor(color) {
	return {red:Math.round(Math.abs(255-color.red)), green:Math.round(Math.abs(255-color.green)),
		 blue:Math.round(Math.abs(255-color.blue)), alpha: color.alpha};
}

/**
 * Convert the Color object to string in hexadecimal format;
 */
function toHex(color, delta) {
    function computeValue(value, delta) {
        var computedValue = !isNaN(delta) ? value + delta : value;
        if (computedValue < 0) {
            computedValue = 0;
        } else if (computedValue > 255) {
            computedValue = 255;
        }

        computedValue = computedValue.toString(16);
        return computedValue.length == 1 ? "0" + computedValue : computedValue;
    }

    var hex = "";
    if (color) {
        with (color) {
             hex = computeValue(red, delta) + computeValue(green, delta) + computeValue(blue, delta);
        };
    }
    return "#" + hex;
}

function onAppThemeColorChanged(event) {
    // Should get a latest HostEnvironment object from application.
    var skinInfo = JSON.parse(window.__adobe_cep__.getHostEnvironment()).appSkinInfo;
    // Gets the style information such as color info from the skinInfo, 
    // and redraw all UI controls of your extension according to the style info.
    updateThemeWithAppSkinInfo(skinInfo);
} 



    
/**
 * Load JSX file into the scripting context of the product. All the jsx files in 
 * folder [ExtensionRoot]/jsx will be loaded. 
 */
function loadJSX() {
    var csInterface = new CSInterface();
    var extensionRoot = service.directory + "/js/adobe";
    console.log(extensionRoot);
    csInterface.evalScript('$._ext.evalFiles("' + extensionRoot + '")');
}

function evalScript(script, callback) {
    new CSInterface().evalScript(script, callback);
}

function run_in_adobe(function_name) {
    var extScript = "smks_context." + function_name + "()";
    console.log(extScript);
    evalScript(extScript);
}

