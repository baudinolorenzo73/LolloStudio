using System.Text.Json;

namespace LolloViewer;

public sealed class ViewerSettings
{
    public string SourceFolder { get; set; } = "";
    public string DestinationFolder { get; set; } = "";
    public string PreviousKey { get; set; } = "Left";
    public string NextKey { get; set; } = "Right";
    public string SaveKey { get; set; } = "S";
    public bool ConfirmDelete { get; set; } = true;
    public bool FitToWindow { get; set; } = true;
    public int ThumbnailSize { get; set; } = 144;

    public static string SettingsPath => Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "LolloViewer", "settings.json");

    public static ViewerSettings Load()
    {
        try
        {
            if (File.Exists(SettingsPath))
                return JsonSerializer.Deserialize<ViewerSettings>(File.ReadAllText(SettingsPath)) ?? new();
        }
        catch (Exception) { /* A damaged settings file must not prevent startup. */ }
        return new();
    }

    public void Save()
    {
        var path = SettingsPath;
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        var temp = path + ".tmp";
        File.WriteAllText(temp, JsonSerializer.Serialize(this, new JsonSerializerOptions { WriteIndented = true }));
        File.Move(temp, path, true);
    }
}
