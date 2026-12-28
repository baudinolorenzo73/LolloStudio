using System.Threading;

namespace ScreenAI;

internal static class Program
{
    private const string MutexName = "Local\\ScreenAI_9B96A723_9248_4BD0_A8F6_495521A0A4E0";
    private const string SettingsEventName = MutexName + "_Settings";

    [STAThread]
    private static void Main(string[] args)
    {
        bool openSettings = args.Contains("--settings");
        using var settingsRequested = new EventWaitHandle(false, EventResetMode.AutoReset, SettingsEventName);
        using var mutex = new Mutex(true, MutexName, out bool firstInstance);
        if (!firstInstance)
        {
            if (openSettings) settingsRequested.Set();
            else if (!args.Contains("--startup"))
                MessageBox.Show("ScreenAI è già in esecuzione nell’area di notifica.", "ScreenAI",
                    MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }

        ApplicationConfiguration.Initialize();
        using var form = new MainForm();
        RegisteredWaitHandle? listener = null;
        form.Shown += (_, _) =>
        {
            listener = ThreadPool.RegisterWaitForSingleObject(settingsRequested, (_, _) => form.RequestSettings(),
                null, Timeout.Infinite, executeOnlyOnce: false);
            if (openSettings) settingsRequested.Set();
        };
        try { Application.Run(form); }
        finally { listener?.Unregister(null); }
    }
}
