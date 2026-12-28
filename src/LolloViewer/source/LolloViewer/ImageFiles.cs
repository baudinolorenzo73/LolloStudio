namespace LolloViewer;

public readonly record struct CopyResult(string? Path, bool Duplicate);

public static class ImageFiles
{
    private static readonly HashSet<string> Extensions = new(StringComparer.OrdinalIgnoreCase)
    { ".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".heif", ".gif", ".ico", ".avif", ".dng", ".cr2", ".cr3", ".nef", ".arw", ".raf", ".rw2", ".orf", ".sr2", ".pef" };

    public static IReadOnlyList<string> SupportedExtensions => Extensions.OrderBy(x => x).ToArray();
    public static IReadOnlyList<string> InFolder(string folder)
    {
        if (!Directory.Exists(folder)) return Array.Empty<string>();
        return Directory.EnumerateFiles(folder)
            .Where(p => Extensions.Contains(Path.GetExtension(p)))
            .OrderBy(p => Path.GetFileName(p), StringComparer.CurrentCultureIgnoreCase)
            .ToArray();
    }

    public static string CopyWithoutOverwrite(string source, string destinationFolder)
    {
        if (!File.Exists(source)) throw new FileNotFoundException("Immagine originale non trovata.", source);
        if (string.IsNullOrWhiteSpace(destinationFolder)) throw new ArgumentException("Scegli una cartella di destinazione.");
        var targetFolder = Path.GetFullPath(destinationFolder);
        Directory.CreateDirectory(targetFolder);
        var name = Path.GetFileNameWithoutExtension(source);
        var extension = Path.GetExtension(source);
        for (var suffix = 0; suffix < 100000; suffix++)
        {
            var filename = suffix == 0 ? name + extension : $"{name} ({suffix}){extension}";
            var target = Path.Combine(targetFolder, filename);
            FileStream output;
            try
            {
                output = new FileStream(target, FileMode.CreateNew, FileAccess.Write, FileShare.None);
            }
            catch (IOException) when (File.Exists(target)) { continue; }
            try
            {
                using (output)
                using (var input = new FileStream(source, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
                input.CopyTo(output);
                return target;
            }
            catch
            {
                output.Dispose();
                File.Delete(target);
                throw;
            }
        }
        throw new IOException("Impossibile trovare un nome libero nella cartella di destinazione.");
    }

    public static CopyResult CopyIfNew(string source, string destinationFolder)
    {
        if (!File.Exists(source)) throw new FileNotFoundException("Immagine originale non trovata.", source);
        if (string.IsNullOrWhiteSpace(destinationFolder)) throw new ArgumentException("Scegli una cartella di destinazione.");
        var targetFolder = Path.GetFullPath(destinationFolder);
        Directory.CreateDirectory(targetFolder);
        var size = new FileInfo(source).Length;
        byte[]? sourceHash = null;
        foreach (var candidate in Directory.EnumerateFiles(targetFolder))
        {
            if (new FileInfo(candidate).Length != size) continue;
            sourceHash ??= Hash(source);
            if (sourceHash.AsSpan().SequenceEqual(Hash(candidate))) return new CopyResult(null, true);
        }
        return new CopyResult(CopyWithoutOverwrite(source, targetFolder), false);
    }

    private static byte[] Hash(string file)
    {
        using var stream = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
        return System.Security.Cryptography.SHA256.HashData(stream);
    }
}
