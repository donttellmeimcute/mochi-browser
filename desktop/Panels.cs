// Draw only data returned by Blood. Page-supplied HTML never enters a browser UI renderer.
using System;
using System.Drawing;
using System.Windows.Forms;

namespace Mochi {
    internal sealed partial class ChromeSurface {
        void DrawPanel(Graphics g) {
            bool reader = sheet.name == "reader";
            int width = Math.Min(W - 64,reader ? 802 : 666);
            int x = (W-width)/2, y = (H<600 ? 116 : 130) - scroll.Value;
            int page = Math.Max(1,H-98);
            int left=x+30, inner=width-60;
            int bottom = LayoutPanel(g, left, y+90, inner, false);
            int full = bottom-y+26;
            int total = full + (H<600 ? 36 : 64);
            scroll.Minimum=0;
            scroll.Maximum=Math.Max(total,page)-1;
            scroll.SmallChange=40;
            scroll.LargeChange=page;
            if (scroll.Value>Math.Max(0,total-page)) scroll.Value=Math.Max(0,total-page);
            scroll.Visible=total>page;
            // Avoid a path taller than the GDI surface for long reading sessions.
            int top=Math.Max(-50,y);
            int below=Math.Min(H+50,y+full);
            if (below > top) {
                Round(g,x,top+4,width,below-top,29,0xF4CFDC);
                Round(g,x,top,width,below-top,29,0xFFFCFE,0xF3BFD4);
            }
            if (y+86>98) {
                Round(g,left,y+23,44,44,15,Soft);
                IconAt(g,sheet.icon,left+10,y+33,24,1);
                TextAt(g,sheet.title,left+55,y+14,inner-110,62,reader?21:23,Ink,true);
                Tool(g,left+inner-34,y+28,"x","Cerrar (Esc)",sheet.name=="error" ? "home" : "panel");
            }
            LayoutPanel(g,left,y+90,inner,true);
            hits.RemoveAll(h=>h.area.Bottom<=98);
        }
        int LayoutPanel(Graphics g, int x, int y, int w, bool draw) {
            if (sheet.name=="reader") {
                foreach (var block in blocks) {
                    bool heading=block.role=="heading", quote=block.role=="quote";
                    string text=(block.role=="item" ? "•   " : "")+block.text;
                    if (heading) y+=9;
                    if (quote) y+=4;
                    var f=Typeface(heading ? 24 : 19,heading,!heading && block.role!="code");
                    int height=Wrapped(g,text,f,x+(quote?19:1),y,w-(quote?26:2),quote ? Pink : Ink,draw);
                    if (quote && draw && y+height>98 && y<H) Rect(g,x,y,3,height,0xF687B1);
                    y+=height+18;
                }
                if (blocks.Length==0) y+=Wrapped(g,"No se encontró texto para leer.",Typeface(16),x,y,w,Muted,draw);
                return y;
            }
            foreach (var row in sheet.rows) {
                if (row.style=="note") {
                    y+=7;
                    y+=Wrapped(g,row.title,Typeface(14),x,y,w,Muted,draw)+14;
                    continue;
                }
                int h=row.style=="stats"?76:row.style=="heading"?48:row.style=="entry"?69:row.detail==""?56:70;
                if (draw && y+h>98 && y<H) PanelRow(g,row,x,y,w,h);
                y+=h;
            }
            return y;
        }
        int Wrapped(Graphics g,string text,Font font,int x,int y,int width,int color,bool draw) {
            // Break up long untrusted paragraphs before sending them to GDI+.
            if (text.Length > 3000) {
                int line=y;
                for (int i=0;i<text.Length;) {
                    int n=Math.Min(3000,text.Length-i);
                    if (i+n<text.Length && char.IsHighSurrogate(text[i+n-1])) n--;
                    line+=Wrapped(g,text.Substring(i,n),font,x,line,width,color,draw);
                    i+=n;
                }
                return line-y;
            }
            using (var format=new StringFormat()) {
                int h=(int)Math.Ceiling(g.MeasureString(text,font,width,format).Height)+2;
                if (draw && y+h>98 && y<H)
                    using (var brush=new SolidBrush(C(color)))
                        g.DrawString(text,font,brush,new RectangleF(x,y,width,h),format);
                return h;
            }
        }
        void PanelRow(Graphics g, Row row, int x,int y,int w,int h) {
            if (row.style=="heading") {
                var heading = row.title.StartsWith("Mochi 0.", StringComparison.Ordinal)
                    ? "Mochi " + typeof(ChromeSurface).Assembly.GetName().Version.ToString(3)
                    : row.title;
                TextAt(g,heading,x,y+9,w,h-10,15,Pink,true);
                return;
            }
            if (row.style=="stats") {
                int width=(w-12)/2;
                for(int i=0;i<2;i++) {
                    int left=x+i*(width+12);
                    Round(g,left,y+1,width,56,17,i==0?0xFFD2E3:0xE7DDFF);
                    string total=i==0?row.title:row.detail;
                    int space=Math.Max(28,(int)Math.Ceiling(g.MeasureString(total,Typeface(23,true)).Width));
                    TextAt(g,total,left+14,y+1,space+3,56,23,Ink,true);
                    TextAt(g,i==0?"Anuncios":"Rastreadores",left+space+16,y+1,width-space-20,56,14,Ink);
                }
                return;
            }
            Rect(g,x,y,w,1,0xF8DFE8);
            if (row.style=="provider" || row.style=="zoom") {
                bool zoom=row.style=="zoom";
                IconAt(g,zoom ? "globe":"search",x+3,y+h/2-10,20,1);
                TextAt(g,row.title,x+34,y,w-384,h,15,Ink,true);
                string[] values = zoom ? new[]{"-","0","+"} : new[]{"ddg","google","brave"};
                string[] names = zoom ? new[]{"−",row.value,"+"} : new[]{"DuckDuckGo","Google","Brave"};
                int pos=x+w-(zoom?184:295);
                for(int i=0;i<3;i++) {
                    int size=zoom ? (i==1 ? 70 : 48) : (i==0?112:82);
                    bool on=!zoom && row.value==values[i];
                    ButtonAt(g,pos,y+h/2-17,size,34,names[i],row.style,values[i],0,on?Rose:Soft,on?Pink:0xFFCEE0);
                    TextAt(g,names[i],pos,y+h/2-17,size,34,zoom&&i!=1?18:13,on?White:Pink,true,true);
                    pos+=size+8;
                }
                return;
            }
            int extra=row.style=="entry"?(row.@checked?84:44):row.style=="toggle"?64:row.cmd!=""?38:6;
            if (row.cmd!="") ButtonAt(g,x-5,y+3,w+10-extra+(row.style=="entry"?0:extra),h-6,
                row.style=="entry"?row.value:row.title,row.cmd,row.value,0,-1,0xFFF0F6);
            if (row.icon!="") IconAt(g,row.icon,x+4,y+h/2-10,20,1);
            int offset=row.icon=="" ? 0 : 35;
            int area=w-offset-extra;
            if (row.detail!="") {
                TextAt(g,row.title,x+offset,y+10,area,25,15,Ink,true);
                TextAt(g,row.detail,x+offset,y+34,area,25,13,Muted);
            } else TextAt(g,row.title,x+offset,y,area,h,15,Ink,true);
            int right=x+w;
            if (row.style=="toggle") {
                Round(g,right-44,y+h/2-12,44,24,12,row.@checked?Rose:0xE2CFDB);
                Round(g,right-(row.@checked?22:41),y+h/2-9,18,18,9,White);
            } else if (row.style=="entry") {
                Tool(g,right-(row.@checked?75:35),y+h/2-17,"plus","Abrir en otra pestaña","popup",row.value);
                if (row.@checked) Tool(g,right-35,y+h/2-17,"x","Quitar de favoritos","unstar",row.value);
            } else if (row.cmd!="") IconAt(g,"forward",right-26,y+h/2-10,20,1);
        }
    }
}
