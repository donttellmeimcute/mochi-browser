#if os(macOS)
import AppKit
import SwiftUI

// Draw the wallpaper with AppKit. SwiftUI Canvas can abort on Intel Macs
// whose virtual GPU does not advertise a Metal target architecture.
private final class CheckView: NSView {
    override var isFlipped: Bool { true }
    override var isOpaque: Bool { true }
    override func hitTest(_ point: NSPoint) -> NSView? { nil }

    override func draw(_ dirtyRect: NSRect) {
        let width = bounds.width, height = bounds.height
        let cream = NSColor(srgbRed:1,green:0.973,blue:0.985,alpha:1)
        cream.setFill()
        // A cache redraw may invalidate the whole window, including the bar.
        NSBezierPath(rect:bounds).addClip()
        NSBezierPath(rect:bounds).fill()
        NSColor(srgbRed:1,green:0.68,blue:0.79,alpha:0.15).setFill()
        for n in stride(from:CGFloat(0),to:width,by:40) {
            NSBezierPath(rect:NSRect(x:n,y:0,width:20,height:height)).fill()
        }
        for n in stride(from:CGFloat(0),to:height,by:40) {
            NSBezierPath(rect:NSRect(x:0,y:n,width:width,height:20)).fill()
        }
        cream.setFill()
        let radius = min(height/3.5,width/4)
        for corner in [CGFloat(0),width] {
            for j in 0..<5 {
                let x = corner + (corner==0 ? 1 : -1) * CGFloat(j) * radius * 0.77
                let y = height + radius * (0.39+CGFloat(j)*0.13)
                NSBezierPath(ovalIn:NSRect(x:x-radius,y:y-radius,width:radius*2,height:radius*2)).fill()
            }
        }
    }
}

/// The window is at least 730 points wide, enough for all six shortcuts.
/// Keep the text field and the buttons alive when only the filter status changes.
struct DesktopHome: NSViewRepresentable {
    let browser: Browser
    let links: [(String,String,String,Color)]
    let status: String

    func makeNSView(context: Context) -> HomeSurface {
        HomeSurface(browser:browser, links:links)
    }
    func updateNSView(_ view: HomeSurface, context: Context) {
        view.update(status)
    }
}

private let berry = NSColor(srgbRed:0.79,green:0.15,blue:0.39,alpha:1)
private let plum = NSColor(srgbRed:0.36,green:0.19,blue:0.29,alpha:1)

private func pill(_ rect: NSRect,_ radius: CGFloat,_ color: NSColor) {
    color.setFill()
    NSBezierPath(roundedRect:rect,xRadius:radius,yRadius:radius).fill()
}

private func roundedFont(_ size: CGFloat,_ weight: NSFont.Weight) -> NSFont {
    let font = NSFont.systemFont(ofSize:size,weight:weight)
    if let descriptor = font.fontDescriptor.withDesign(.rounded) {
        return NSFont(descriptor:descriptor,size:size) ?? font
    }
    return font
}

private func symbol(_ name: String,_ size: CGFloat,_ color: NSColor) -> NSImage? {
    let dual = name == "play.rectangle.fill" || name == "checkmark.shield.fill"
    let config = NSImage.SymbolConfiguration(pointSize:size,weight:.semibold)
        .applying(.init(paletteColors:dual ? [.white,color] : [color]))
    return NSImage(systemSymbolName:name,accessibilityDescription:nil)?.withSymbolConfiguration(config)
}

private func icon(_ image: NSImage?,_ x: CGFloat,_ y: CGFloat) {
    guard let image else { return }
    let r = NSRect(x:round(x-image.size.width/2),y:round(y-image.size.height/2),
                   width:image.size.width,height:image.size.height)
    image.draw(in:r,from:.zero,operation:.sourceOver,fraction:1,respectFlipped:true,hints:nil)
}

private func caption(_ text: String,_ font: NSFont,_ color: NSColor,_ x: CGFloat,_ top: CGFloat) {
    let attributes: [NSAttributedString.Key:Any] = [.font:font,.foregroundColor:color]
    let label = text as NSString
    let left = round(x-label.size(withAttributes:attributes).width/2)
    label.draw(at:NSPoint(x:left,y:top),withAttributes:attributes)
}

private final class Tile: NSButton {
    enum Style { case go, shortcut, protection }
    var style: Style = .shortcut
    var tint = berry
    var glyph: NSImage?
    override var isFlipped: Bool { true }

    override func draw(_ rect: NSRect) {
        let center = bounds.midX
        let down = isHighlighted ? CGFloat(2) : 0
        switch style {
        case .go:
            pill(bounds.insetBy(dx:down/2,dy:down/2),18,berry)
            icon(glyph,center,bounds.midY)
        case .shortcut:
            let box = NSRect(x:center-26,y:2+down,width:52,height:52)
            pill(box.offsetBy(dx:0,dy:3),18,berry.withAlphaComponent(0.12))
            pill(box,18,.white)
            pill(box.insetBy(dx:3,dy:3),15,tint.withAlphaComponent(isHighlighted ? 0.29 : 0.14))
            icon(glyph,center,box.midY)
            caption(title,roundedFont(13,.semibold),plum,center,60+down)
        case .protection:
            pill(bounds,18,NSColor.white.withAlphaComponent(isHighlighted ? 0.7 : 0.95))
            let font = NSFont.systemFont(ofSize:13,weight:.semibold)
            let width = (title as NSString).size(withAttributes:[.font:font]).width
            icon(glyph,center-width/2-7,18)
            caption(title,font,berry,center+11,10)
        }
    }
}

final class HomeSurface: NSView, NSTextFieldDelegate {
    override var isFlipped: Bool { true }
    private static let mascot = (try? Engine.resource("mascot.png")).flatMap { NSImage(data:$0) }
    private let glass = symbol("magnifyingglass",15,berry)
    private let field = NSTextField()
    private let go = Tile()
    private let protection = Tile()
    private var buttons = [Tile]()
    private let destinations: [String]
    private let browser: Browser
    private let checks = CheckView()
    private var search = NSRect.zero
    private var top: CGFloat = 0
    private var artHeight: CGFloat = 0
    private var editing = false

    init(browser: Browser,links: [(String,String,String,Color)]) {
        self.browser = browser
        destinations = links.map { $0.2 }
        super.init(frame:.zero)
        clipsToBounds = true
        checks.clipsToBounds = true
        addSubview(checks)
        let foreground = HomeArt()
        foreground.owner = self
        foreground.autoresizingMask = [.width,.height]
        addSubview(foreground)
        field.isBezeled = false
        field.drawsBackground = false
        field.usesSingleLineMode = true
        field.cell?.isScrollable = true
        field.focusRingType = .none
        field.font = NSFont.systemFont(ofSize:17)
        field.textColor = plum
        field.placeholderAttributedString = NSAttributedString(string:"Buscar o escribir una URL",
            attributes:[.font:NSFont.systemFont(ofSize:17),
                        .foregroundColor:NSColor(srgbRed:0.53,green:0.39,blue:0.47,alpha:1)])
        field.setAccessibilityLabel("Buscar o escribir una URL")
        field.setAccessibilityIdentifier("start-search")
        field.target = self
        field.action = #selector(submit)
        field.cell?.sendsActionOnEndEditing = false
        field.delegate = self
        addSubview(field)
        func attach(_ button: Tile,_ name: String,_ image: NSImage?,_ action: Selector) {
            button.title = name
            button.glyph = image
            button.isBordered = false
            button.setAccessibilityLabel(name)
            button.setButtonType(.momentaryPushIn)
            button.focusRingType = .exterior
            button.target = self
            button.action = action
            addSubview(button)
        }
        go.style = .go
        attach(go,"Ir",symbol("arrow.right",16,.white),#selector(submit))
        for (index, link) in links.enumerated() {
            let button = Tile()
            button.tint = NSColor(link.3)
            button.tag = index
            button.setAccessibilityIdentifier("shortcut-"+String(index))
            attach(button,link.0,symbol(link.1,21,button.tint),#selector(choose(_:)))
            buttons.append(button)
        }
        protection.style = .protection
        attach(protection,"Privacidad",symbol("checkmark.shield",13,berry),#selector(privacy))
        setAccessibilityLabel("Inicio de Mochi")
    }
    required init?(coder: NSCoder) { nil }

    private final class HomeArt: NSView {
        weak var owner: HomeSurface?
        override var isFlipped: Bool { true }
        override func hitTest(_ point: NSPoint) -> NSView? { nil }
        override func draw(_ rect: NSRect) { owner?.paint() }
    }

    override func layout() {
        super.layout()
        checks.frame = bounds
        subviews.first { $0 is HomeArt }?.frame = bounds
        let mid = round(bounds.midX)
        artHeight = min(138,max(60,bounds.height-354))
        top = max(5,round((bounds.height-artHeight-306)/2))
        search = NSRect(x:mid-305,y:top+artHeight+84,width:610,height:57)
        field.frame = NSRect(x:search.minX+43,y:search.midY-12,width:500,height:25)
        go.frame = NSRect(x:search.maxX-46,y:search.midY-18,width:36,height:36)
        for (i,button) in buttons.enumerated() {
            button.frame = NSRect(x:mid-312+CGFloat(i)*104,y:search.maxY+18,width:104,height:82)
        }
        protection.frame = NSRect(x:mid-118,y:search.maxY+117,width:236,height:36)
        invalidateArt()
    }

    private func invalidateArt() {
        subviews.first { $0 is HomeArt }?.needsDisplay = true
    }
    private func paint() {
        let mid = round(bounds.midX)
        let w = artHeight * 1560 / 543
        let rect = NSRect(x:mid-w/2,y:top,width:w,height:artHeight)
        Self.mascot?.draw(in:rect,from:.zero,operation:.sourceOver,fraction:1,respectFlipped:true,hints:nil)
        let type = roundedFont(58,.black)
        caption("Mochi",type,.white,mid,rect.maxY-1)
        caption("Mochi",type,NSColor(srgbRed:0.92,green:0.26,blue:0.51,alpha:1),mid,rect.maxY-5)
        pill(search.offsetBy(dx:0,dy:4),29,berry.withAlphaComponent(0.12))
        pill(search,29,berry.withAlphaComponent(editing ? 0.95 : 0.51))
        pill(search.insetBy(dx:1.5,dy:1.5),27,.white)
        icon(glass,search.minX+24,search.midY)
    }

    func update(_ status: String) {
        if !editing && field.stringValue != browser.query { field.stringValue = browser.query }
        if protection.title != status {
            protection.title = status
            protection.setAccessibilityLabel(status)
            protection.setAccessibilityIdentifier(browser.ready ? "rules-ready" : "rules-loading")
            protection.needsDisplay = true
        }
    }
    func controlTextDidBeginEditing(_ notification: Notification) { editing = true; invalidateArt() }
    func controlTextDidEndEditing(_ notification: Notification) { editing = false; invalidateArt() }
    func controlTextDidChange(_ notification: Notification) { browser.query = field.stringValue }
    @objc private func submit() {
        let text = field.stringValue.trimmingCharacters(in:.whitespacesAndNewlines)
        if !text.isEmpty { browser.send("go",text) }
    }
    @objc private func choose(_ button: NSButton) {
        let target = destinations[button.tag]
        browser.send(target.hasPrefix("https:") ? "link" : "panel",target)
    }
    @objc private func privacy() { browser.send("panel","privacy") }
}

/// Only shown for a single empty tab. All page navigation and multi-tab
/// controls continue to use the regular tab strip, menus and address model.
final class EmptyTabControls: NSView, NSTextFieldDelegate {
    private let browser: Browser
    private let field = NSTextField()
    private var editing = false
    private let settings = NSButton()
    private let clear = NSButton()
    private let heart = symbol("heart.fill",13,berry)
    override var isFlipped: Bool { true }
    override var isOpaque: Bool { true }
    override var intrinsicContentSize: NSSize { NSSize(width:NSView.noIntrinsicMetric,height:99) }

    init(_ browser: Browser) {
        self.browser = browser
        super.init(frame:.zero)
        func button(_ item: NSButton,_ icon: String,_ label: String,_ action: Selector?,
                    _ x: CGFloat,_ y: CGFloat,_ size: CGFloat,_ color: NSColor = plum) {
            item.isBordered = false
            item.title = label
            item.imagePosition = .imageOnly
            item.setButtonType(.momentaryPushIn)
            item.image = symbol(icon,size,color)
            item.frame = NSRect(x:x,y:y,width:36,height:36)
            item.setAccessibilityLabel(label)
            item.toolTip = label
            item.target = self
            item.action = action
            item.isEnabled = action != nil
            addSubview(item)
        }
        button(NSButton(),"xmark","Cerrar pestaña",#selector(closeTab),164,5,11)
        button(NSButton(),"plus","Nueva pestaña",#selector(newTab),209,5,15)
        button(NSButton(),"chevron.left","Atrás",nil,8,54,16)
        button(NSButton(),"chevron.right","Adelante",nil,46,54,16)
        button(NSButton(),"house","Inicio",#selector(home),84,54,17)
        button(NSButton(),"checkmark.shield","Protección",#selector(privacy),122,54,17,berry)
        button(settings,"slider.horizontal.3","Ajustes",#selector(preferences),0,54,17)
        button(clear,"xmark.circle.fill","Borrar dirección",#selector(clearAddress),0,54,15,berry)
        clear.isHidden = true
        field.drawsBackground = false
        field.isBezeled = false
        field.usesSingleLineMode = true
        field.cell?.isScrollable = true
        field.cell?.sendsActionOnEndEditing = false
        field.focusRingType = .none
        field.font = NSFont.systemFont(ofSize:15)
        field.textColor = plum
        field.placeholderAttributedString = NSAttributedString(string:"Buscar o escribir URL",
            attributes:[.font:NSFont.systemFont(ofSize:15),
                        .foregroundColor:NSColor(srgbRed:0.49,green:0.33,blue:0.41,alpha:1)])
        field.setAccessibilityIdentifier("address")
        field.setAccessibilityLabel("Barra de direcciones")
        field.delegate = self
        field.target = self
        field.action = #selector(submit)
        addSubview(field)
        NotificationCenter.default.addObserver(self,selector:#selector(focus(_:)),name:.focusMochi,object:nil)
    }
    required init?(coder: NSCoder) { nil }
    override func layout() {
        super.layout()
        settings.frame.origin.x = bounds.width - 46
        clear.frame.origin.x = bounds.width - 92
        field.frame = NSRect(x:178,y:61,width:max(50,bounds.width-(clear.isHidden ? 246 : 274)),height:23)
    }
    override func draw(_ rect: NSRect) {
        let milk = NSColor(srgbRed:1,green:0.973,blue:0.985,alpha:1)
        milk.setFill()
        bounds.fill()
        NSColor(srgbRed:1,green:0.89,blue:0.93,alpha:1).setFill()
        NSRect(x:0,y:0,width:bounds.width,height:46).fill()
        pill(NSRect(x:10,y:6,width:192,height:34),17,milk)
        icon(heart,32,23)
        caption("Nueva pestaña",roundedFont(13,.medium),plum,102,15)
        let slot = NSRect(x:161,y:53,width:bounds.width-214,height:38)
        if editing { pill(slot.insetBy(dx:-1,dy:-1),20,berry) }
        pill(slot,19,NSColor(srgbRed:1,green:0.92,blue:0.95,alpha:1))
    }
    func sync() {
        if (!editing || !browser.editing) && field.stringValue != browser.address {
            field.stringValue = browser.address
        }
        let empty = field.stringValue.isEmpty
        if clear.isHidden != empty { clear.isHidden = empty; needsLayout = true }
    }
    func controlTextDidBeginEditing(_ notification: Notification) {
        editing = true
        browser.editing = true
        needsDisplay = true
    }
    func controlTextDidChange(_ notification: Notification) {
        browser.editing = true
        browser.address = field.stringValue
        sync()
    }
    func controlTextDidEndEditing(_ notification: Notification) {
        editing = false
        browser.editing = false
        needsDisplay = true
    }
    @objc private func focus(_ note: Notification) {
        guard let window else { return }
        window.makeFirstResponder(field)
        field.selectText(nil)
    }
    @objc private func clearAddress() {
        field.stringValue = ""
        browser.address = ""
        sync()
        window?.makeFirstResponder(field)
    }
    @objc private func closeTab() { browser.send("close") }
    @objc private func newTab() { browser.send("new") }
    @objc private func home() { browser.send("home") }
    @objc private func privacy() { browser.send("panel","privacy") }
    @objc private func preferences() { browser.send("panel","settings") }
    @objc private func submit() {
        let text = field.stringValue.trimmingCharacters(in:.whitespacesAndNewlines)
        if !text.isEmpty { browser.send("go",text) }
    }
}
#endif
