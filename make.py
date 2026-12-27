import AppKit as A
im=A.NSImage.alloc().initWithSize_((900,300)); im.lockFocus(); A.NSColor.whiteColor().set(); A.NSRectFill(((0,0),(900,300)))
A.NSString.stringWithString_("Invoice 4711 你好").drawAtPoint_withAttributes_((60,110),{A.NSFontAttributeName:A.NSFont.systemFontOfSize_(72)}); im.unlockFocus()
A.NSBitmapImageRep.imageRepWithData_(im.TIFFRepresentation()).representationUsingType_properties_(A.NSBitmapImageFileTypePNG,{}).writeToFile_atomically_("scan.png",True)
