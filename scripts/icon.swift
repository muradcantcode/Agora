import AppKit
let svg = try Data(contentsOf:URL(fileURLWithPath:"web/mark.svg"))
let image = NSImage(data:svg)!
for base in [16,32,128,256,512] {
    for scale in [1,2] {
        let n = base*scale
        let bitmap = NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:n,pixelsHigh:n,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
        let context = NSGraphicsContext(bitmapImageRep:bitmap)!
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = context
        context.cgContext.scaleBy(x:CGFloat(n)/1024,y:CGFloat(n)/1024)
        NSColor(red:0.96,green:0.98,blue:0.96,alpha:1).setFill()
        NSBezierPath(roundedRect:NSRect(x:65,y:65,width:894,height:894),xRadius:205,yRadius:205).fill()
        image.draw(in:NSRect(x:118,y:115,width:788,height:788))
        context.flushGraphics()
        NSGraphicsContext.restoreGraphicsState()
        let file = ".build/Agora.iconset/icon_\(base)x\(base)" + (scale==2 ? "@2x" : "") + ".png"
        try bitmap.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:file))
    }
}
