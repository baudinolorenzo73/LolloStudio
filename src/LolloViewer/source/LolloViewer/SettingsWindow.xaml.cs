using System.Diagnostics;
using System.Windows;
using System.Windows.Controls;
using Forms = System.Windows.Forms;

namespace LolloViewer;

public partial class SettingsWindow : Window
{
    private readonly ViewerSettings settings;
    private static readonly string[] Choices = { "Left", "Right", "Up", "Down", "S", "D", "A", "Space", "Enter", "F5" };
    public SettingsWindow(ViewerSettings settings)
    {
        InitializeComponent();
        this.settings = settings;
        SourceBox.Text = settings.SourceFolder;
        DestinationBox.Text = settings.DestinationFolder;
        foreach (var box in new[] { PreviousBox, NextBox, SaveBox })
            foreach (var choice in Choices) box.Items.Add(choice);
        PreviousBox.SelectedItem = settings.PreviousKey;
        NextBox.SelectedItem = settings.NextKey;
        SaveBox.SelectedItem = settings.SaveKey;
        OpenModeBox.SelectedIndex = settings.FitToWindow ? 0 : 1;
        ConfirmDeleteBox.IsChecked = settings.ConfirmDelete;
    }
    private static void Browse(System.Windows.Controls.TextBox box)
    {
        using var dialog = new Forms.FolderBrowserDialog { SelectedPath = box.Text };
        if (dialog.ShowDialog() == Forms.DialogResult.OK) box.Text = dialog.SelectedPath;
    }
    private void Source_Click(object sender, RoutedEventArgs e) => Browse(SourceBox);
    private void Destination_Click(object sender, RoutedEventArgs e) => Browse(DestinationBox);
    private void Cancel_Click(object sender, RoutedEventArgs e) => DialogResult = false;
    private void Codec_Click(object sender, RoutedEventArgs e)
    {
        try { Process.Start(new ProcessStartInfo("https://apps.microsoft.com/detail/9pmmsr1cgpwg") { UseShellExecute = true }); }
        catch (Exception ex) { ErrorLabel.Text = ex.Message; }
    }
    private void Save_Click(object sender, RoutedEventArgs e)
    {
        var keys = new[] { PreviousBox.SelectedItem as string, NextBox.SelectedItem as string, SaveBox.SelectedItem as string };
        if (keys.Any(string.IsNullOrWhiteSpace) || keys.Distinct().Count() != 3)
        { ErrorLabel.Text = "Scegli tre scorciatoie diverse."; return; }
        if (!string.IsNullOrWhiteSpace(SourceBox.Text) && !Directory.Exists(SourceBox.Text)) { ErrorLabel.Text = "La cartella immagini non esiste."; return; }
        if (!string.IsNullOrWhiteSpace(DestinationBox.Text) && !Directory.Exists(DestinationBox.Text))
        { ErrorLabel.Text = "La cartella delle copie non esiste."; return; }
        settings.SourceFolder = SourceBox.Text;
        settings.DestinationFolder = DestinationBox.Text;
        settings.PreviousKey = keys[0]!;
        settings.NextKey = keys[1]!;
        settings.SaveKey = keys[2]!;
        settings.FitToWindow = OpenModeBox.SelectedIndex == 0;
        settings.ConfirmDelete = ConfirmDeleteBox.IsChecked == true;
        try { settings.Save(); DialogResult = true; }
        catch (Exception ex) { ErrorLabel.Text = "Impossibile salvare: " + ex.Message; }
    }
}
