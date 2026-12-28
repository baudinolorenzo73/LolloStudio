using System.Diagnostics;
using System.IO.Compression;
using System.Reflection;

internal static class Program
{
    [STAThread]
    private static int Main()
    {
        ApplicationConfiguration.Initialize();
        if (MessageBox.Show("Installare LolloStudio per questo utente?", "LolloStudio",
                MessageBoxButtons.OKCancel, MessageBoxIcon.Question) != DialogResult.OK)
            return 0;

        string staging = Path.Combine(Path.GetTempPath(), "LolloStudio-" + Guid.NewGuid().ToString("N"));
        try
        {
            using (var payload = Assembly.GetExecutingAssembly().GetManifestResourceStream("LolloStudio.Payload.zip")
                ?? throw new InvalidOperationException("Pacchetto di installazione mancante."))
            using (var zip = new ZipArchive(payload, ZipArchiveMode.Read))
                zip.ExtractToDirectory(staging);

            string powershell = Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe");
            var start = new ProcessStartInfo(powershell) { UseShellExecute = false, WorkingDirectory = staging };
            foreach (string argument in new[] { "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                         "-File", Path.Combine(staging, "Install.ps1"), "-NoDefaultApps" })
                start.ArgumentList.Add(argument);

            using var installer = Process.Start(start) ?? throw new InvalidOperationException("Installazione non avviata.");
            installer.WaitForExit();
            if (installer.ExitCode != 0)
                throw new InvalidOperationException($"Installazione interrotta (codice {installer.ExitCode}). Chiudi i moduli LolloStudio prima di riprovare.");

            MessageBox.Show("LolloStudio è installato. Per scegliere LolloViewer come visualizzatore predefinito, apri App predefinite dal launcher.",
                "LolloStudio", MessageBoxButtons.OK, MessageBoxIcon.Information);
            return 0;
        }
        catch (Exception ex)
        {
            MessageBox.Show(ex.Message, "Installazione LolloStudio", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
        finally
        {
            try { if (Directory.Exists(staging)) Directory.Delete(staging, recursive: true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }
}
