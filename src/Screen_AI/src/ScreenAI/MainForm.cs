using System.Runtime.InteropServices;
using System.Media;

namespace ScreenAI;

internal sealed class MainForm : Form
{
    private const uint ModAlt = 0x0001;
    private const uint ModControl = 0x0002;
    private const uint WmHotkey = 0x0312;
    private const int HotkeyId = 0x9001;
    private const int VideoHotkeyId = 0x9002;
    private const uint VkS = 0x53;
    private const uint VkR = 0x52;

    [DllImport("user32.dll", SetLastError = true)]
    private static extern bool RegisterHotKey(IntPtr hWnd, int id, uint modifiers, uint virtualKey);

    [DllImport("user32.dll", SetLastError = true)]
    private static extern bool UnregisterHotKey(IntPtr hWnd, int id);

    private ProviderManager _providers;
    private readonly NotifyIcon _tray;
    private readonly ContextMenuStrip _menu;
    private readonly Icon? _trayIcon;
    private AppSettings _settings;
    private bool _busy;
    private string _lastAnswer = string.Empty;
    private RepoAtlasExport? _lastCapture;
    private Task? _providerInitialization;
    private bool _configOpen;
    private readonly ToolStripMenuItem _primaryMenuItem;
    private readonly ToolStripMenuItem _repoAtlasMenuItem;
    private readonly ToolStripMenuItem _verifyMenuItem;
    private readonly ToolStripMenuItem _videoMenuItem;
    private readonly VideoRecorder _recorder = new();
    private bool _videoStopping;

    public MainForm()
    {
        _settings = AppSettings.Load();
        try { CredentialStorage.ProtectLocalFile(Path.Combine(AppSettings.DataDirectory, "open.env")); }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or System.Security.Cryptography.CryptographicException)
        {
            MessageBox.Show("Impossibile proteggere open.env. Verifica i permessi del file.", "ScreenAI", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
        _providers = new ProviderManager(_settings);
        Text = "ScreenAI";
        ShowInTaskbar = false;
        FormBorderStyle = FormBorderStyle.FixedToolWindow;
        WindowState = FormWindowState.Minimized;
        Opacity = 0;

        _menu = new ContextMenuStrip
        {
            BackColor = Color.FromArgb(23, 37, 53), ForeColor = Color.FromArgb(236, 241, 245),
            Renderer = new ToolStripProfessionalRenderer(new MenuColors()),
            ImageScalingSize = new Size(18, 18)
        };
        _primaryMenuItem = MenuItem("Cattura / analizza ora", '\uE722', async (_, _) => await FireAsync(), "Ctrl+Alt+S");
        _videoMenuItem = MenuItem("Avvia registrazione video", '\uE714', async (_, _) => await ToggleVideoAsync(), "Ctrl+Alt+R");
        _repoAtlasMenuItem = MenuItem("Cattura idea per Repo Atlas", '\uE82D', async (_, _) => await FireAsync(RepoAtlasExport.ArchivePrompt));
        _verifyMenuItem = MenuItem("Verifica di nuovo i provider", '\uE72C', async (_, _) => await ShowProviderStatusAsync());
        _menu.Items.AddRange(new ToolStripItem[]
        {
            _primaryMenuItem,
            _videoMenuItem,
            _repoAtlasMenuItem,
            new ToolStripSeparator(),
            MenuItem("Ultima risposta", '\uE8BD', (_, _) => ShowLastAnswer()),
            MenuItem("Cronologia", '\uE81C', (_, _) => ShowHistory()),
            _verifyMenuItem,
            new ToolStripSeparator(),
            MenuItem("Configurazione…", '\uE713', async (_, _) => await OpenSettingsAsync()),
            MenuItem("Apri LolloStudio", '\uE737', (_, _) => OpenStudio()),
            MenuItem("Esci", '\uE8BB', (_, _) => Close())
        });

        _trayIcon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        _tray = new NotifyIcon
        {
            Icon = _trayIcon ?? SystemIcons.Application,
            Text = "ScreenAI - Ctrl+Alt+S per analizzare",
            Visible = true,
            ContextMenuStrip = _menu
        };
        _tray.DoubleClick += async (_, _) => await FireAsync();
        UpdateModeUi();
    }

    private static ToolStripMenuItem MenuItem(string title, char symbol, EventHandler action, string? shortcut = null)
    {
        var bitmap = new Bitmap(18, 18);
        using var graphics = Graphics.FromImage(bitmap);
        using var font = new Font("Segoe MDL2 Assets", 14, GraphicsUnit.Pixel);
        TextRenderer.DrawText(graphics, symbol.ToString(), font, new Rectangle(0, 0, 18, 18),
            Color.FromArgb(94, 222, 239), TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPadding);
        var item = new ToolStripMenuItem(title, bitmap, action);
        if (shortcut is not null) item.ShortcutKeyDisplayString = shortcut;
        item.Disposed += (_, _) => bitmap.Dispose();
        return item;
    }

    private sealed class MenuColors : ProfessionalColorTable
    {
        private static readonly Color Surface = Color.FromArgb(23, 37, 53);
        private static readonly Color Border = Color.FromArgb(52, 75, 97);
        public override Color ToolStripDropDownBackground => Surface;
        public override Color ImageMarginGradientBegin => Surface;
        public override Color ImageMarginGradientMiddle => Surface;
        public override Color ImageMarginGradientEnd => Surface;
        public override Color MenuItemSelected => Border;
        public override Color MenuItemBorder => Border;
        public override Color MenuBorder => Border;
        public override Color SeparatorDark => Border;
        public override Color SeparatorLight => Surface;
    }

    private static void OpenStudio()
    {
        try
        {
            var exe = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "LolloStudio.exe"));
            if (!File.Exists(exe)) throw new FileNotFoundException("LolloStudio non installato.");
            System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(exe) { UseShellExecute = true });
        }
        catch (Exception ex) { MessageBox.Show(ex.Message, "LolloStudio"); }
    }

    internal void RequestSettings()
    {
        try { BeginInvoke(new Action(async () => await OpenSettingsAsync())); }
        catch (InvalidOperationException) { /* La finestra si sta chiudendo. */ }
    }

    protected override void OnLoad(EventArgs e)
    {
        base.OnLoad(e);
        if (!RegisterHotKey(Handle, HotkeyId, ModControl | ModAlt, VkS))
        {
            MessageBox.Show("La scorciatoia Ctrl+Alt+S è già usata da un altro programma.\nPuoi comunque avviare l'analisi dall'icona vicino all'orologio.",
                "ScreenAI", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
        if (!RegisterHotKey(Handle, VideoHotkeyId, ModControl | ModAlt, VkR))
            MessageBox.Show("Ctrl+Alt+R è già in uso. Usa il menu dell'icona per registrare.", "ScreenAI", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        try { StartupManager.Apply(_settings.StartWithWindows); }
        catch (Exception ex) { _tray.ShowBalloonTip(3500, "Avvio automatico non aggiornato", ex.Message, ToolTipIcon.Warning); }
        string captureHint = _settings.EnableAiAnalysis
            ? "Ctrl+Alt+S per catturare e analizzare."
            : "Ctrl+Alt+S per salvare uno screenshot.";
        _tray.ShowBalloonTip(5000, "ScreenAI attivo",
            captureHint + "\nCtrl+Alt+R per avviare o fermare il video.", ToolTipIcon.Info);
        // Initialize AI only when requested, not at Windows logon.
    }

    protected override void OnShown(EventArgs e)
    {
        base.OnShown(e);
        Hide();
    }

    protected override void WndProc(ref Message message)
    {
        if (message.Msg == WmHotkey && message.WParam.ToInt32() == HotkeyId)
            _ = FireAsync();
        if (message.Msg == WmHotkey && message.WParam.ToInt32() == VideoHotkeyId)
            _ = ToggleVideoAsync();
        base.WndProc(ref message);
    }

    private async Task FireAsync(string? overridePrompt = null)
    {
        if (_busy || _configOpen)
        {
            _tray.ShowBalloonTip(1500, "ScreenAI", "Operazione già in corso.", ToolTipIcon.Info);
            return;
        }

        _busy = true;
        try
        {
            using var screenshot = ScreenCapture.Capture(_settings.CaptureMode == "All");
            DateTime capturedAt = DateTime.UtcNow;
            DateTime localCapturedAt = capturedAt.ToLocalTime();

            if (!_settings.EnableAiAnalysis)
            {
                string captureOnlyPath = ScreenCapture.SavePng(screenshot, _settings.EffectiveScreenshotDirectory, localCapturedAt);
                PlayCompletionSound();
                _tray.ShowBalloonTip(3500, "Screenshot salvato", captureOnlyPath, ToolTipIcon.Info);
                return;
            }

            await (_providerInitialization ??= InitializeProvidersAsync());
            if (!_providers.HasSelectedProvider)
                await RefreshProvidersAsync();
            if (!_providers.HasSelectedProvider)
            {
                string? savedWithoutAi = _settings.SaveScreenshots
                    ? ScreenCapture.SavePng(screenshot, _settings.EffectiveScreenshotDirectory, localCapturedAt)
                    : null;
                string details = _providers.GetStatusSummary();
                if (savedWithoutAi is not null) details += $"\n\nScreenshot comunque salvato in:\n{savedWithoutAi}";
                MessageBox.Show(details, "Nessuna IA disponibile", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            string prompt = overridePrompt ?? _settings.Prompt;
            string dataUrl;
            string? savedPath = null;
            if (_settings.ShowImagePreview)
            {
                using var preview = new PreviewForm(screenshot, prompt, _providers.DeliveryDescription);
                if (preview.ShowDialog() != DialogResult.OK || preview.ProcessedImage is null)
                    return;
                using var processedImage = preview.ProcessedImage!;
                prompt = preview.PromptText;
                dataUrl = ScreenCapture.ToAnalysisDataUrl(processedImage, _settings.ImageDetail);
                if (_settings.SaveScreenshots)
                    savedPath = ScreenCapture.SavePng(processedImage, _settings.EffectiveScreenshotDirectory, localCapturedAt);
                if (_settings.RememberPreviewPrompt && overridePrompt is null)
                {
                    _settings.Prompt = prompt;
                    _settings.Save();
                }
            }
            else
            {
                // Invio diretto esplicitamente abilitato in Configurazione.
                // Nessuna finestra o richiesta di conferma, nessun oscuramento manuale.
                dataUrl = ScreenCapture.ToAnalysisDataUrl(screenshot, _settings.ImageDetail);
                if (_settings.SaveScreenshots)
                    savedPath = ScreenCapture.SavePng(screenshot, _settings.EffectiveScreenshotDirectory, localCapturedAt);
            }

            _tray.ShowBalloonTip(1200, "ScreenAI", "Analisi in corso…", ToolTipIcon.Info);
            AnalysisResult analysis = await _providers.AnalyzeAsync(prompt,
                dataUrl, _settings.ImageDetail, _settings.MaxOutputTokens);

            _lastAnswer = analysis.Text.Trim();
            _lastCapture = new RepoAtlasExport(dataUrl, _lastAnswer, prompt, analysis.Provider, analysis.Model, capturedAt);
            _tray.Text = ("ScreenAI - " + _providers.SelectedDescription).Length <= 63
                ? "ScreenAI - " + _providers.SelectedDescription : "ScreenAI - provider verificato";
            var warnings = new List<string>();
            if (_settings.SaveHistory)
            {
                try { HistoryStore.Add(new HistoryItem(DateTime.Now, prompt, _lastAnswer, analysis.Model, analysis.Provider)); }
                catch { warnings.Add("Cronologia non salvata; la risposta resta disponibile in Ultima risposta."); }
            }
            if (_settings.CopyToClipboard)
            {
                try { Clipboard.SetText(_lastAnswer); }
                catch (ExternalException) { warnings.Add("Appunti occupati; copia la risposta da Ultima risposta."); }
            }

            if (analysis.SwitchedProvider)
                _tray.ShowBalloonTip(3000, "Provider di riserva attivato",
                    $"Ora viene usato {analysis.Provider} · {analysis.Model}", ToolTipIcon.Warning);

            PlayCompletionSound();

            if (_settings.ShowResultWindow)
                using (var resultForm = new ResultForm(_lastAnswer, _lastCapture)) resultForm.ShowDialog();
            else
                _tray.ShowBalloonTip(3000, "Analisi completata",
                    _settings.CopyToClipboard && warnings.Count == 0
                        ? savedPath is null ? "Risposta copiata negli appunti." : "Risposta copiata e screenshot salvato."
                        : savedPath is null ? "Risposta disponibile in Ultima risposta." : "Risposta disponibile e screenshot salvato.", ToolTipIcon.Info);
            if (warnings.Count > 0) MessageBox.Show(string.Join("\n", warnings), "ScreenAI", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
        catch (TaskCanceledException)
        {
            MessageBox.Show("La richiesta ha superato il tempo massimo. Riprova.", "ScreenAI",
                MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
        catch (Exception ex)
        {
            MessageBox.Show(ex.Message, "Errore ScreenAI", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
        finally
        {
            _busy = false;
        }
    }

    private async Task ToggleVideoAsync()
    {
        if (_videoStopping) return;
        if (_recorder.IsRecording || _recorder.OutputPath != null)
        {
            _videoStopping = true;
            _videoMenuItem.Enabled = false;
            try
            {
                string path = await _recorder.StopAsync();
                _tray.ShowBalloonTip(5000, "Video salvato", path, ToolTipIcon.Info);
            }
            catch (Exception ex) { MessageBox.Show(ex.Message, "Registrazione ScreenAI", MessageBoxButtons.OK, MessageBoxIcon.Error); }
            finally { _videoStopping = false; _videoMenuItem.Enabled = true; UpdateVideoUi(); }
            return;
        }
        if (_configOpen)
        {
            _tray.ShowBalloonTip(2000, "ScreenAI", "Chiudi prima la configurazione.", ToolTipIcon.Info);
            return;
        }
        try
        {
            _recorder.Start(_settings);
            UpdateVideoUi();
            _tray.ShowBalloonTip(2500, "Registrazione avviata", "Ctrl+Alt+R per terminare e salvare il video.", ToolTipIcon.Info);
        }
        catch (Exception ex) { MessageBox.Show(ex.Message, "Registrazione ScreenAI", MessageBoxButtons.OK, MessageBoxIcon.Error); }
    }

    private void UpdateVideoUi()
    {
        _videoMenuItem.Text = _recorder.IsRecording
            ? "Termina e salva registrazione"
            : "Avvia registrazione video";
        if (_recorder.IsRecording) _tray.Text = "ScreenAI - REGISTRAZIONE IN CORSO";
        else _tray.Text = _settings.EnableAiAnalysis ? "ScreenAI - Ctrl+Alt+S per analizzare" : "ScreenAI - Ctrl+Alt+S per catturare";
    }

    private async Task OpenSettingsAsync()
    {
        if (_busy || _configOpen) return;
        _configOpen = true;
        try
        {
            if (_settings.EnableAiAnalysis)
                await (_providerInitialization ??= InitializeProvidersAsync());
            string status = _settings.EnableAiAnalysis
                ? _providers.GetStatusSummary()
                : "Analisi IA disattivata. Puoi comunque verificare i provider da questa finestra.";
            using var form = new SettingsForm(_settings, status);
            if (form.ShowDialog() != DialogResult.OK)
            {
                // Il pulsante di installazione salva FFmpeg anche se le altre modifiche vengono annullate.
                _settings.FfmpegPath = AppSettings.Load().FfmpegPath;
                return;
            }
            bool providerChanged = _settings.ProviderSignature() != form.Settings.ProviderSignature();
            StartupManager.Apply(form.Settings.StartWithWindows);
            form.Settings.Save();
            _settings = form.Settings;
            UpdateModeUi();
            if (providerChanged)
            {
                _providers.Dispose();
                _providers = new ProviderManager(_settings);
                _providerInitialization = null;
                if (_settings.EnableAiAnalysis)
                {
                    _providerInitialization = InitializeProvidersAsync();
                    await _providerInitialization;
                }
            }
        }
        catch (Exception ex)
        {
            MessageBox.Show(ex.Message, "Configurazione ScreenAI", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
        finally { _configOpen = false; }
    }

    private async Task InitializeProvidersAsync()
    {
        if (!_settings.EnableAiAnalysis) return;
        try { await _providers.InitializeAsync(); }
        catch (Exception ex)
        {
            MessageBox.Show(ex.Message, "Verifica servizi ScreenAI", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return;
        }
        string selected = _providers.SelectedDescription;
        _tray.Text = selected.Length > 50 ? "ScreenAI - provider verificato" : $"ScreenAI - {selected}";
        if (selected.StartsWith("Nessun", StringComparison.OrdinalIgnoreCase))
            _tray.ShowBalloonTip(4000, "ScreenAI: nessun provider disponibile",
                "Controlla open.env dal menu Verifica di nuovo i provider.", ToolTipIcon.Error);
        else
            _tray.ShowBalloonTip(2500, "Provider verificato", selected, ToolTipIcon.Info);
    }

    private async Task ShowProviderStatusAsync()
    {
        if (_busy || _configOpen) return;
        _busy = true;
        try
        {
            await (_providerInitialization ??= InitializeProvidersAsync());
            await RefreshProvidersAsync();
            MessageBox.Show(_providers.GetStatusSummary(), "Stato provider ScreenAI",
                MessageBoxButtons.OK, MessageBoxIcon.Information);
        }
        catch (Exception ex)
        {
            MessageBox.Show(ex.Message, "Verifica provider ScreenAI", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
        finally { _busy = false; }
    }

    private async Task RefreshProvidersAsync()
    {
        var refreshed = new ProviderManager(_settings);
        try
        {
            await refreshed.InitializeAsync();
        }
        catch
        {
            refreshed.Dispose();
            throw;
        }

        ProviderManager previous = _providers;
        _providers = refreshed;
        _providerInitialization = Task.CompletedTask;
        previous.Dispose();
        string selected = _providers.SelectedDescription;
        _tray.Text = selected.Length > 50 ? "ScreenAI - provider verificato" : $"ScreenAI - {selected}";
    }

    private void ShowLastAnswer()
    {
        if (string.IsNullOrWhiteSpace(_lastAnswer))
        {
            var first = HistoryStore.Load().FirstOrDefault();
            _lastAnswer = first?.Answer ?? string.Empty;
        }
        if (string.IsNullOrWhiteSpace(_lastAnswer))
            MessageBox.Show("Nessuna analisi presente.", "ScreenAI");
        else
            using (var result = new ResultForm(_lastAnswer, _lastCapture)) result.ShowDialog();
    }

    private void ShowHistory()
    {
        using var form = new HistoryForm(HistoryStore.Load());
        form.ShowDialog();
    }

    private void UpdateModeUi()
    {
        _primaryMenuItem.Text = _settings.EnableAiAnalysis
            ? "Cattura / analizza ora"
            : "Cattura screenshot";
        _repoAtlasMenuItem.Enabled = _settings.EnableAiAnalysis;
        _verifyMenuItem.Enabled = _settings.EnableAiAnalysis;
        _tray.Text = _settings.EnableAiAnalysis ? "ScreenAI - Ctrl+Alt+S per analizzare" : "ScreenAI - Ctrl+Alt+S per catturare";
        UpdateVideoUi();
    }

    private void PlayCompletionSound()
    {
        if (!_settings.EnableSounds) return;
        try
        {
            SystemSounds.Asterisk.Play();
        }
        catch
        {
            // Un problema audio non deve interrompere l'analisi.
        }
    }

    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        if (_busy || _configOpen || _videoStopping || _providerInitialization?.IsCompleted == false)
        {
            e.Cancel = true;
            _tray.ShowBalloonTip(2000, "ScreenAI", "Attendi che l'operazione in corso termini, poi scegli Esci.", ToolTipIcon.Info);
            return;
        }
        if (_recorder.IsRecording || _recorder.OutputPath != null)
        {
            e.Cancel = true;
            _tray.ShowBalloonTip(3000, "Video in corso", "Termina e salva la registrazione prima di uscire.", ToolTipIcon.Warning);
            return;
        }
        UnregisterHotKey(Handle, HotkeyId);
        UnregisterHotKey(Handle, VideoHotkeyId);
        _recorder.Dispose();
        _tray.Visible = false;
        _tray.Dispose();
        _menu.Dispose();
        _trayIcon?.Dispose();
        _providers.Dispose();
        base.OnFormClosing(e);
    }
}
