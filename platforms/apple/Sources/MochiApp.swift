import SwiftUI
import WebKit

private let rose = Color(red:0.80,green:0.17,blue:0.41)
private let blush = Color(red:1,green:0.89,blue:0.93)
private let milk = Color(red:1,green:0.973,blue:0.985)
private let ink = Color(red:0.36,green:0.19,blue:0.29)
private let secondaryInk = Color(red:0.47,green:0.32,blue:0.41)

#if os(macOS)
struct WebPage: NSViewRepresentable {
    let web: WKWebView
    func makeNSView(context: Context) -> WKWebView { web }
    func updateNSView(_ nsView: WKWebView,context: Context) {}
}
#else
struct WebPage: UIViewRepresentable {
    let web: WKWebView
    func makeUIView(context: Context) -> WKWebView { web }
    func updateUIView(_ uiView: WKWebView,context: Context) {}
}
#endif

#if os(macOS)
// Draw the wallpaper with AppKit. SwiftUI Canvas can abort on Intel Macs
// whose virtual GPU does not advertise a Metal target architecture.
final class CheckView: NSView {
    override var isFlipped: Bool { true }
    override var isOpaque: Bool { true }
    override func hitTest(_ point: NSPoint) -> NSView? { nil }

    override func draw(_ dirtyRect: NSRect) {
        let width = bounds.width, height = bounds.height
        let cream = NSColor(srgbRed:1,green:0.973,blue:0.985,alpha:1)
        cream.setFill()
        NSBezierPath(rect:dirtyRect).fill()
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

struct Wallpaper: NSViewRepresentable {
    func makeNSView(context: Context) -> CheckView { CheckView(frame:.zero) }
    func updateNSView(_ view: CheckView,context: Context) {}
}
#else
// The background only changes size on layout. UIKit retains the bitmap
// across text entry and filter updates, and redraws it after rotation.
private final class PhoneChecks: UIView {
    override func draw(_ rect: CGRect) {
        guard let ctx = UIGraphicsGetCurrentContext() else { return }
        let cream = UIColor(red:1,green:0.973,blue:0.985,alpha:1).cgColor
        let w = bounds.width, h = bounds.height
        ctx.setFillColor(cream)
        ctx.fill(rect)
        ctx.setFillColor(UIColor(red:1,green:0.68,blue:0.79,alpha:0.15).cgColor)
        for x in stride(from:CGFloat(0),to:w,by:40) { ctx.fill(CGRect(x:x,y:0,width:20,height:h)) }
        for y in stride(from:CGFloat(0),to:h,by:40) { ctx.fill(CGRect(x:0,y:y,width:w,height:20)) }
        ctx.setFillColor(cream)
        let r = min(h/3.5,w/4)
        for corner in [CGFloat(0),w] {
            for j in 0..<5 {
                let x = corner + (corner == 0 ? 1 : -1) * CGFloat(j) * r * 0.77
                let y = h + r * (0.39 + CGFloat(j)*0.13)
                ctx.fillEllipse(in:CGRect(x:x-r,y:y-r,width:r*2,height:r*2))
            }
        }
    }
}

struct Wallpaper: UIViewRepresentable {
    func makeUIView(context: Context) -> UIView {
        let view = PhoneChecks()
        view.isOpaque = true
        view.contentMode = .redraw
        view.isUserInteractionEnabled = false
        return view
    }
    func updateUIView(_ view: UIView,context: Context) {}
}
#endif

struct Brand: View {
    #if os(macOS)
    private static let image = (try? Engine.resource("mascot.png")).flatMap { NSImage(data:$0) }
    #else
    private static let image = (try? Engine.resource("mascot.png")).flatMap { UIImage(data:$0) }
    #endif

    var body: some View {
        VStack(spacing:-4) {
            if let art = Self.image {
                #if os(macOS)
                Image(nsImage:art).resizable().scaledToFit()
                #else
                Image(uiImage:art).resizable().scaledToFit()
                #endif
            }
            Text("Mochi").font(.system(size:58,weight:.black,design:.rounded))
                .foregroundStyle(Color(red:0.92,green:0.26,blue:0.51)).shadow(color:.white,radius:1,y:4)
        }.frame(maxWidth:395).accessibilityElement(children:.ignore).accessibilityLabel("Mochi")
    }
}

struct Home: View {
    @ObservedObject var browser: Browser
    let links: [(String,String,String,Color)] = [
        ("YouTube","play.rectangle.fill","https://www.youtube.com/",.red),
        ("Twitch","dot.radiowaves.left.and.right","https://www.twitch.tv/",.purple),
        ("Wikipedia","book.closed.fill","https://es.wikipedia.org/",.orange),
        ("Favoritos","heart.fill","bookmarks",rose),
        ("Historial","clock.arrow.circlepath","history",.indigo),
        ("Privacidad","checkmark.shield.fill","privacy",.teal)
    ]
    var body: some View {
        GeometryReader { geo in
            ScrollView {
                VStack(spacing:22) {
                    Brand()
                    HStack(spacing:12) {
                        Image(systemName:"magnifyingglass").foregroundStyle(rose)
                        TextField("Buscar o escribir una URL",text:$browser.query)
                            .textFieldStyle(.plain).font(.system(size:17))
                            .accessibilityIdentifier("start-search")
                            #if os(iOS)
                            .textInputAutocapitalization(.never).keyboardType(.webSearch).submitLabel(.go)
                            #endif
                            .autocorrectionDisabled().onSubmit(submit)
                        Button(action:submit) {
                            Image(systemName:"arrow.right").font(.system(size:16,weight:.bold))
                                .frame(width:36,height:36).foregroundStyle(.white).background(rose,in:Circle())
                        }.buttonStyle(.plain).accessibilityLabel("Ir")
                    }
                    .padding(.leading,18).padding(.trailing,10).frame(height:57)
                    .background(.white,in:Capsule()).overlay(Capsule().stroke(rose.opacity(0.5),lineWidth:1.5))
                    .shadow(color:rose.opacity(0.15),radius:1,y:4).frame(maxWidth:610)
                    let columns = geo.size.width < 660 ? 3 : 6
                    LazyVGrid(columns:Array(repeating:GridItem(.flexible()),count:columns),spacing:20) {
                        ForEach(links.indices,id:\.self) { i in
                            let link = links[i]
                            Button {
                                browser.send(link.2.hasPrefix("https:") ? "link" : "panel",link.2)
                            } label: {
                                VStack(spacing:6) {
                                    Image(systemName:link.1)
                                        .font(.system(size:21,weight:.medium))
                                        .frame(width:49,height:49).foregroundStyle(link.3)
                                        .background(link.3.opacity(0.16),in:RoundedRectangle(cornerRadius:17))
                                        .background(.white,in:RoundedRectangle(cornerRadius:17))
                                        .overlay(RoundedRectangle(cornerRadius:17).stroke(.white,lineWidth:3))
                                        .shadow(color:rose.opacity(0.12),radius:1,y:3)
                                    Text(link.0).font(.system(size:13,weight:.semibold,design:.rounded))
                                        .lineLimit(1).minimumScaleFactor(0.8)
                                }.frame(maxWidth:.infinity)
                            }.buttonStyle(.plain).accessibilityIdentifier("shortcut-"+String(i))
                        }
                    }.frame(maxWidth:columns==6 ? 620 : 365)
                    Button {
                        browser.send("panel","privacy")
                    } label: {
                        Label(status,systemImage:"checkmark.shield")
                            .font(.system(size:13,weight:.semibold))
                            .foregroundStyle(rose).padding(.horizontal,17).padding(.vertical,10)
                            .background(.white.opacity(0.9),in:Capsule())
                    }.buttonStyle(.plain).accessibilityIdentifier(browser.ready ? "rules-ready":"rules-loading")
                }
                .padding(.horizontal,21).padding(.vertical,22).frame(maxWidth:.infinity)
                .frame(minHeight:geo.size.height)
            }.background(Wallpaper())
        }
    }
    private var status: String {
        if browser.filterError { return "Revisar protección" }
        if !browser.ready { return "Preparando protección…" }
        if browser.total==0 { return "Filtros en pausa" }
        return "\(browser.total) reglas de WebKit"
    }
    private func submit() {
        if !browser.query.trimmingCharacters(in:.whitespacesAndNewlines).isEmpty { browser.send("go",browser.query) }
    }
}

struct Tool: View {
    let symbol: String
    let title: String
    var active = false
    var run: () -> Void
    init(_ symbol: String,_ title: String, active: Bool = false, action: @escaping () -> Void) {
        self.symbol=symbol
        self.title=title
        self.active=active
        run=action
    }
    var body: some View {
        Button(action:run) {
            Image(systemName:symbol).font(.system(size:18,weight:.semibold))
                .foregroundStyle(active ? rose : ink)
                .frame(width:38,height:42).contentShape(Rectangle())
        }
        .buttonStyle(.plain).accessibilityLabel(title).help(title)
    }
}

struct Address: View {
    @ObservedObject var browser: Browser
    let tab: Tab
    @FocusState private var focused: Bool
    var body: some View {
        HStack(spacing:4) {
            Tool("checkmark.shield","Protección",active:true) { browser.send("panel","privacy") }
            HStack(spacing:6) {
                if !focused && !tab.home {
                    Image(systemName:tab.address.hasPrefix("https://") ? "lock" : "globe")
                        .font(.caption).foregroundStyle(rose)
                }
                TextField("Buscar o escribir URL",text:$browser.address)
                    .font(.system(size:16)).textFieldStyle(.plain).focused($focused)
                    .autocorrectionDisabled().accessibilityIdentifier("address")
                    #if os(iOS)
                    .textInputAutocapitalization(.never).keyboardType(.webSearch).submitLabel(.go)
                    #else
                    .onReceive(NotificationCenter.default.publisher(for: .focusMochi)) { _ in focused=true }
                    #endif
                    .onSubmit {
                        let value=browser.address
                        focused=false
                        if !value.isEmpty { browser.send("go",value) }
                    }
                    .onChange(of:focused) { _, selected in
                        browser.editing=selected
                        if !selected { browser.address=tab.home ? "" : tab.address }
                    }
                if focused {
                    Tool("xmark.circle.fill","Borrar dirección") { browser.address="" }
                } else if !tab.home {
                    Tool(tab.loading ? "xmark" : "arrow.clockwise",tab.loading ? "Detener" : "Recargar") {
                        browser.send(tab.loading ? "stop" : "reload")
                    }
                }
            }
            .padding(.leading,14).frame(height:39).background(blush.opacity(0.7),in:Capsule())
            if !tab.home && !focused {
                let starred=browser.reply?.state.prefs.bookmarks.contains { $0.address==tab.address } == true
                Tool(starred ? "star.fill" : "star","Guardar en favoritos",active:starred) { browser.send("star") }
            }
            #if os(iOS)
            if focused {
                Button("OK") { focused=false }.buttonStyle(.plain).padding(.horizontal,4)
            }
            #endif
        }
    }
}

struct TabStrip: View {
    @ObservedObject var browser: Browser
    let session: Session
    var body: some View {
        ScrollViewReader { proxy in
            ScrollView(.horizontal,showsIndicators:false) {
                HStack(spacing:5) {
                    ForEach(session.tabs) { tab in
                        HStack(spacing:3) {
                            Button { browser.send("switch",id:tab.id) } label: {
                                Label(tab.home ? "Nueva pestaña" : tab.title,
                                      systemImage:tab.home ? "heart" : "globe")
                                    .lineLimit(1).frame(width:143,height:33,alignment:.leading)
                                    .contentShape(Rectangle())
                            }.buttonStyle(.plain)
                            Button { browser.send("close",id:tab.id) } label: {
                                Image(systemName:"xmark").frame(width:25,height:30)
                            }.buttonStyle(.plain).accessibilityLabel("Cerrar pestaña")
                        }.padding(.leading,13).padding(.trailing,3)
                        .background(tab.id==session.active ? milk : Color.white.opacity(0.29),in:Capsule())
                        .id(tab.id)
                    }
                    Tool("plus","Nueva pestaña") { browser.send("new") }
                }.padding(.horizontal,10)
            }.onChange(of:session.active) { _, id in proxy.scrollTo(id) }
        }.background(blush)
    }
}

struct Details: View {
    @ObservedObject var browser: Browser
    let dialog: Browser.Dialog
    var body: some View {
        VStack(spacing:0) {
            HStack {
                Text(title).font(.system(size:22,weight:.bold,design:.rounded))
                    .lineLimit(1).frame(maxWidth:.infinity,alignment:.leading)
                Tool("xmark","Cerrar") { browser.dismissPanel() }
            }.padding(.horizontal,18).padding(.vertical,10).background(blush)
            ScrollView {
                VStack(alignment:.leading,spacing:14) {
                    if dialog == .tabs, let state=browser.reply?.state {
                        Button { browser.send("new") } label: {
                            Label("Nueva pestaña",systemImage:"plus")
                        }.buttonStyle(.borderedProminent)
                        ForEach(state.tabs) { tab in
                            HStack {
                                Button { browser.send("switch",id:tab.id) } label: {
                                    VStack(alignment:.leading,spacing:4) {
                                        Text(tab.home ? "Nueva pestaña" : tab.title).font(.headline)
                                        if !tab.home { Text(tab.host).font(.caption) }
                                    }.frame(maxWidth:.infinity,alignment:.leading)
                                }.buttonStyle(.plain)
                                Tool("xmark","Cerrar pestaña") { browser.send("close",id:tab.id) }
                            }.padding(.horizontal,12).padding(.vertical,5)
                            .background(state.active==tab.id ? blush : .white,in:RoundedRectangle(cornerRadius:16))
                        }
                        if state.can_restore {
                            Button("Reabrir última pestaña") { browser.send("restore") }
                        }
                    } else if let sheet = browser.reply?.sheet {
                        if sheet.name == "reader" {
                            if browser.article.isEmpty { Text("No se encontró texto para leer.") }
                            ForEach(browser.article.indices,id:\.self) { index in
                                let block = browser.article[index]
                                Text((block.role=="item" ? "•  " : "")+block.text)
                                    .font(block.role=="heading" ? .title2.bold() : .system(size:19,design:.serif))
                                    .foregroundStyle(block.role=="quote" ? rose : ink).textSelection(.enabled)
                            }
                        } else {
                            ForEach(sheet.rows.indices,id:\.self) { index in row(sheet.rows[index]) }
                        }
                    }
                }.frame(maxWidth:.infinity,alignment:.leading).padding(20)
            }
        }
        .foregroundStyle(ink).background(milk).tint(rose)
        #if os(macOS)
        .frame(width:590,height:590)
        #else
        .presentationDragIndicator(.visible)
        #endif
    }

    var title: String {
        if dialog == .tabs { return "Pestañas" }
        return browser.reply?.sheet.title ?? "Mochi"
    }

    @ViewBuilder func row(_ item: Item) -> some View {
        switch item.style {
        case "toggle":
            Toggle(isOn:Binding(get:{item.checked},set:{_ in browser.send("toggle",item.value)})) {
                VStack(alignment:.leading,spacing:5) {
                    Text(item.title).font(.headline)
                    Text(item.detail).font(.footnote).foregroundStyle(secondaryInk)
                }
            }.toggleStyle(.switch)
            Divider()
        case "stats":
            Label("\(browser.installed) de \(browser.total) reglas de WebKit listas",systemImage:"checkmark.shield")
                .font(.subheadline.weight(.semibold)).foregroundStyle(rose)
            if browser.filterError { Button("Reintentar") { browser.retryFilters() } }
        case "provider":
            Picker("Buscador",selection:Binding(get:{item.value},set:{ browser.send("provider",$0) })) {
                Text("DuckDuckGo").tag("ddg")
                Text("Google").tag("google")
                Text("Brave").tag("brave")
            }.pickerStyle(.segmented).labelsHidden()
        case "zoom":
            HStack {
                Text("Tamaño de página").font(.headline)
                Spacer()
                Button("−") { browser.send("zoom","-") }
                Button(item.value) { browser.send("zoom","0") }
                Button("+") { browser.send("zoom","+") }
            }.buttonStyle(.bordered)
        case "heading":
            if item.title.hasPrefix("Mochi 0.") {
                Text("Mochi · WebKit").font(.headline).foregroundStyle(rose)
            } else if item.title != "Atajos" {
                Text(item.title).font(.headline).foregroundStyle(rose)
            }
        case "note":
            if item.title.contains("WebView2") {
                Text("Navegación temporal con WebKit y núcleo Blood. Mochi conserva los favoritos y las preferencias.")
                    .font(.footnote).foregroundStyle(secondaryInk)
                Link("Código y licencias", destination:URL(string:"https://github.com/donttellmeimcute/mochi-browser")!)
            } else if item.title.contains("reglas de red locales") {
                Text("El filtro puede ser detectable. Las lecturas de imagen pueden variar.")
                    .font(.footnote).foregroundStyle(secondaryInk)
            } else if !item.title.hasPrefix("Bloqueos en ") {
                Text(item.title).font(.subheadline).foregroundStyle(secondaryInk)
            }
        default:
            if !item.cmd.isEmpty && item.cmd != "downloads" {
                HStack(spacing:10) {
                    Button { browser.send(item.cmd,item.value) } label:{
                        VStack(alignment:.leading,spacing:5) {
                            Text(item.title).fontWeight(.semibold).lineLimit(2)
                            if !item.detail.isEmpty {
                                Text(item.detail).font(.caption).lineLimit(2).foregroundStyle(secondaryInk)
                            }
                        }.frame(maxWidth:.infinity,alignment:.leading).contentShape(Rectangle())
                    }.buttonStyle(.plain)
                    if item.style=="entry" && item.checked {
                        Tool("trash","Quitar favorito") { browser.send("unstar",item.value) }
                    } else {
                        Image(systemName:"chevron.right").font(.caption).foregroundStyle(secondaryInk)
                    }
                }.padding(13).background(.white,in:RoundedRectangle(cornerRadius:14))
            }
        }
    }
}

extension Notification.Name {
    static let focusMochi = Notification.Name("Mochi.FocusAddress")
}

struct MainView: View {
    @ObservedObject var browser: Browser
    @State private var find = ""
    var body: some View {
        ZStack(alignment:.top) {
            if let session=browser.reply?.state,let tab=session.selected {
                VStack(spacing:0) {
                    #if os(macOS)
                    TabStrip(browser:browser,session:session)
                    HStack(spacing:1) {
                        navigation(tab)
                        Address(browser:browser,tab:tab)
                        menus(tab)
                    }.padding(.horizontal,10).padding(.vertical,5)
                    #else
                    Address(browser:browser,tab:tab).padding(.horizontal,6).padding(.vertical,4)
                    #endif
                    if browser.findVisible {
                        HStack {
                            TextField("Buscar en la página",text:$find).onSubmit { browser.find(find) }
                            Tool("chevron.up","Anterior") { browser.find(find,backwards:true) }
                            Tool("chevron.down","Siguiente") { browser.find(find) }
                            Tool("xmark","Cerrar búsqueda") { browser.findVisible=false }
                        }.padding(.horizontal,12)
                    }
                    if !browser.ready && browser.total>0 {
                        ProgressView(value:Double(browser.installed),total:Double(browser.total))
                            .progressViewStyle(.linear).tint(rose)
                    } else if tab.loading { ProgressView().progressViewStyle(.linear).tint(rose) }
                    else { Divider() }
                    Group {
                        if tab.home { Home(browser:browser) }
                        else if let web = browser.activePage {
                            WebPage(web:web).id(tab.id)
                        } else {
                            VStack(spacing:18) {
                                Brand()
                                if browser.filterError {
                                    Text("No se pudieron cargar los filtros.")
                                    Button("Reintentar") { browser.retryFilters() }.buttonStyle(.bordered)
                                } else {
                                    ProgressView("Preparando protección…")
                                }
                            }.padding()
                        }
                    }.frame(maxWidth:.infinity,maxHeight:.infinity)
                    #if os(iOS)
                    Divider()
                    HStack(spacing:0) {
                        navigation(tab)
                        Spacer()
                        Tool("plus","Nueva pestaña") { browser.send("new") }
                        Spacer()
                        Tool("square.on.square","Pestañas") { browser.selectedDialog = .tabs }
                        Spacer()
                        menus(tab)
                    }.padding(.horizontal,12).padding(.vertical,3)
                    #endif
                }
            } else {
                ContentUnavailableView("No se pudo iniciar Mochi",systemImage:"exclamationmark.triangle",
                                       description:Text(browser.fatalMessage))
            }
            if !browser.toast.isEmpty {
                Text(browser.toast).font(.callout).foregroundStyle(.white)
                    .padding(.horizontal,15).padding(.vertical,10)
                    .background(ink.opacity(0.94),in:Capsule()).padding(12).allowsHitTesting(false)
            }
        }.background(milk).tint(rose).foregroundStyle(ink).preferredColorScheme(.light)
        .onAppear { browser.prepareIfNeeded() }
        .sheet(item:$browser.selectedDialog,onDismiss: {
            if browser.selectedDialog == nil,let sheet=browser.reply?.sheet,!sheet.name.isEmpty {
                browser.dismissPanel()
            }
        }) { dlg in Details(browser:browser,dialog:dlg) }
        #if os(macOS)
        .frame(minWidth:730,minHeight:540)
        #endif
    }

    @ViewBuilder func navigation(_ tab: Tab) -> some View {
        Tool("chevron.left","Atrás") { browser.send("back") }
            .disabled(!tab.back && !(tab.home && !tab.address.isEmpty))
        Tool("chevron.right","Adelante") { browser.send("forward") }.disabled(!tab.forward || tab.home)
        Tool("house","Inicio") { browser.send("home") }
    }
    @ViewBuilder func menus(_ tab: Tab) -> some View {
        if !tab.home {
            Tool("book","Lector") { browser.send("read") }
        }
        Tool("slider.horizontal.3","Ajustes") { browser.send("panel","settings") }
    }
}

@main
struct MochiApp: App {
    @StateObject private var browser=Browser()
    var body: some Scene {
        #if os(macOS)
        Window("Mochi",id:"main") {
            MainView(browser:browser)
        }.defaultSize(width:1140,height:760)
        .commands {
            CommandGroup(replacing:.newItem) {
                Button("Nueva pestaña") { browser.send("new") }.keyboardShortcut("t")
                Button("Reabrir pestaña") { browser.send("restore") }.keyboardShortcut("t",modifiers:[.command,.shift])
                Button("Cerrar pestaña") { browser.send("close") }.keyboardShortcut("w",modifiers:[.command,.shift])
            }
            CommandMenu("Navegación") {
                Button("Escribir dirección") {
                    NotificationCenter.default.post(name:.focusMochi,object:nil)
                }.keyboardShortcut("l")
                Button("Recargar") { browser.send("reload") }.keyboardShortcut("r")
                Button("Buscar en la página") { browser.send("find") }.keyboardShortcut("f")
                Button("Guardar favorito") { browser.send("star") }.keyboardShortcut("d")
                Button("Historial") { browser.send("panel","history") }.keyboardShortcut("y")
                Button("Favoritos") { browser.send("panel","bookmarks") }.keyboardShortcut("b",modifiers:[.command,.shift])
                Button("Protección") { browser.send("panel","privacy") }.keyboardShortcut("p",modifiers:[.command,.shift])
            }
        }
        #else
        WindowGroup { MainView(browser:browser) }
        #endif
    }
}
