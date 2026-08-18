const { app, BrowserWindow } = require('electron')
const path = require('node:path')
function createWindow(){const window=new BrowserWindow({width:1280,height:800,minWidth:1024,minHeight:700,webPreferences:{preload:path.join(__dirname,'preload.cjs'),contextIsolation:true,nodeIntegration:false,sandbox:true}});const url=process.env.PHARMAIQ_WEB_URL||'http://localhost:5173';window.loadURL(url)}
app.whenReady().then(()=>{createWindow();app.on('activate',()=>{if(BrowserWindow.getAllWindows().length===0)createWindow()})});app.on('window-all-closed',()=>{if(process.platform!=='darwin')app.quit()})
