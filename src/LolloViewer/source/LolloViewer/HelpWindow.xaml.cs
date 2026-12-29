using System.Windows;

namespace LolloViewer;

public partial class HelpWindow : Window
{
    internal HelpWindow(ViewerSettings settings)
    {
        InitializeComponent();
        NavigationKeys.Text = $"Foto precedente: {settings.PreviousKey}   ·   Foto successiva: {settings.NextKey}";
        CopyKey.Text = $"Salva copia: {settings.SaveKey}. La copia viene salvata nella cartella di destinazione.";
    }
}
