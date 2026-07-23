const { contextBridge } = require('electron')
contextBridge.exposeInMainWorld('pharmaiq',{platform:process.platform,version:'0.1.0'})
