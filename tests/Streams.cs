// Optional channel selection for playback QA. Only public channel-card headings
// are inspected. No chat, authentication, server-side APIs or embedded data.
using System;
using System.IO;
using System.Threading.Tasks;

namespace Mochi {
    internal sealed partial class BrowserWindow {
        static bool directoryTest;
        static int required = 1, observationSeconds=30;
        static string[] channelNames = { "southshorebirds" };
        async Task TestDirectory() {
            Send("go",0,"https://www.twitch.tv/directory/category/animals-aquariums-and-zoos");
            await Until(()=>pages.ContainsKey(current.active) && pages[current.active].ready.IsCompleted,"browser prepared",100);
            var page=pages[current.active];
            await page.ready;
            const string query=@"(() => {
                const cards={};
                for(const a of document.querySelectorAll('main a[href], [role=main] a[href]')) {
                    if(!a.getClientRects().length || a.hostname!==location.hostname) continue;
                    const name=a.pathname.match(/^\/([A-Za-z0-9_]{3,25})\/?$/)?.[1];
                    if(!name || ['directory','search','settings','jobs','turbo','downloads','prime'].includes(name)) continue;
                    const heading=(a.getAttribute('title') || a.innerText || a.getAttribute('aria-label') || '').trim().replace(/\s+/g,' ').slice(0,125);
                    if(!cards[name] || cards[name].length<heading.length) cards[name]=heading;
                }
                return cards;
            })()";
            for (int i=0;i<24;i++) {
                await Task.Delay(1000);
                string cards = await page.Web.ExecuteScriptAsync(query);
                if(cards.Length>400 || i==23) {
                    await Task.Delay(1100);
                    cards = await page.Web.ExecuteScriptAsync(query);
                    File.WriteAllText(Path.Combine(folder,"channels.json"),cards);
                    Log("Selected only visible channel cards");
                    return;
                }
            }
        }
    }
}
