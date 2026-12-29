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
    private readonly Color bg = Color.FromArgb(19, 24, 28);
    private readonly Color panel = Color.FromArgb(25, 33, 39);
    private readonly Color accent = Color.FromArgb(93, 229, 174);
    private const string LauncherSettingsKey = @"Software\LolloStudio\Launcher";
    private const string ConvertPathSetting = "LolloConvertPath";
    private static string BundledConverter => Module("LolloConvert", "LolloConvert.exe");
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
        Text = "LolloStudio 1.0.6 · by Lollo";
        windowIcon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        Icon = windowIcon;
        Disposed += (_, _) => windowIcon?.Dispose();
        BackColor = bg; ForeColor = Color.WhiteSmoke; Font = new Font("Segoe UI", 11);
        StartPosition = FormStartPosition.CenterScreen;
        MinimumSize = new Size(640, 570);
        Size = new Size(840, 675);
        var page = new TableLayoutPanel
        {
            Dock = DockStyle.Fill, Padding = new Padding(24), ColumnCount = 2, RowCount = 4, BackColor = bg
        };
        page.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 50));
        page.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 50));
        page.RowStyles.Add(new RowStyle(SizeType.Absolute, 126));
        page.RowStyles.Add(new RowStyle(SizeType.Percent, 50));
        page.RowStyles.Add(new RowStyle(SizeType.Percent, 50));
        page.RowStyles.Add(new RowStyle(SizeType.Absolute, 40));

        var header = CreateHeader();
        page.Controls.Add(header, 0, 0);
        page.SetColumnSpan(header, 2);
        page.Controls.Add(Card("ScreenAI", "Cattura, analisi IA e registrazione", "Avvia", () =>
        {
            if (!IsRunning("ScreenAI")) Launch(Module("ScreenAI", "ScreenAI.exe"));
            RefreshStatus();
        }, true), 0, 1);
        page.Controls.Add(Card("LolloViewer", "Foto, zoom e galleria", "Apri",
            () => Launch(Module("LolloViewer", "LolloViewer.exe"))), 1, 1);
        page.Controls.Add(Card("LolloPhoto", "Compressione, conversione e duplicati", "Apri",
            () => Launch(Module("LolloPhoto", "LolloPhotoOptimizer.exe"))), 0, 2);
        page.Controls.Add(Card("LolloConvert", "PDF e documenti", "Apri", OpenConverter), 1, 2);
        page.Controls.Add(status, 0, 3);
        page.SetColumnSpan(status, 2);
        Controls.Add(page);
        var menu = CreateMenu();
        MainMenuStrip = menu;
        Controls.Add(menu);
        Activated += (_,_) => RefreshStatus();
        RefreshStatus();
    }

    private MenuStrip CreateMenu()
    {
        var menu = new MenuStrip { Dock = DockStyle.Top, BackColor = panel, ForeColor = Color.WhiteSmoke };
        var suite = new ToolStripMenuItem("&Menu");
        suite.DropDownItems.Add("App predefinite di Windows…", null,
            (_, _) => RunAction(() => Launch("ms-settings:defaultapps")));
        if (!File.Exists(BundledConverter))
            suite.DropDownItems.Add("Collega LolloConvert…", null, (_, _) => RunAction(SelectConverter));
        menu.Items.Add(suite);
        return menu;
    }

    private void OpenConverter()
    {
        if (File.Exists(BundledConverter))
        {
            Launch(BundledConverter);
            return;
        }
        using var settings = Registry.CurrentUser.OpenSubKey(LauncherSettingsKey);
        if (settings?.GetValue(ConvertPathSetting) is string saved && File.Exists(saved))
        {
            Launch(saved);
            return;
        }

        var path = ChooseConverter();
        if (path is not null) Launch(path);
    }

    private void SelectConverter() => ChooseConverter();

    private string? ChooseConverter()
    {
        using var dialog = new OpenFileDialog
        {
            Title = "Collega LolloConvert",
            Filter = "LolloConvert.exe|LolloConvert.exe",
            FileName = "LolloConvert.exe",
            CheckFileExists = true,
            RestoreDirectory = true
        };
        if (dialog.ShowDialog(this) != DialogResult.OK) return null;
        if (!string.Equals(Path.GetFileName(dialog.FileName), "LolloConvert.exe", StringComparison.OrdinalIgnoreCase))
        {
            MessageBox.Show(this, "Seleziona il file LolloConvert.exe.", "LolloStudio", MessageBoxButtons.OK, MessageBoxIcon.Information);
            return null;
        }

        using var settings = Registry.CurrentUser.CreateSubKey(LauncherSettingsKey);
        settings.SetValue(ConvertPathSetting, dialog.FileName);
        return dialog.FileName;
    }

    private Control CreateHeader()
    {
        var header = new TableLayoutPanel
        {
            Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 2,
            Margin = new Padding(6, 0, 6, 8), BackColor = Color.FromArgb(19, 36, 47)
        };
        header.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 120));
        header.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        header.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 120));
        header.ColumnCount = 3;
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
            Font = new Font("Segoe UI", 25, FontStyle.Bold), TextAlign = ContentAlignment.BottomCenter
        }, 1, 0);
        header.Controls.Add(new Label
        {
            Text = "Oltre il Sentiero — con Lollo", Dock = DockStyle.Fill,
            ForeColor = Color.Gainsboro, TextAlign = ContentAlignment.MiddleCenter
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
        var card = new TableLayoutPanel
        {
            Dock = DockStyle.Fill, Margin = new Padding(6), Padding = new Padding(10),
            ColumnCount = 1, RowCount = 4, BackColor = panel, BorderStyle = BorderStyle.FixedSingle
        };
        card.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        card.RowStyles.Add(new RowStyle(SizeType.Absolute, 25));
        card.RowStyles.Add(new RowStyle(SizeType.Absolute, 27));
        card.RowStyles.Add(new RowStyle(SizeType.Absolute, 40));
        using var iconStream = typeof(Dashboard).Assembly.GetManifestResourceStream($"Brand.{title}.ico");
        using var glyph = iconStream is null ? new Icon(SystemIcons.Application, 32, 32) : new Icon(iconStream, 128, 128);
        var picture = Picture(glyph.ToBitmap());
        picture.Margin = new Padding(0, 2, 0, 3);
        card.Controls.Add(picture, 0, 0);
        card.Controls.Add(new Label
        {
            Text = title, Dock = DockStyle.Fill, Font = new Font("Segoe UI", 13, FontStyle.Bold),
            TextAlign = ContentAlignment.MiddleCenter
        }, 0, 1);
        card.Controls.Add(new Label
        {
            Text = description, Dock = DockStyle.Fill, ForeColor = Color.Gainsboro, AutoEllipsis = true,
            TextAlign = ContentAlignment.MiddleCenter
        }, 0, 2);
        var button = new Button
        {
            Text = label, Anchor = AnchorStyles.None, Size = new Size(176, 32), BackColor = accent, ForeColor = bg,
            FlatStyle = FlatStyle.Flat, Margin = new Padding(6, 3, 0, 3),
            TextImageRelation = TextImageRelation.ImageBeforeText
        };
        AddGlyph(button, label == "Avvia" ? '\uE768' : label == "Apri" ? '\uE838' : '\uE713');
        button.Click += (_, _) => RunAction(action);
        if (screenMenu)
        {
            var actions = new TableLayoutPanel
            {
                Anchor = AnchorStyles.None, Width = 186, Height = 38,
                ColumnCount = 2, RowCount = 1, Margin = Padding.Empty
            };
            actions.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            actions.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 40));
            button.Dock = DockStyle.Fill;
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
            card.Controls.Add(actions, 0, 3);
        }
        else
        {
            card.Controls.Add(button, 0, 3);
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
