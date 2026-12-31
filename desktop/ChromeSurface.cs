// Native UI for the Blood session. Do not create a renderer for the browser's
// own controls: the first frame, tabs, bookmarks and settings all work offline.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace Mochi {
    internal sealed partial class ChromeSurface : Control {
        [DllImport("user32.dll", CharSet=CharSet.Unicode)]
        static extern IntPtr SendMessage(IntPtr hWnd, int message, IntPtr w, string text);
        [DllImport("user32.dll")]
        static extern uint GetDpiForWindow(IntPtr handle);

        internal readonly TextBox address = new TextBox();
        internal readonly TextBox search = new TextBox();
        readonly VScrollBar scroll = new VScrollBar { Visible=false, TabStop=false };
        readonly ToolTip tips = new ToolTip { ShowAlways=true, InitialDelay=550, ReshowDelay=180 };
        readonly Timer timer = new Timer { Interval=2600 };
        readonly Bitmap atlas;
        readonly Dictionary<int,Font> fonts = new Dictionary<int,Font>();
        readonly Action<string,ulong,string> send;
        readonly List<Hit> hits = new List<Hit>();
        internal State state;
        internal Sheet sheet;
        internal ReadingBlock[] blocks = new ReadingBlock[0];
        internal int HeaderHeight { get { return Px(98); } }
        internal int FrameCount;
        internal float scale = 1;
        string notice = "", hovered = "", pressed = "", keyboard = "";
        int firstTab = 0, dragStart = -1;
        ulong dragTab;
        int W { get { return (int)(ClientSize.Width / scale); } }
        int H { get { return (int)(ClientSize.Height / scale); } }
        int Px(float n) { return (int)Math.Round(n * scale); }
        bool Home { get { return state != null && state.Current.home && sheet.name == ""; } }
        string Url { get { return state == null || state.Current.home ? "" : state.Current.address; } }
        static Color C(int rgb) { return Color.FromArgb((int)(0xFF000000u | (uint)rgb)); }
        const int Ink = 0x59344B, Muted = 0x906B7E, Pink = 0xC13370, Rose = 0xEF5991;
        const int Cream = 0xFFFAFD, Soft = 0xFFE5EF, White = 0xFFFFFF;
        static readonly string[] symbols = "back forward refresh home search star heart plus x shield sliders history book lock globe down video code print close bunny".Split(' ');
        internal ChromeSurface(Action<string,ulong,string> dispatch) {
            send = dispatch;
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer |
                ControlStyles.UserPaint | ControlStyles.ResizeRedraw | ControlStyles.Selectable, true);
            BackColor = C(0xFFF1F6);
            TabStop = true;
            Dock = DockStyle.Fill;
            BrowserWindow.Timing("decode");
            using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("atlas.png"))
            using (var image = new Bitmap(stream)) {
                // GDI+ blends premultiplied pixels directly for every icon.
                atlas = new Bitmap(image.Width,image.Height,System.Drawing.Imaging.PixelFormat.Format32bppPArgb);
                using (var paint = Graphics.FromImage(atlas)) {
                    paint.CompositingMode = CompositingMode.SourceCopy;
                    paint.DrawImageUnscaled(image,0,0);
                }
            }
            BrowserWindow.Timing("decoded");
            Configure(address, "Buscar o escribir una dirección", 0xFFF0F6);
            Configure(search, "Busca en la web o escribe una URL", White);
            Controls.Add(scroll);
            scroll.ValueChanged += delegate { Invalidate(); };
            timer.Tick += delegate { notice = ""; timer.Stop(); Invalidate(); };
        }
        void Configure(TextBox field, string hint, int bg) {
            field.AccessibleName = hint;
            field.BorderStyle = BorderStyle.None;
            field.BackColor = C(bg);
            field.ForeColor = C(Ink);
            field.MaxLength = 8192;
            field.ShortcutsEnabled = true;
            field.AutoSize = false;
            field.HandleCreated += delegate { SendMessage(field.Handle, 0x1501, new IntPtr(1), hint); };
            field.GotFocus += delegate {
                keyboard = "";
                if (field == address) field.BeginInvoke(new Action(() => { if (field.Focused) field.SelectAll(); }));
                Invalidate();
            };
            field.LostFocus += delegate { if (field == address) address.Text = Url; Invalidate(); };
            field.KeyDown += (o,e) => {
                if (e.KeyCode == Keys.Enter) {
                    e.Handled = e.SuppressKeyPress = true;
                    Submit(field);
                } else if (e.KeyCode == Keys.Escape) {
                    e.Handled = e.SuppressKeyPress = true;
                    if (field == search) search.Clear(); else address.Text = Url;
                    Focus();
                }
            };
            Controls.Add(field);
        }
        internal void Submit(TextBox field) {
            string value = field.Text.Trim();
            if (value.Length == 0) { field.Focus(); return; }
            Focus();
            send("go", 0, value);
        }
        internal void FocusAddress() { address.Focus(); address.SelectAll(); }
        internal void Display(Reply reply) {
            State previous = state;
            Sheet old = sheet;
            state = reply.state;
            sheet = reply.sheet;
            bool switched = previous == null || previous.active != state.active;
            if (switched || old.name != sheet.name) {
                scroll.Value = 0;
                hovered = pressed = keyboard = "";
                tips.SetToolTip(this, null);
                if (switched) search.Clear();
            }
            if (!address.Focused || switched) address.Text = Url;
            if (!state.Current.home) search.Clear();
            if (sheet.name != "reader") blocks = new ReadingBlock[0];
            if (state.notice != "" && (previous == null || previous.notice != state.notice)) Notify(state.notice);
            Arrange();
            Invalidate();
        }
        internal void Notify(string text) {
            notice = text;
            timer.Stop();
            timer.Start();
            Invalidate();
        }
        protected override void Dispose(bool disposing) {
            if (disposing) {
                timer.Dispose();
                tips.Dispose();
                if (atlas != null) atlas.Dispose();
                foreach (var f in fonts.Values) f.Dispose();
            }
            base.Dispose(disposing);
        }
        Font Typeface(int size, bool bold = false, bool serif = false) {
            int key = size + (bold ? 1000 : 0) + (serif ? 2000 : 0);
            Font f;
            if (!fonts.TryGetValue(key, out f)) {
                f = new Font(serif ? "Georgia" : "Segoe UI", size, bold ? FontStyle.Bold : FontStyle.Regular, GraphicsUnit.Pixel);
                fonts.Add(key, f);
            }
            return f;
        }
        protected override void OnHandleCreated(EventArgs e) {
            base.OnHandleCreated(e);
            Arrange();
        }
        protected override void OnResize(EventArgs e) {
            base.OnResize(e);
            Arrange();
        }
        int FieldLeft { get { return W < 800 ? 134 : 178; } }
        int FieldRight { get { return W - 158; } }
        bool Small { get { return H < 590; } }
        int HeroHeight { get { return Small ? 104 : H <= 700 ? 130 : Math.Min(200,(int)(H*.22)); } }
        int SearchWidth { get { return Math.Min(610, W-76); } }
        int SearchHeight { get { return H <= 700 ? 56 : 64; } }
        int SearchY { get {
            int bottom = Small ? 91 : H<=700 ? 103 : 120;
            int above = HeroHeight + (Small ? 10 : H<=700 ? 80 : 96);
            return 98 + Math.Max(6,(H - 98 - above - SearchHeight - bottom - (Small ? 40 : 55))/2) + above;
        }}
        internal void Arrange() {
            if (!IsHandleCreated || ClientSize.Width < 50 || IsDisposed || Disposing) return;
            scale = Math.Max(.65f, Math.Min(GetDpiForWindow(Handle)/96f, Math.Min(ClientSize.Width/632f, ClientSize.Height/416f)));
            address.Font = Typeface(Math.Max(10, Px(14)));
            search.Font = Typeface(Math.Max(11, Px(17)));
            int ah = address.PreferredHeight;
            int sh = search.PreferredHeight;
            address.SetBounds(Px(FieldLeft+40), Px(71)-ah/2, Math.Max(1, Px(FieldRight-FieldLeft-84)), ah);
            search.SetBounds(Px((W-SearchWidth)/2+62), Px(SearchY+SearchHeight/2)-sh/2, Px(SearchWidth-130), sh);
            search.Visible = Home;
            if (sheet == null || sheet.name == "") scroll.Visible = false;
            scroll.SetBounds(ClientSize.Width-scroll.Width, HeaderHeight, scroll.Width, Math.Max(0, ClientSize.Height-HeaderHeight));
        }
        protected override void OnPaintBackground(PaintEventArgs e) { }
        protected override void OnPaint(PaintEventArgs e) {
            var g = e.Graphics;
            g.Clear(C(Cream));
            if (state == null) return;
            BrowserWindow.Timing("paint");
            g.ScaleTransform(scale,scale);
            g.TextRenderingHint = TextRenderingHint.ClearTypeGridFit;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.InterpolationMode = InterpolationMode.HighQualityBicubic;
            hits.Clear();
            if (sheet.name != "" || Home) {
                var saved = g.Save();
                g.SetClip(new Rectangle(0,98,W+2,Math.Max(0,H-96)), CombineMode.Intersect);
                BackgroundGrid(g);
                BrowserWindow.Timing("grid");
                if (sheet.name != "") DrawPanel(g); else DrawHome(g);
                BrowserWindow.Timing("content");
                g.Restore(saved);
            } else if (state.Current.loading) {
                TextAt(g, "Cargando…", 0, H/2, W, 32, 16, Muted, false, true);
            }
            DrawBar(g);
            if (notice != "") {
                int w = Math.Min(W-60, (int)g.MeasureString(notice,Typeface(14)).Width+42);
                Round(g, (W-w)/2,6,w,34,17,0x744258);
                TextAt(g,notice,(W-w)/2+14,6,w-28,34,14,White,false,true);
            }
            FrameCount++;
            BrowserWindow.Timing("painted");
        }
        static GraphicsPath Path(float x, float y, float w, float h, float radius) {
            var p = new GraphicsPath();
            float d = Math.Max(.1f,Math.Min(Math.Min(w, h),radius*2));
            p.AddArc(x,y,d,d,180,90); p.AddArc(x+w-d,y,d,d,270,90);
            p.AddArc(x+w-d,y+h-d,d,d,0,90); p.AddArc(x,y+h-d,d,d,90,90);
            p.CloseFigure();
            return p;
        }
        void Round(Graphics g, int x,int y,int w,int h,int r,int fill,int border=-1,float pen=1) {
            if (w<=0 || h<=0) return;
            using (var p=Path(x,y,w,h,r)) {
                if (fill>=0) using(var b=new SolidBrush(C(fill))) g.FillPath(b,p);
                if (border>=0) using(var line=new Pen(C(border),pen)) g.DrawPath(line,p);
            }
        }
        void Rect(Graphics g,int x,int y,int w,int h,int rgb) {
            using(var b = new SolidBrush(C(rgb))) g.FillRectangle(b,x,y,w,h);
        }
        void TextAt(Graphics g, string text, int x,int y,int w,int h, int size, int color, bool bold=false, bool center=false) {
            if (String.IsNullOrEmpty(text) || w < 1) return;
            using (var format = new StringFormat(StringFormatFlags.NoWrap)) {
                format.Trimming = StringTrimming.EllipsisCharacter;
                format.LineAlignment = StringAlignment.Center;
                format.Alignment = center ? StringAlignment.Center : StringAlignment.Near;
                using(var b = new SolidBrush(C(color))) g.DrawString(text,Typeface(size,bold),b,new RectangleF(x,y,w,h),format);
            }
        }
        void IconAt(Graphics g, string name, int x,int y,int size,int color=0) {
            int i = Array.IndexOf(symbols,name);
            if (i < 0) return;
            g.DrawImage(atlas, new Rectangle(x,y,size,size), new Rectangle(i*64,544+color*64,64,64), GraphicsUnit.Pixel);
        }
        internal sealed class Hit {
            internal Rectangle area;
            internal string key, hint, cmd, value;
            internal ulong id;
        }
        bool ButtonAt(Graphics g,int x,int y,int w,int h,string hint,string cmd,string val="",ulong id=0,int normal=-1,int active=0xFFE1ED,int radius=11) {
            string key = cmd + ":" + val + ":" + id;
            bool focus = key == keyboard && Focused;
            bool hot = key == hovered || focus;
            if (cmd != "" && y+h>0 && y<H)
                hits.Add(new Hit {area=new Rectangle(x,y,w,h),key=key,hint=hint,cmd=cmd,value=val,id=id});
            if (normal >= 0 || (cmd != "" && hot))
                Round(g,x,y,w,h,radius,hot && cmd != "" ? (pressed==key ? 0xFBBED8 : active) : normal);
            if (focus) Round(g,x,y,w,h,radius,-1,0xDF548B,2);
            return hot;
        }
        void Tool(Graphics g,int x,int y,string icon,string hint,string cmd,string val="",bool enabled=true,int color=0,ulong id=0) {
            ButtonAt(g,x,y,34,34,hint,enabled ? cmd : "",val,id);
            IconAt(g,icon,x+7,y+7,20,color);
            if (!enabled) using(var b=new SolidBrush(Color.FromArgb(160,C(Cream)))) g.FillRectangle(b,x+6,y+6,22,22);
        }
        Hit FindHit(Point location) {
            var pt = new Point((int)(location.X/scale),(int)(location.Y/scale));
            for (int i=hits.Count-1; i>=0; i--) if (hits[i].area.Contains(pt)) return hits[i];
            return null;
        }
        void Activate(Hit h) {
            if (h.cmd == "submit") { Submit(search); return; }
            if (h.cmd == "address") { FocusAddress(); return; }
            Focus();
            if (h.cmd == "panel" && sheet.name == h.value) send("panel",0,"");
            else send(h.cmd,h.id,h.value);
        }
        protected override void OnMouseMove(MouseEventArgs e) {
            base.OnMouseMove(e);
            Hit h = FindHit(e.Location);
            string key = h==null ? "" : h.key;
            if (hovered != key) {
                hovered = key;
                Cursor = h==null ? Cursors.Default : h.cmd=="address" ? Cursors.IBeam : Cursors.Hand;
                tips.SetToolTip(this,h==null ? null : h.hint);
                Invalidate();
            }
        }
        protected override void OnMouseDown(MouseEventArgs e) {
            base.OnMouseDown(e);
            var h = FindHit(e.Location);
            if (h==null) { Focus(); return; }
            if (e.Button == MouseButtons.Middle && h.cmd=="switch") {
                send("close",h.id,""); return;
            }
            if (e.Button != MouseButtons.Left) return;
            pressed = h.key;
            dragTab = h.cmd=="switch" ? h.id : 0;
            dragStart = e.X;
            Capture = true;
            Invalidate();
        }
        protected override void OnMouseUp(MouseEventArgs e) {
            base.OnMouseUp(e);
            Hit h = FindHit(e.Location);
            if (e.Button == MouseButtons.Left && h!=null) {
                if (dragTab != 0 && (h.cmd == "switch" || h.cmd == "close") && dragTab!=h.id && Math.Abs(dragStart-e.X)>Px(5))
                    send("move", dragTab, Array.FindIndex(state.tabs,t => t.id==h.id).ToString());
                else if (pressed == h.key) Activate(h);
            }
            Capture = false;
            pressed = "";
            dragTab = 0;
            keyboard = "";
            Invalidate();
        }
        protected override void OnMouseLeave(EventArgs e) {
            base.OnMouseLeave(e);
            hovered = "";
            Invalidate();
        }
        protected override void OnMouseWheel(MouseEventArgs e) {
            if (e.Y < Px(44) && state != null && state.tabs.Length>1) {
                send(e.Delta>0 ? "prev" : "next",0,"");
            } else ShiftScroll(-e.Delta/2);
            base.OnMouseWheel(e);
        }
        void ShiftScroll(int amount) {
            if (scroll.Visible) scroll.Value = Math.Max(0, Math.Min(scroll.Maximum - scroll.LargeChange + 1, scroll.Value+amount));
        }
        protected override bool ProcessCmdKey(ref Message m, Keys keys) {
            if (state != null && Focused) {
                if (keys==Keys.Escape) {
                    if (sheet.name!="") send(sheet.name=="error" ? "home" : "panel",0,"");
                    else if (state.Current.loading) send("stop",0,"");
                    else { keyboard=""; Invalidate(); }
                    return true;
                }
                if (keys==Keys.PageUp || keys==Keys.PageDown || keys==Keys.Down || keys==Keys.Up) {
                    ShiftScroll(keys==Keys.PageUp ? -H+150 : keys==Keys.PageDown ? H-150 : keys==Keys.Down ? 36 : -36);
                    return true;
                }
                if ((keys==Keys.Return || keys==Keys.Space) && keyboard!="") {
                    var h=hits.Find(k=>k.key==keyboard);
                    if (h!=null) Activate(h);
                    return true;
                }
            }
            if ((keys==Keys.Tab || keys==(Keys.Tab|Keys.Shift)) && hits.Count>0) {
                bool back = keys!=Keys.Tab;
                if (address.Focused && Home && !back) { search.Focus(); return true; }
                if (search.Focused && back) { address.Focus(); return true; }
                int index = hits.FindIndex(h=>h.key==keyboard);
                index = index<0 && back ? hits.Count-1 : index+(back ? -1 : 1);
                if (index>=0 && index<hits.Count) {
                    Focus(); keyboard=hits[index].key; Invalidate();
                } else if (Home && back) search.Focus(); else FocusAddress();
                return true;
            }
            return base.ProcessCmdKey(ref m,keys);
        }

        void DrawBar(Graphics g) {
            Tab tab = state.Current;
            Rect(g,0,0,W+3,44,0xFDD3E4);
            Rect(g,0,44,W+3,54,Cream);
            Rect(g,0,97,W+3,1,0xF2C9D9);
            ButtonAt(g,10,5,38,36,"Inicio","home");
            IconAt(g,"bunny",15,9,29);
            int n=state.tabs.Length, avail=W-(n*110>W-190 ? 244 : 190);
            int width = Math.Max(110,Math.Min(214,avail/n));
            int count = Math.Min(n,avail/width);
            int active = Array.FindIndex(state.tabs,t=>t.id==state.active);
            firstTab = Math.Max(0, Math.Min(firstTab,n-count));
            if (active < firstTab) firstTab=active;
            else if (active>=firstTab+count) firstTab=active-count+1;
            int x=53;
            for (int i=firstTab;i<firstTab+count;i++,x+=width) {
                Tab t=state.tabs[i];
                string title = t.home ? "Nueva pestaña" : t.title;
                bool chosen=t.id==tab.id;
                ButtonAt(g,x,7,width-4,37,title,"switch","",t.id,chosen ? Cream : -1,chosen ? Cream : 0xFFEAF1,14);
                if (chosen) Rect(g,x,25,width-4,20,Cream);
                IconAt(g,t.home ? "heart" : t.loading ? "refresh" : "globe",x+12,18,16,1);
                TextAt(g,title,x+34,7,width-70,36,13,Ink,chosen);
                ButtonAt(g,x+width-42,11,30,28,"Cerrar pestaña (Ctrl+W)","close","",t.id);
                IconAt(g,"x",x+width-35,17,16);
            }
            Tool(g,x+2,7,"plus","Nueva pestaña (Ctrl+T)","new");
            if (n>count) TextAt(g,(active+1)+"/"+n,W-137,7,55,34,12,Ink,false,true);
            Tool(g,W-86,7,"history","Historial de esta sesión (Ctrl+H)","panel","history");
            Tool(g,W-47,7,"heart","Favoritos (Ctrl+B)","panel","bookmarks");
            Tool(g,15,54,"back","Atrás (Alt+←)","back","",sheet.name!="" || (tab.home ? tab.address!="" : tab.back));
            Tool(g,54,54,"forward","Adelante (Alt+→)","forward","",!tab.home && tab.forward);
            Tool(g,93,54,tab.loading && !tab.home ? "close" : "refresh",tab.loading ? "Detener" : "Recargar (Ctrl+R)",tab.loading ? "stop" : "reload","",!tab.home);
            if (W>=800) Tool(g,132,54,"home","Inicio (Alt+Inicio)","home");
            int l=FieldLeft,r=FieldRight;
            ButtonAt(g,l,52,r-l,38,"Dirección o búsqueda (Ctrl+L)","address","",0,0xFFF0F6,0xFFF0F6,19);
            if (address.Focused) Round(g,l,52,r-l,38,19,-1,0xF59FBF,2);
            IconAt(g,tab.home ? "search" : tab.address.StartsWith("https://") ? "lock" : "globe",l+14,63,16,1);
            bool saved=state.prefs.bookmarks.Any(b=>b.address==tab.address);
            if (saved) Round(g,r-36,57,28,28,14,0xFFE2AC);
            Tool(g,r-39,54,"star",saved ? "Quitar favorito" : "Guardar favorito (Ctrl+D)","star","",!tab.home,saved ? 4 : 1);
            bool paused = !tab.home && state.prefs.paused.Contains(tab.host);
            ButtonAt(g,r+10,54,54,34,"Protección de este sitio","panel","privacy",0,paused ? 0xF2E7F0 : 0xFFDFEC);
            IconAt(g,"shield",r+20,61,18,paused ? 0 : 1);
            ulong total=tab.home ? state.ads+state.trackers : tab.ads+tab.trackers;
            TextAt(g,paused ? "–" : total>99 ? "99+" : total.ToString(),r+37,54,25,34,12,Pink,true,true);
            Tool(g,W-89,54,"book","Modo lectura","read","",!tab.home && !tab.loading && tab.error=="");
            Tool(g,W-48,54,"sliders","Ajustes y herramientas","panel","settings");
            if (tab.loading && !tab.home) Rect(g,0,96,Math.Max(32,W/3),2,Rose);
        }
        void BackgroundGrid(Graphics g) {
            Rect(g,0,98,W+3,H,0xFFF4F8);
            using (var b = new SolidBrush(Color.FromArgb(49,255,194,218))) {
                for(int i=0;i<W+3;i+=44) g.FillRectangle(b,i,98,22,H);
                for(int j=98;j<H+2;j+=44) g.FillRectangle(b,0,j,W+3,22);
            }
            if (!Home) return;
            using(var b = new SolidBrush(C(Cream)))
            using(var outline = new Pen(C(White),2)) {
                for(int side=0;side<2;side++) {
                    var s=g.Save();
                    if (side==1) {g.TranslateTransform(W+1,0); g.ScaleTransform(-1,1);}
                    using(var p=new GraphicsPath()) {
                        int r=Math.Min(W/3,415), h=Small ? 90 : Math.Min(206,H/4);
                        p.AddBezier(-3,H-h,r/5,H-h,r/4,H-h*3/4,r/3,H-h*2/3);
                        p.AddBezier(r/3,H-h*2/3,r/2,H-h*4/5,r*3/5,H-h/2,r*2/3,H-h/3);
                        p.AddBezier(r*2/3,H-h/3,r*9/10,H-h/2,r,H-h/7,r*6/5,H+3);
                        p.AddLine(r*6/5,H+3,-4,H+3);
                        p.CloseFigure();
                        g.FillPath(b,p);g.DrawPath(outline,p);
                    }
                    g.Restore(s);
                }
            }
        }

        static void DrawBroadcast(Graphics g,int cx,int cy) {
            var violet = C(0x9B4BC7);
            using (var dot=new SolidBrush(violet)) g.FillEllipse(dot,cx-3,cy-3,6,6);
            using (var line=new Pen(violet,2)) {
                line.StartCap=line.EndCap=LineCap.Round;
                for (int radius=7;radius<=12;radius+=5) {
                    g.DrawArc(line,cx-radius,cy-radius,2*radius,2*radius,-46,92);
                    g.DrawArc(line,cx-radius,cy-radius,2*radius,2*radius,134,92);
                }
            }
        }
        static readonly int[] IconColors = {1,3,4,5,3,6,7};
        static readonly string[] Names = {"Favoritos","Historial","Wikipedia","YouTube","Twitch","GitHub","Privacidad"};
        static readonly string[] Icons = {"heart","history","book","video","live","code","shield"};
        static readonly int[] Gradients = {0xFFD1E2,0xE6DBFF,0xFFECBE,0xFFDFDB,0xF3D9FF,0xDCEBFE,0xD1F2E6};
        static readonly string[] Values = {"bookmarks","history","https://es.wikipedia.org/","https://www.youtube.com/","https://www.twitch.tv/","https://github.com/","privacy"};
        void DrawHome(Graphics g) {
            int y=SearchY, height=HeroHeight, width=height*520/181;
            int x=(W-SearchWidth)/2, center=W/2;
            int heroTop = y-height-(Small ? 10 : H<=700 ? 80 : 96);
            g.DrawImage(atlas,new Rectangle((Small ? center-88 : center)-width/2,heroTop,width,height),
                new Rectangle(0,0,1560,543),GraphicsUnit.Pixel);
            int logoY=Small ? heroTop+height/2 : y-(H<=700 ? 48 : 57);
            float size=Small ? 55 : H<=700 ? 63 : 73;
            using(var title=new GraphicsPath()) {
                var font=Typeface(16,true);
                title.AddString("Mochi",font.FontFamily,(int)FontStyle.Bold,size,new PointF(0,0),StringFormat.GenericTypographic);
                var bounds=title.GetBounds();
                using(var mat=new Matrix()) {
                    mat.Translate(center+(Small ? 95 : 0)-bounds.Width/2-bounds.X,logoY-bounds.Height/2-bounds.Y);
                    title.Transform(mat);
                }
                using(var line=new Pen(C(White),8) {LineJoin=LineJoin.Round})
                using(var b=new SolidBrush(C(0xEA518A))) {
                    var shadow = g.Save();
                    g.TranslateTransform(0,5);
                    using(var t=new Pen(C(0xF9B5CF),9){LineJoin=LineJoin.Round}) g.DrawPath(t,title);
                    g.Restore(shadow);
                    g.DrawPath(line,title);
                    g.FillPath(b,title);
                }
            }
            int h=SearchHeight;
            Round(g,x,y+5,SearchWidth,h,h/2,0xF4BFD1);
            Round(g,x,y,SearchWidth,h,h/2,White,search.Focused ? 0xEE76A6 : 0xF3A8C9,2);
            IconAt(g,"search",x+24,y+h/2-11,22,1);
            int d=h-18;
            int bx=x+SearchWidth-11-d;
            ButtonAt(g,bx,y+9,d,d,"Buscar o ir","submit","",0,Rose,Pink,d/2);
            IconAt(g,"forward",bx+d/2-12,y+(h-24)/2,24,2);
            int step = Math.Min(92,(W-36)/Names.Length);
            int side = Small ? 43 : H<=700 ? 49 : 55;
            int ty=y+h+(Small ? 14 : 23);
            for (int i=0;i<Names.Length;i++) {
                int cx=center+(2*i+1-Names.Length)*step/2;
                bool hot=ButtonAt(g,cx-step/2+3,ty-6,step-6,side+39,Names[i],Values[i].StartsWith("https://",StringComparison.Ordinal) ? "link" : "panel",Values[i],0,-1,0xFFEDF4,15);
                int top=ty-(hot ? 4 : 0);
                int left=cx-side/2;
                Round(g,left,top+4,side,side,17,0xF6BED1);
                Round(g,left,top,side,side,17,Gradients[i],White,3);
                if (Icons[i]=="live") DrawBroadcast(g,cx,top+side/2);
                else IconAt(g,Icons[i],cx-13,top+side/2-13,26,IconColors[i]);
                TextAt(g,Names[i],cx-step/2,ty+side+(Small ? 2 : 8),step,23,13,0x78475E,true,true);
            }
            int sw=385, sh=Small ? 30 : 36;
            int sx=center-sw/2, sy=H-sh-(Small ? 7 : 16);
            ButtonAt(g,sx,sy,sw,sh,"Ver protección","panel","privacy",0,Cream,Soft,18);
            Round(g,sx,sy,sw,sh,18,-1,0xF6C9DC);
            IconAt(g,"shield",sx+18,sy+sh/2-9,18,1);
            string summary = !state.prefs.ads && !state.prefs.trackers ? "Filtro de red desactivado" :
                state.ads+" anuncios · "+state.trackers+" rastreadores";
            TextAt(g,summary,sx+38,sy,184,sh,13,Ink,false,true);
            Rect(g,sx+228,sy+8,1,sh-16,0xF3C3D5);
            IconAt(g,"print",sx+242,sy+sh/2-9,18,1);
            TextAt(g,state.prefs.fingerprint ? "Huella variable" : "Huella normal",sx+266,sy,114,sh,13,Ink);
        }
    }
}
