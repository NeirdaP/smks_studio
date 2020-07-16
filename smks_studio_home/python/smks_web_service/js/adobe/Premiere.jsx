if(typeof(smks_context)=='undefined')
	smks_context={};

if(typeof(extend)=='undefined')
    function extend(obj, src) {
        for (var key in src) {
            if (src.hasOwnProperty(key)) obj[key] = src[key];
        }
        return obj;
    }

extend(smks_context, {
    run : function() {
    
    	/**********  Replace below sample code with your own JSX code  **********/
        var appName;	    
	    appName = "Hello Premiere from Web";
        alert(appName);
        /************************************************************************/
        
        return appName;
    },
    on_loaded : function() {
    },
    import_files: function(oid) {

    }
});

