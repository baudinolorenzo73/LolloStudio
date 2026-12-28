using System.Diagnostics;
using Microsoft.Win32;
using System.Drawing;
using System.Windows.Forms;

internal static class Program
{
    [STAThread]
    static void Main()
    {
        ApplicationConfiguration.Initialize();
        Application.Run(new Dashboard());
    }
}

internal sealed class Dashboard : Form
{
    private readonly Color bg = Color.FromArgb(16, 25, 35);
    private readonly Color panel = Color.FromArgb(23, 37, 53);
    private readonly Color accent = Color.FromArgb(53, 213, 228);
    private readonly Label status = new() { Dock = DockStyle.Fill, AutoEllipsis = true, TextAlign = ContentAlignment.MiddleLeft };
    private static string Root => AppContext.BaseDirectory;
    private static string Module(string module, string exe) => Path.Combine(Root, "Modules", module, exe);
    private static bool IsRunning(string name)
    {
        var p = Process.GetProcessesByName(name);
        try { return p.Length > 0; } finally { foreach (var x in p) x.Dispose(); }
    }

    public Dashboard()
    {
        Text = "LolloStudio 1.0.2 · by Lollo";
        BackColor = bg; ForeColor = Color.WhiteSmoke; Font = new Font("Segoe UI", 11);
        StartPosition = FormStartPosition.CenterScreen;
        MinimumSize = new Size(640, 480); Size = new Size(800, 570);
        var page = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(24), ColumnCount = 1, RowCount = 6, BackColor = bg };
        for (int i=0;i<6;i++) page.RowStyles.Add(new RowStyle(i==0 || i==5 ? SizeType.Absolute : SizeType.Percent, i==0 ? 72 : i==5 ? 46 : 25));
        page.Controls.Add(new Label { Text="LolloStudio\nOltre il Sentiero — con Lollo", Font=new Font("Segoe UI", 17, FontStyle.Bold), ForeColor=accent, Dock=DockStyle.Fill },0,0);
        page.Controls.Add(Card("ScreenAI", "Screenshot · analisi IA · registrazione video", "Avvia", () => { if (!IsRunning("ScreenAI")) Launch(Module("ScreenAI","ScreenAI.exe")); RefreshStatus(); }),0,1);
        page.Controls.Add(Card("LolloViewer", "Visualizzazione rapida · galleria · copia foto", "Apri", () => Launch(Module("LolloViewer","LolloViewer.exe"))),0,2);
        page.Controls.Add(Card("LolloPhoto", "Conversione WebP · compressione · duplicati · panorami 360°", "Apri", () => Launch(Module("LolloPhoto","LolloPhotoOptimizer.exe"))),0,3);
        page.Controls.Add(Card("Windows", "Scegli LolloViewer come app predefinita", "Impostazioni", () => Launch("ms-settings:defaultapps")),0,4);
        page.Controls.Add(status,0,5);
        Controls.Add(page);
        Activated += (_,_) => RefreshStatus();
        RefreshStatus();
    }

    private Control Card(string title, string description, string label, Action action)
    {
        var card = new TableLayoutPanel { Dock=DockStyle.Fill, Margin=new Padding(0,5,0,5), Padding=new Padding(12), ColumnCount=2, RowCount=2, BackColor=panel };
        card.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100)); card.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,142));
        card.RowStyles.Add(new RowStyle(SizeType.Percent,50)); card.RowStyles.Add(new RowStyle(SizeType.Percent,50));
        card.Controls.Add(new Label{Text=title, Dock=DockStyle.Fill, Font=new Font("Segoe UI",13, FontStyle.Bold), TextAlign=ContentAlignment.MiddleLeft},0,0);
        card.Controls.Add(new Label{Text=description,Dock=DockStyle.Fill, ForeColor=Color.Gainsboro, AutoEllipsis=true, TextAlign=ContentAlignment.MiddleLeft},0,1);
        var b = new Button { Text=label,Dock=DockStyle.Fill, BackColor=accent, ForeColor=bg, FlatStyle=FlatStyle.Flat, Margin=new Padding(8,3,0,3) };
        b.Click += (_,_) => { try { action(); } catch(Exception ex) { MessageBox.Show(ex.Message,"LolloStudio",MessageBoxButtons.OK,MessageBoxIcon.Warning); } };
        card.Controls.Add(b,1,0);card.SetRowSpan(b,2);
        return card;
    }

    private static void Launch(string path)
    {
        if(!path.StartsWith("ms-settings:",StringComparison.Ordinal) && !File.Exists(path)) throw new FileNotFoundException("Modulo non trovato: "+path);
        Process.Start(new ProcessStartInfo(path){UseShellExecute=true, WorkingDirectory=path.StartsWith("ms-settings:")?Root:Path.GetDirectoryName(path)!});
    }

    private void RefreshStatus()
    {
        using var key = Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run");
        var auto = key?.GetValue("ScreenAI") as string;
        status.Text = $"ScreenAI: {(IsRunning("ScreenAI") ? "attivo" : "non attivo")}  |  Avvio Windows: {(string.IsNullOrEmpty(auto) ? "disattivato" : "attivo")}";
    }
}
