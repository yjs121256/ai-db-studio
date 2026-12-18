using System;
using System.Drawing;
using System.IO;
using System.Windows.Forms;
using System.Web.Script.Serialization;
using System.Threading.Tasks;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

internal sealed class LinkStudio : Form {
    const string Home = "https://tenping.kr/";
    const string Board = "https://ai-db-studio.streamlit.app/";
    const int RefreshSeconds = 300;
    readonly WebView2 source = new WebView2 { Dock=DockStyle.Fill };
    readonly WebView2 app = new WebView2 { Dock=DockStyle.Fill };
    readonly Label status = new Label { AutoSize=true, Margin=new Padding(12,10,0,0) };
    readonly Button pause = new Button { Text="동기화 일시정지", AutoSize=true };
    readonly Timer poll = new Timer { Interval=5000 };
    readonly JavaScriptSerializer json = new JavaScriptSerializer();
    bool running=true, busy, loaded;
    DateTime next;
    string snapshot = "";
    int count;
    long stamp;
    int version;
    // Read only rendered campaign fields on the official homepage. Never read inputs or cookies.
    internal const string Extract = @"(()=>{
      if(location.origin!=='https://tenping.kr'||location.pathname!=='/')return [];
      const items=[];
      for(const a of document.querySelectorAll('ul.list-type > li > a')){
        if(!a.getClientRects().length)continue;
        const name=(a.querySelector('.txt-name')?.innerText||a.querySelector('h3')?.innerText||'').replace(/\s+/g,' ').trim().slice(0,100);
        const cost=a.innerText.match(/오늘\s*단가\s*([1-9]\d{0,2}(?:,\d{3})+|[1-9]\d*)\s*원/);
        const left=a.innerText.match(/잔여\s*(무제한|[\d,]+\s*건)/);
        if(!name||!cost||/@|01[016789][- ]?\d{3,4}[- ]?\d{4}/.test(name))continue;
        items.push(name+'\n오늘 단가 '+cost[1]+'원'+(left?' 잔여 '+left[1]:''));
        if(items.length>=500)break;
      }
      return items;
    })()";

    static bool IsHome(string url) => Uri.TryCreate(url,UriKind.Absolute,out var u)
        && u.GetLeftPart(UriPartial.Authority)+u.AbsolutePath==Home;
    static bool IsBoard(string url) => Uri.TryCreate(url,UriKind.Absolute,out var u)
        && u.GetLeftPart(UriPartial.Authority)+"/"==Board;
    static Button ActionButton(string title, Action click){
        var button = new Button {Text=title,AutoSize=true};
        button.Click+=(s,e)=>click();
        return button;
    }
    LinkStudio(){
        Text="링크공방 | 텐핑 개인 동기화";
        Size=new Size(1380,900);
        MinimumSize=new Size(880,610);
        StartPosition=FormStartPosition.CenterScreen;
        Font=new Font("Malgun Gothic",10);
        var panes=new SplitContainer {Dock=DockStyle.Fill, Width=1320, SplitterDistance=640, SplitterWidth=7};
        panes.Panel1.Controls.Add(source);
        panes.Panel2.Controls.Add(app);
        var bar=new FlowLayoutPanel {Dock=DockStyle.Top, AutoSize=true, Padding=new Padding(7), BackColor=Color.Honeydew};
        bar.Controls.Add(ActionButton("텐핑 홈 새로고침",()=>source.CoreWebView2?.Navigate(Home)));
        bar.Controls.Add(pause);
        bar.Controls.Add(ActionButton("시세판 열기",()=>app.CoreWebView2?.Navigate(Board+"?desktop=tenping")));
        bar.Controls.Add(status);
        status.Text="왼쪽 텐핑 로그인 후 참여 목록을 열어 두세요.";
        Controls.Add(panes);Controls.Add(bar);
        pause.Click+=async(s,e)=>{
            running=!running;
            pause.Text=running?"동기화 일시정지":"동기화 시작";
            if(!running){Reset("동기화를 중지했습니다.");return;}
            await UpdateList();
        };
        poll.Tick+=async(s,e)=>await UpdateList();
        Shown+=async(s,e)=>{
            try{await Setup();}catch(Exception ex){
                status.Text="시작 실패 · WebView2 런타임과 네트워크를 확인하세요. "+ex.GetType().Name;
            }
        };
        FormClosed+=(s,e)=>poll.Dispose();
    }
    void Reset(string message){
        version++;snapshot="";count=0;stamp=0;status.Text=message;
    }
    async Task Setup(){
        var dir=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"LinkStudio","WebView");
        await source.EnsureCoreWebView2Async(await CoreWebView2Environment.CreateAsync(null,Path.Combine(dir,"Tenping")));
        await app.EnsureCoreWebView2Async(await CoreWebView2Environment.CreateAsync(null,Path.Combine(dir,"Board")));
        var site=source.CoreWebView2;
        site.Settings.IsWebMessageEnabled=false;
        site.Settings.IsPasswordAutosaveEnabled=false;
        site.Settings.IsGeneralAutofillEnabled=false;
        site.NavigationStarting+=(s,e)=>{
            loaded=false;
            Reset(IsHome(e.Uri)?"텐핑 참여 목록을 불러오는 중":"로그인 또는 상세 화면 · 자동 조회 대기");
        };
        site.NavigationCompleted+=async(s,e)=>{
            loaded=e.IsSuccess;
            next=DateTime.UtcNow.AddSeconds(RefreshSeconds);
            stamp=DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            if(!loaded){status.Text="텐핑 연결 실패 · 홈 새로고침을 눌러 주세요.";return;}
            await UpdateList();
        };
        var dashboard=app.CoreWebView2;
        dashboard.WebMessageReceived+=(s,e)=>Respond(e,dashboard.PostWebMessageAsJson);
        dashboard.FrameCreated+=(s,e)=>Watch(e.Frame);
        dashboard.NavigationCompleted+=(s,e)=>{
            if(!e.IsSuccess)status.Text="시세판 연결 실패 · 시세판 열기를 다시 눌러 주세요.";
        };
        site.Navigate(Home);
        dashboard.Navigate(Board+"?desktop=tenping");
        poll.Start();
    }
    void Watch(CoreWebView2Frame frame){
        frame.WebMessageReceived+=(s,e)=>Respond(e,frame.PostWebMessageAsJson);
        frame.FrameCreated+=(s,e)=>Watch(e.Frame);
    }
    void Respond(CoreWebView2WebMessageReceivedEventArgs e,Action<string> reply){
        try{
            if(!IsBoard(e.Source)||!IsBoard(app.CoreWebView2.Source)||
               e.TryGetWebMessageAsString()!="linkstudio.rates.v1")return;
            var ok=running && loaded && IsHome(source.CoreWebView2.Source) && count>0
                && DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()-stamp<600000;
            reply(json.Serialize(new {kind="linkstudio.rates.v1", text=ok?snapshot:"", time=stamp,
                state=ok?"ok":running?"waiting":"paused"}));
        }catch(ArgumentException){}catch(InvalidOperationException){}catch(System.Runtime.InteropServices.COMException){}
    }
    async Task UpdateList(){
        if(!running||!loaded||busy||!IsHome(source.CoreWebView2.Source))return;
        busy=true;
        int current=version;
        try{
            if(count>0 && DateTime.UtcNow>=next){
                source.CoreWebView2.Reload();
                return;
            }
            var data=await source.CoreWebView2.ExecuteScriptAsync(Extract);
            if(current!=version||!running||!loaded||IsDisposed)return;
            var rows=json.Deserialize<string[]>(data)??new string[0];
            if(count==0 && rows.Length>0 && DateTime.UtcNow>=next){
                source.CoreWebView2.Reload();
                return;
            }
            count=rows.Length;
            snapshot=string.Join("\n",rows);
            status.Text=count==0?"텐핑에 로그인하고 왼쪽 홈에서 참여 목록을 확인하세요.":
                $"오늘 단가 {count}건  ·  원본 조회 {DateTimeOffset.FromUnixTimeMilliseconds(stamp).ToLocalTime():HH:mm:ss}  ·  다음 갱신 {next.ToLocalTime():HH:mm:ss}";
        }catch(Exception){
            if(!IsDisposed)Reset("일시적 조회 오류 · 다시 시도 중");
        }finally{busy=false;}
    }
    [STAThread] static void Main(){
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new LinkStudio());
    }
}
