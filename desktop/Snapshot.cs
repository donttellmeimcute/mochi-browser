using System;
using System.IO;
using System.Text;

namespace Mochi {
    // M1 is a sequence of netstrings. The byte count makes data such as
    // translated titles, quotes and delimiters unambiguous. See snapshot.blood.
    internal sealed class Snapshot {
        byte[] bytes;
        int pos;
        static readonly UTF8Encoding Utf8 = new UTF8Encoding(false,true);
        static InvalidDataException Invalid() { return new InvalidDataException("Respuesta de la interfaz no válida."); }
        int Length() {
            int n=0, start=pos;
            while (pos<bytes.Length && bytes[pos]>='0' && bytes[pos]<='9') {
                if (pos-start>=8) throw Invalid();
                n=n*10+(bytes[pos++]-'0');
            }
            if (pos==start || pos>=bytes.Length || bytes[pos++]!=':' ||
                n>=bytes.Length-pos || bytes[pos+n]!=',') throw Invalid();
            return n;
        }
        string Text() {
            int n=Length();
            string text=Utf8.GetString(bytes,pos,n);
            pos+=n+1;
            return text;
        }
        ulong Number() {
            int n=Length();
            if (n==0 || n>20) throw Invalid();
            ulong value=0;
            for(int i=0;i<n;i++) {
                byte b=bytes[pos++];
                if (b<'0' || b>'9') throw Invalid();
                value=checked(value*10+(ulong)(b-'0'));
            }
            pos++;
            return value;
        }
        int Count(int max) {
            ulong n=Number();
            if (n>(ulong)max) throw Invalid();
            return (int)n;
        }
        bool Flag() {return Count(1)==1;}
        internal static Reply Parse(byte[] bytes) { return new Snapshot {bytes=bytes}.Decode(); }
        Reply Decode() {
            if (Text()!="M1") throw Invalid();
            var action=new Command {effect=Text(),id=Number(),value=Text(),save=Flag()};
            var state=new State {
                active=Number(), panel=Text(), notice=Text(), ads=Number(), trackers=Number(),
                rules=Number(), can_restore=Flag(), tabs=new Tab[Count(32)]
            };
            for(int i=0;i<state.tabs.Length;++i) {
                state.tabs[i]=new Tab {
                    id=Number(), title=Text(), address=Text(), host=Text(), video=Text(),
                    home=Flag(),loading=Flag(),back=Flag(),forward=Flag(),zoom=Number(),
                    error=Text(),ads=Number(),trackers=Number()
                };
            }
            if (state.Current==null) throw Invalid();
            state.historyCount=Count(80);
            var prefs=new Preferences {
                ads=Flag(),trackers=Flag(),fingerprint=Flag(),aggressive=Flag(),provider=Text(),
                paused=new string[Count(128)]
            };
            for(int i=0;i<prefs.paused.Length;i++) prefs.paused[i]=Text();
            prefs.bookmarks=new Link[Count(100)];
            for(int i=0;i<prefs.bookmarks.Length;i++) prefs.bookmarks[i]=new Link {title=Text(),address=Text()};
            state.prefs=prefs;
            var sheet = new Sheet {name=Text(), title=Text(), icon=Text(), rows=new Row[Count(256)]};
            for(int i=0;i<sheet.rows.Length;i++) {
                sheet.rows[i]=new Row { style=Text(), icon=Text(), title=Text(), detail=Text(), cmd=Text(),
                    value=Text(), @checked=Flag() };
            }
            if(pos!=bytes.Length) throw Invalid();
            return new Reply {action=action,state=state,sheet=sheet};
        }
    }
}
