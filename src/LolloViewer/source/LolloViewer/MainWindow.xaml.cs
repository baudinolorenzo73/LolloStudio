using System.Diagnostics;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Forms = System.Windows.Forms;
using SkiaSharp;

namespace LolloViewer;

public partial class MainWindow : Window
{
    private const string HeifStore = "https://apps.microsoft.com/detail/9pmmsr1cgpwg";
    private const int PageSize = 60;
    private readonly ViewerSettings settings = ViewerSettings.Load();
    private readonly HashSet<string> selected = new(StringComparer.OrdinalIgnoreCase);
    private IReadOnlyList<string> files = Array.Empty<string>();
    private int index = -1;
    private int galleryPage;
    private bool galleryVisible;
    private double zoom = 1;
    private bool fit;
    private BitmapSource? currentBitmap;

    public MainWindow()
    {
        InitializeComponent();
        Loaded += (_, _) => ApplyZoom();
        fit = settings.FitToWindow;
        foreach (var size in new[] { 96, 144, 192, 256 }) ThumbnailSizeBox.Items.Add(size);
        ThumbnailSizeBox.SelectedItem = new[] { 96, 144, 192, 256 }.Contains(settings.ThumbnailSize) ? settings.ThumbnailSize : 144;
        var args = Environment.GetCommandLineArgs().Skip(1).ToArray();
        if (args.Length > 0 && File.Exists(args[0])) OpenFile(args[0]);
        else if (args.Length > 0 && Directory.Exists(args[0])) OpenFolder(args[0]);
        else if (Directory.Exists(settings.SourceFolder)) OpenFolder(settings.SourceFolder);
    }

    private void OpenFile(string file)
    {
        try
        {
            var full = Path.GetFullPath(file);
            var folder = Path.GetDirectoryName(full)!;
            var list = ImageFiles.InFolder(folder).ToList();
            int pos = list.FindIndex(x => string.Equals(x, full, StringComparison.OrdinalIgnoreCase));
            if (pos < 0) { list.Insert(0, full); pos = 0; }
            files = list;
            index = pos;
            galleryPage = pos / PageSize;
            selected.Clear();
            settings.SourceFolder = folder;
            settings.Save();
            ShowCurrent();
            if (galleryVisible) ShowGalleryPage();
        }
        catch (Exception ex) { StatusLabel.Text = "Impossibile aprire il file: " + ex.Message; }
    }

    private void OpenFile_Click(object sender, RoutedEventArgs e)
    {
        var dialog = new Microsoft.Win32.OpenFileDialog
        {
            Filter = "Immagini|" + string.Join(";", ImageFiles.SupportedExtensions.Select(x => "*" + x)) + "|Tutti i file|*.*"
        };
        if (dialog.ShowDialog() == true) OpenFile(dialog.FileName);
    }

    private void Rotate_Click(object sender, RoutedEventArgs e)
    {
        if (currentBitmap is null) return;
        var rotated = new TransformedBitmap(currentBitmap, new RotateTransform(90));
        rotated.Freeze();
        currentBitmap = rotated;
        DisplayedImage.Source = currentBitmap;
        ApplyZoom();
    }

    private void DefaultApps_Click(object sender, RoutedEventArgs e)
    {
        try { Process.Start(new ProcessStartInfo("ms-settings:defaultapps") { UseShellExecute = true }); }
        catch (Exception ex) { StatusLabel.Text = ex.Message; }
    }

    private void Photo_Click(object sender, RoutedEventArgs e)
    {
        try
        {
            var exe = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "LolloPhoto", "LolloPhotoOptimizer.exe"));
            if (!File.Exists(exe)) throw new FileNotFoundException("LolloPhoto non installato.");
            Process.Start(new ProcessStartInfo(exe) { UseShellExecute = true, WorkingDirectory = Path.GetDirectoryName(exe)! });
        }
        catch (Exception ex) { StatusLabel.Text = ex.Message; }
    }

    private void OpenFolder(string folder)
    {
        try
        {
            files = ImageFiles.InFolder(folder);
            selected.Clear();
            galleryPage = 0;
            settings.SourceFolder = folder;
            settings.Save();
            index = files.Count > 0 ? 0 : -1;
            ShowCurrent();
            if (galleryVisible) ShowGalleryPage();
            if (index < 0) StatusLabel.Text = "Nessuna immagine supportata nella cartella.";
        }
        catch (Exception ex) { StatusLabel.Text = "Impossibile aprire la cartella: " + ex.Message; }
    }

    private void ShowCurrent()
    {
        currentBitmap = null;
        DisplayedImage.Source = null;
        CodecPanel.Visibility = Visibility.Collapsed;
        if (index < 0 || index >= files.Count)
        {
            NameLabel.Text = "Apri una cartella per iniziare";
            CounterLabel.Text = "0 / 0";
            return;
        }
        var path = files[index];
        fit = settings.FitToWindow;
        NameLabel.Text = Path.GetFileName(path);
        CounterLabel.Text = $"{index + 1} / {files.Count}";
        try
        {
            currentBitmap = LoadImage(path);
            DisplayedImage.Source = currentBitmap;
            zoom = 1;
            ApplyZoom();
            StatusLabel.Text = path + (Path.GetExtension(path).Equals(".gif", StringComparison.OrdinalIgnoreCase) ? " · primo fotogramma" : "");
        }
        catch (Exception ex)
        {
            var heic = IsHeic(path);
            CodecPanel.Visibility = heic ? Visibility.Visible : Visibility.Collapsed;
            StatusLabel.Text = heic
                ? "HEIC non disponibile. Installa HEIF Image Extensions (e, per alcune foto, HEVC Video Extensions) e riapri la foto."
                : "Impossibile visualizzare: file non valido o codec Windows mancante. " + ex.Message;
        }
    }

    private static bool IsHeic(string path) => Path.GetExtension(path).Equals(".heic", StringComparison.OrdinalIgnoreCase)
        || Path.GetExtension(path).Equals(".heif", StringComparison.OrdinalIgnoreCase);

    private static BitmapSource LoadImage(string path)
    {
        if (Path.GetExtension(path).Equals(".webp", StringComparison.OrdinalIgnoreCase))
        {
            using var stream = File.OpenRead(path);
            using var bitmap = SKBitmap.Decode(stream) ?? throw new InvalidDataException("WebP non valido.");
            using var converted = bitmap.Copy(SKColorType.Bgra8888);
            var stride = converted.RowBytes;
            var length = checked(stride * converted.Height);
            var pixels = new byte[length];
            System.Runtime.InteropServices.Marshal.Copy(converted.GetPixels(), pixels, 0, length);
            var source = BitmapSource.Create(converted.Width, converted.Height, 96, 96,
                PixelFormats.Bgra32, null, pixels, stride);
            source.Freeze();
            return source;
        }
        using var input = File.Open(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
        var decoder = BitmapDecoder.Create(input, BitmapCreateOptions.PreservePixelFormat, BitmapCacheOption.OnLoad);
        var frame = decoder.Frames[0];
        frame.Freeze();
        return frame;
    }

    private void ApplyZoom()
    {
        if (currentBitmap is null) return;
        var dpi = System.Windows.Media.VisualTreeHelper.GetDpi(DisplayedImage);
        double width = currentBitmap.PixelWidth / dpi.DpiScaleX;
        double height = currentBitmap.PixelHeight / dpi.DpiScaleY;
        if (fit)
        {
            double viewWidth = ImageScroll.ViewportWidth - 8;
            double viewHeight = ImageScroll.ViewportHeight - 8;
            if (!(viewWidth > 0) || !(viewHeight > 0)) return;
            zoom = Math.Min(1, Math.Min(viewWidth / width, viewHeight / height));
        }
        DisplayedImage.Width = width * zoom;
        DisplayedImage.Height = height * zoom;
        DisplayedImage.Stretch = Stretch.Fill;
    }

    private void Move(int offset)
    {
        if (files.Count == 0) return;
        index = (index + offset + files.Count) % files.Count;
        ShowCurrent();
    }

    private void RecycleCurrent()
    {
        if (index < 0 || index >= files.Count) return;
        var path = files[index];
        if (settings.ConfirmDelete && System.Windows.MessageBox.Show(this,
                $"Spostare «{Path.GetFileName(path)}» nel Cestino?", "LolloViewer",
                MessageBoxButton.YesNo, MessageBoxImage.Question, MessageBoxResult.No) != MessageBoxResult.Yes)
            return;

        try { RecycleBin.Move(path); }
        catch (Exception ex)
        {
            StatusLabel.Text = "Spostamento nel Cestino non riuscito: " + ex.Message;
            return;
        }

        files = files.Where(file => !string.Equals(file, path, StringComparison.OrdinalIgnoreCase)).ToArray();
        selected.Remove(path);
        index = Math.Min(index, files.Count - 1);
        galleryPage = Math.Max(0, index) / PageSize;
        ShowCurrent();
        StatusLabel.Text = "Nel Cestino: " + Path.GetFileName(path);
    }

    private void SaveCurrent()
    {
        if (index < 0) { StatusLabel.Text = "Apri una cartella di immagini."; return; }
        if (string.IsNullOrWhiteSpace(settings.DestinationFolder))
        {
            using var dialog = new Forms.FolderBrowserDialog { Description = "Scegli dove salvare le copie" };
            if (dialog.ShowDialog() != Forms.DialogResult.OK) return;
            settings.DestinationFolder = dialog.SelectedPath;
            settings.Save();
        }
        try
        {
            var result = ImageFiles.CopyIfNew(files[index], settings.DestinationFolder);
            StatusLabel.Text = result.Duplicate ? "Foto identica già presente: copia saltata." : "Copia salvata: " + result.Path;
        }
        catch (Exception ex) { StatusLabel.Text = "Copia non riuscita: " + ex.Message; }
    }

    private void Open_Click(object sender, RoutedEventArgs e)
    {
        using var dialog = new Forms.FolderBrowserDialog { Description = "Scegli la cartella delle immagini", SelectedPath = settings.SourceFolder };
        if (dialog.ShowDialog() == Forms.DialogResult.OK) OpenFolder(dialog.SelectedPath);
    }
    private void Previous_Click(object sender, RoutedEventArgs e) => Move(-1);
    private void Next_Click(object sender, RoutedEventArgs e) => Move(1);
    private void Save_Click(object sender, RoutedEventArgs e) => SaveCurrent();
    private void ZoomOut_Click(object sender, RoutedEventArgs e) { fit = false; zoom = Math.Max(0.05, zoom / 1.25); ApplyZoom(); }
    private void ZoomIn_Click(object sender, RoutedEventArgs e) { fit = false; zoom = Math.Min(16, zoom * 1.25); ApplyZoom(); }
    private void Fit_Click(object sender, RoutedEventArgs e) { fit = true; ApplyZoom(); }
    private void Actual_Click(object sender, RoutedEventArgs e) { fit = false; zoom = 1; ApplyZoom(); }
    private void ImageScroll_ScrollChanged(object sender, ScrollChangedEventArgs e)
    {
        if (fit && (e.ViewportWidthChange != 0 || e.ViewportHeightChange != 0)) ApplyZoom();
    }
    private void Settings_Click(object sender, RoutedEventArgs e)
    {
        string previousFolder = settings.SourceFolder;
        var dialog = new SettingsWindow(settings) { Owner = this };
        if (dialog.ShowDialog() == true)
        {
            if (!string.Equals(previousFolder, settings.SourceFolder, StringComparison.OrdinalIgnoreCase)
                && Directory.Exists(settings.SourceFolder))
                OpenFolder(settings.SourceFolder);
            else
            {
                fit = settings.FitToWindow;
                zoom = 1;
                ApplyZoom();
            }
        }
    }
    private void Codec_Click(object sender, RoutedEventArgs e)
    {
        try { Process.Start(new ProcessStartInfo(HeifStore) { UseShellExecute = true }); }
        catch (Exception ex) { StatusLabel.Text = "Impossibile aprire Microsoft Store: " + ex.Message; }
    }
    private void Help_Click(object sender, RoutedEventArgs e) => ShowHelp();

    private void ShowHelp()
    {
        new HelpWindow(settings) { Owner = this }.ShowDialog();
    }

    private void Window_PreviewKeyDown(object sender, System.Windows.Input.KeyEventArgs e)
    {
        if (e.Key == System.Windows.Input.Key.F1)
        {
            e.Handled = true;
            if (!e.IsRepeat) ShowHelp();
            return;
        }
        if (e.OriginalSource is System.Windows.Controls.TextBox) return;
        if (galleryVisible) return;
        if (e.Key == System.Windows.Input.Key.Delete)
        {
            e.Handled = true;
            if (!e.IsRepeat && System.Windows.Input.Keyboard.Modifiers == System.Windows.Input.ModifierKeys.None)
                RecycleCurrent();
            return;
        }
        if (e.Key.ToString().Equals(settings.PreviousKey, StringComparison.OrdinalIgnoreCase)) { Move(-1); e.Handled = true; }
        else if (e.Key.ToString().Equals(settings.NextKey, StringComparison.OrdinalIgnoreCase)) { Move(1); e.Handled = true; }
        else if (e.Key.ToString().Equals(settings.SaveKey, StringComparison.OrdinalIgnoreCase)) { SaveCurrent(); e.Handled = true; }
    }

    private void Gallery_Click(object sender, RoutedEventArgs e)
    {
        galleryVisible = !galleryVisible;
        GalleryScroll.Visibility = galleryVisible ? Visibility.Visible : Visibility.Collapsed;
        GalleryToolbar.Visibility = galleryVisible ? Visibility.Visible : Visibility.Collapsed;
        if (galleryVisible) ShowGalleryPage();
        else TilesPanel.Children.Clear();
    }

    private void ShowGalleryPage()
    {
        TilesPanel.Children.Clear();
        if (!galleryVisible) return;
        var size = settings.ThumbnailSize;
        foreach (var path in files.Skip(galleryPage * PageSize).Take(PageSize))
        {
            var tile = new StackPanel { Width = size + 22, Margin = new Thickness(5), Background = new SolidColorBrush(System.Windows.Media.Color.FromRgb(39, 43, 51)) };
            var preview = new System.Windows.Controls.Image { Width = size, Height = size, Stretch = Stretch.Uniform, Margin = new Thickness(5) };
            try { preview.Source = LoadThumbnail(path, size); }
            catch { /* An unreadable image keeps its name and selection box. */ }
            var pathForClick = path;
            preview.MouseLeftButtonUp += (_, _) =>
            {
                index = files.ToList().FindIndex(p => string.Equals(p, pathForClick, StringComparison.OrdinalIgnoreCase));
                ShowCurrent();
                galleryVisible = false;
                GalleryScroll.Visibility = Visibility.Collapsed;
                GalleryToolbar.Visibility = Visibility.Collapsed;
                TilesPanel.Children.Clear();
            };
            var caption = new TextBlock { Text = Path.GetFileName(path), TextTrimming = TextTrimming.CharacterEllipsis, Width = size - 22 };
            var check = new System.Windows.Controls.CheckBox { Content = caption, IsChecked = selected.Contains(path), Margin = new Thickness(6), ToolTip = path };
            check.Checked += (_, _) => { selected.Add(pathForClick); UpdateSelectedCount(); };
            check.Unchecked += (_, _) => { selected.Remove(pathForClick); UpdateSelectedCount(); };
            tile.Children.Add(preview);
            tile.Children.Add(check);
            TilesPanel.Children.Add(tile);
        }
        var pages = Math.Max(1, (files.Count + PageSize - 1) / PageSize);
        PageLabel.Text = $"{galleryPage + 1} / {pages}";
        UpdateSelectedCount();
        GalleryScroll.ScrollToTop();
    }

    private static BitmapSource LoadThumbnail(string path, int size)
    {
        if (!Path.GetExtension(path).Equals(".webp", StringComparison.OrdinalIgnoreCase))
        {
            var thumbnail = new BitmapImage();
            thumbnail.BeginInit();
            thumbnail.CacheOption = BitmapCacheOption.OnLoad;
            thumbnail.DecodePixelWidth = size;
            thumbnail.UriSource = new Uri(path);
            thumbnail.EndInit();
            thumbnail.Freeze();
            return thumbnail;
        }
        var full = LoadImage(path);
        var scale = Math.Min((double)size / full.PixelWidth, (double)size / full.PixelHeight);
        var width = Math.Max(1, (int)Math.Round(full.PixelWidth * scale));
        var height = Math.Max(1, (int)Math.Round(full.PixelHeight * scale));
        var drawing = new DrawingVisual();
        using (var context = drawing.RenderOpen()) context.DrawImage(full, new Rect(0, 0, width, height));
        var render = new RenderTargetBitmap(width, height, 96, 96, PixelFormats.Pbgra32);
        render.Render(drawing);
        render.Freeze();
        return render;
    }

    private void UpdateSelectedCount() => SelectedLabel.Text = $"Selezionate: {selected.Count}";
    private void SelectAll_Click(object sender, RoutedEventArgs e) { foreach (var path in files) selected.Add(path); ShowGalleryPage(); }
    private void ClearSelection_Click(object sender, RoutedEventArgs e) { selected.Clear(); ShowGalleryPage(); }
    private void PreviousPage_Click(object sender, RoutedEventArgs e) { if (galleryPage > 0) { galleryPage--; ShowGalleryPage(); } }
    private void NextPage_Click(object sender, RoutedEventArgs e) { if ((galleryPage + 1) * PageSize < files.Count) { galleryPage++; ShowGalleryPage(); } }
    private void ThumbnailSize_Changed(object sender, SelectionChangedEventArgs e)
    {
        if (ThumbnailSizeBox.SelectedItem is not int size || !IsLoaded) return;
        settings.ThumbnailSize = size;
        settings.Save();
        if (galleryVisible) ShowGalleryPage();
    }

    private async void CopySelected_Click(object sender, RoutedEventArgs e)
    {
        if (selected.Count == 0) { StatusLabel.Text = "Seleziona almeno una foto."; return; }
        if (string.IsNullOrWhiteSpace(settings.DestinationFolder))
        {
            using var dialog = new Forms.FolderBrowserDialog { Description = "Scegli dove salvare le copie" };
            if (dialog.ShowDialog() != Forms.DialogResult.OK) return;
            settings.DestinationFolder = dialog.SelectedPath;
            settings.Save();
        }
        var chosen = files.Where(selected.Contains).ToArray();
        CopySelectedButton.IsEnabled = false;
        StatusLabel.Text = $"Controllo e copia di {chosen.Length} foto in corso...";
        var destination = settings.DestinationFolder;
        try
        {
            var result = await Task.Run(() =>
            {
                var copied = 0; var duplicates = 0; var failed = 0;
                foreach (var path in chosen)
                {
                    try { if (ImageFiles.CopyIfNew(path, destination).Duplicate) duplicates++; else copied++; }
                    catch { failed++; }
                }
                return (copied, duplicates, failed);
            });
            StatusLabel.Text = $"Copiate: {result.copied} · Duplicati saltati: {result.duplicates} · Errori: {result.failed}";
        }
        catch (Exception ex) { StatusLabel.Text = "Copia multipla non riuscita: " + ex.Message; }
        finally { CopySelectedButton.IsEnabled = true; }
    }
}
