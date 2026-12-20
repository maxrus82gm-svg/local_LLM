"""Save only an owned Electron window's pixels via PrintWindow."""
import ctypes as c
from ctypes import wintypes as w
import zlib, struct
from tray_windows import user,require,owner,wait,windows
import time
gdi=c.WinDLL('gdi32')
gdi.CreateCompatibleDC.argtypes=[w.HDC]
gdi.CreateCompatibleDC.restype=w.HDC
gdi.CreateDIBSection.argtypes=[w.HDC,c.c_void_p,w.UINT,c.c_void_p,w.HANDLE,w.DWORD]
gdi.CreateDIBSection.restype=w.HBITMAP
gdi.SelectObject.argtypes=[w.HDC,w.HANDLE]
gdi.SelectObject.restype=w.HANDLE
gdi.DeleteObject.argtypes=[w.HANDLE]
gdi.DeleteDC.argtypes=[w.HDC]
user.PrintWindow.argtypes=[w.HWND,w.HDC,w.UINT]
user.GetWindowRect.argtypes=[w.HWND,c.POINTER(w.RECT)]
def capture(app,h,file):
    require(app.running() and owner(h)==app.pid,'Invalid capture target')
    rect=w.RECT()
    require(user.GetWindowRect(h,c.byref(rect)),'Rect')
    width,height=rect.right-rect.left,rect.bottom-rect.top
    assert 20<width<6000 and 20<height<4200
    dc=gdi.CreateCompatibleDC(None)
    pixels=c.c_void_p()
    stride=width*4
    info=struct.pack('<IiiHHIIiiII',40,width,-height,1,32,0,0,0,0,0,0)
    dib=gdi.CreateDIBSection(dc,info,0,c.byref(pixels),None,0)
    old=gdi.SelectObject(dc,dib)
    try:
        require(dib and pixels.value and user.PrintWindow(h,dc,2),'No pixels')
        gdi.GdiFlush()
        raw=c.string_at(pixels,stride*height)
    finally:
        gdi.SelectObject(dc,old)
        gdi.DeleteObject(dib)
        gdi.DeleteDC(dc)
    def chunk(name,data):return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data))
    data=bytearray()
    for y in range(height):
        bgra=raw[y*stride:y*stride+stride]
        row=bytearray(width*3)
        row[0::3],row[1::3],row[2::3]=bgra[2::4],bgra[1::4],bgra[0::4]
        data.append(0)
        data+=row
    require(len(set(data))>10,'Empty capture')
    with file.open('xb') as f:
        f.write(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(data))+chunk(b'IEND',b''))
def capture_menu(app,file):
    app.notify(0x204)
    hwnd=wait(lambda:next((h for h,cls,_,v in windows(app.pid) if v and h!=app.hwnd and cls=='Chrome_WidgetWin_1' and h==user.GetForegroundWindow()),None),'menu screenshot')
    time.sleep(.35)
    capture(app,hwnd,file)
    app.post(hwnd,0x100,27,1)
    wait(lambda:not user.IsWindowVisible(hwnd),'close screenshot menu')
