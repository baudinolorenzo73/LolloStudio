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
    private readonly Icon? windowIcon;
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
        Text = "LolloStudio 1.0.3 · by Lollo";
        windowIcon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        Icon = windowIcon;
        Disposed += (_, _) => windowIcon?.Dispose();
        BackColor = bg; ForeColor = Color.WhiteSmoke; Font = new Font("Segoe UI", 11);
        StartPosition = FormStartPosition.CenterScreen;
        MinimumSize = new Size(640, 550); Size = new Size(820, 650);
        var page = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(24), ColumnCount = 1, RowCount = 6, BackColor = bg };
        for (int i=0;i<6;i++) page.RowStyles.Add(new RowStyle(i==0 || i==5 ? SizeType.Absolute : SizeType.Percent, i==0 ? 128 : i==5 ? 46 : 25));
        page.Controls.Add(CreateHeader(), 0, 0);
        page.Controls.Add(Card("ScreenAI", "Screenshot · analisi IA · registrazione video", "Avvia", () => { if (!IsRunning("ScreenAI")) Launch(Module("ScreenAI","ScreenAI.exe")); RefreshStatus(); }, true),0,1);
        page.Controls.Add(Card("LolloViewer", "Visualizzazione rapida · galleria · copia foto", "Apri", () => Launch(Module("LolloViewer","LolloViewer.exe"))),0,2);
        page.Controls.Add(Card("LolloPhoto", "Conversione WebP · compressione · duplicati · panorami 360°", "Apri", () => Launch(Module("LolloPhoto","LolloPhotoOptimizer.exe"))),0,3);
        page.Controls.Add(Card("Windows", "Scegli LolloViewer come app predefinita", "Impostazioni", () => Launch("ms-settings:defaultapps")),0,4);
        page.Controls.Add(status,0,5);
        Controls.Add(page);
        Activated += (_,_) => RefreshStatus();
        RefreshStatus();
    }

    private Control CreateHeader()
    {
        var header = new TableLayoutPanel
        {
            Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 2,
            Margin = new Padding(0, 0, 0, 8)
        };
        header.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 120));
        header.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        header.RowStyles.Add(new RowStyle(SizeType.Percent, 58));
        header.RowStyles.Add(new RowStyle(SizeType.Percent, 42));

        using var stream = typeof(Dashboard).Assembly.GetManifestResourceStream("Brand.marchio-lollo.png")!;
        using var logo = Image.FromStream(stream);
        var mark = Picture(new Bitmap(logo), "Marchio Oltre il Sentiero — con Lollo");
        header.Controls.Add(mark, 0, 0);
        header.SetRowSpan(mark, 2);
        header.Controls.Add(new Label
        {
            Text = "LolloStudio", Dock = DockStyle.Fill, ForeColor = accent,
            Font = new Font("Segoe UI", 25, FontStyle.Bold), TextAlign = ContentAlignment.BottomLeft
        }, 1, 0);
        header.Controls.Add(new Label
        {
            Text = "Oltre il Sentiero — con Lollo", Dock = DockStyle.Fill,
            ForeColor = Color.Gainsboro, TextAlign = ContentAlignment.MiddleLeft
        }, 1, 1);
        return header;
    }

    private static PictureBox Picture(Image image, string? name = null)
    {
        var picture = new PictureBox
        {
            Image = image, SizeMode = PictureBoxSizeMode.Zoom,
            Dock = DockStyle.Fill, Margin = new Padding(0, 4, 12, 4), AccessibleName = name
        };
        picture.Disposed += (_, _) => image.Dispose();
        return picture;
    }

    private Control Card(string title, string description, string label, Action action, bool screenMenu = false)
    {
        var card = new TableLayoutPanel { Dock=DockStyle.Fill, Margin=new Padding(0,5,0,5), Padding=new Padding(12), ColumnCount=3, RowCount=2, BackColor=panel };
        card.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 56));
        using var iconStream = typeof(Dashboard).Assembly.GetManifestResourceStream($"Brand.{title}.ico");
        using var glyph = iconStream is null ? new Icon(SystemIcons.Application, 32, 32) : new Icon(iconStream, 48, 48);
        var picture = Picture(glyph.ToBitmap());
        card.Controls.Add(picture, 0, 0);
        card.SetRowSpan(picture, 2);
        card.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100)); card.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,172));
        card.RowStyles.Add(new RowStyle(SizeType.Percent,50)); card.RowStyles.Add(new RowStyle(SizeType.Percent,50));
        card.Controls.Add(new Label{Text=title, Dock=DockStyle.Fill, Font=new Font("Segoe UI",13, FontStyle.Bold), TextAlign=ContentAlignment.MiddleLeft},1,0);
        card.Controls.Add(new Label{Text=description,Dock=DockStyle.Fill, ForeColor=Color.Gainsboro, AutoEllipsis=true, TextAlign=ContentAlignment.MiddleLeft},1,1);
        var button = new Button
        {
            Text = label, Dock = DockStyle.Fill, BackColor = accent, ForeColor = bg,
            FlatStyle = FlatStyle.Flat, Margin = new Padding(6, 3, 0, 3),
            TextImageRelation = TextImageRelation.ImageBeforeText
        };
        AddGlyph(button, label == "Avvia" ? '\uE768' : label == "Apri" ? '\uE838' : '\uE713');
        button.Click += (_, _) => RunAction(action);
        if (screenMenu)
        {
            var actions = new TableLayoutPanel
            {
                Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 1, Margin = Padding.Empty
            };
            actions.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            actions.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 40));
            actions.Controls.Add(button, 0, 0);
            var menuButton = new Button
            {
                Dock = DockStyle.Fill, AccessibleName = "Menu ScreenAI", BackColor = panel, ForeColor = Color.White,
                FlatStyle = FlatStyle.Flat, Margin = new Padding(4, 3, 0, 3)
            };
            AddGlyph(menuButton, '\uE70D');
            var tools = new ContextMenuStrip();
            tools.Items.Add("Configurazione ScreenAI…", null, (_, _) =>
                RunAction(() => Launch(Module("ScreenAI", "ScreenAI.exe"), "--settings")));
            tools.Items.Add("Avvia ScreenAI", null, (_, _) => RunAction(action));
            menuButton.Click += (_, _) => tools.Show(menuButton, new Point(0, menuButton.Height));
            menuButton.Disposed += (_, _) => tools.Dispose();
            actions.Controls.Add(menuButton, 1, 0);
            card.Controls.Add(actions, 2, 0);
            card.SetRowSpan(actions, 2);
        }
        else
        {
            card.Controls.Add(button, 2, 0);
            card.SetRowSpan(button, 2);
        }
        return card;
    }

    private static void AddGlyph(Button button, char symbol)
    {
        using var font = new Font("Segoe MDL2 Assets", 15, GraphicsUnit.Pixel);
        var glyph = new Bitmap(19, 19);
        using (var graphics = Graphics.FromImage(glyph))
        using (var brush = new SolidBrush(button.ForeColor))
        using (var format = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center })
        {
            graphics.TextRenderingHint = System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
            graphics.DrawString(symbol.ToString(), font, brush, new RectangleF(0, 0, 19, 19), format);
        }
        button.Image = glyph;
        button.Disposed += (_, _) => glyph.Dispose();
    }

    private static void RunAction(Action action)
    {
        try { action(); }
        catch (Exception ex) { MessageBox.Show(ex.Message, "LolloStudio", MessageBoxButtons.OK, MessageBoxIcon.Warning); }
    }

    private static void Launch(string path, string arguments = "")
    {
        if(!path.StartsWith("ms-settings:",StringComparison.Ordinal) && !File.Exists(path)) throw new FileNotFoundException("Modulo non trovato: "+path);
        Process.Start(new ProcessStartInfo(path, arguments){UseShellExecute=true, WorkingDirectory=path.StartsWith("ms-settings:")?Root:Path.GetDirectoryName(path)!});
    }

    private void RefreshStatus()
    {
        using var key = Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run");
        var auto = key?.GetValue("ScreenAI") as string;
        status.Text = $"ScreenAI: {(IsRunning("ScreenAI") ? "attivo" : "non attivo")}  |  Avvio Windows: {(string.IsNullOrEmpty(auto) ? "disattivato" : "attivo")}";
    }
}
