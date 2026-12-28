using System.IO.Compression;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text.RegularExpressions;

namespace ScreenAI;

internal static class FfmpegInstaller
{
    private static readonly Uri ArchiveUrl = new("https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip");
    private static readonly Uri ChecksumUrl = new("https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip.sha256");

    public static async Task<string> InstallAsync(IProgress<int> progress, CancellationToken cancellationToken)
    {
        string destinationDirectory = Path.Combine(AppSettings.DataDirectory, "tools");
        Directory.CreateDirectory(destinationDirectory);
        string destination = Path.Combine(destinationDirectory, "ffmpeg.exe");
        if (File.Exists(destination)) return destination;

        string archivePath = Path.Combine(Path.GetTempPath(), "ScreenAI-FFmpeg-" + Guid.NewGuid().ToString("N") + ".zip");
        string temporaryExe = Path.Combine(destinationDirectory, "ffmpeg-" + Guid.NewGuid().ToString("N") + ".tmp");
        try
        {
            using var client = new HttpClient { Timeout = TimeSpan.FromMinutes(15) };
            string checksum = await client.GetStringAsync(ChecksumUrl, cancellationToken);
            Match match = Regex.Match(checksum, @"\b[a-fA-F0-9]{64}\b");
            if (!match.Success) throw new InvalidDataException("Checksum SHA-256 non disponibile: installazione interrotta.");

            using (var response = await client.GetAsync(ArchiveUrl, HttpCompletionOption.ResponseHeadersRead, cancellationToken))
            {
                response.EnsureSuccessStatusCode();
                long? total = response.Content.Headers.ContentLength;
                await using var remote = await response.Content.ReadAsStreamAsync(cancellationToken);
                await using var local = new FileStream(archivePath, FileMode.CreateNew, FileAccess.Write, FileShare.None, 81920, true);
                byte[] buffer = new byte[81920];
                long received = 0;
                int count;
                while ((count = await remote.ReadAsync(buffer, cancellationToken)) > 0)
                {
                    await local.WriteAsync(buffer.AsMemory(0, count), cancellationToken);
                    received += count;
                    if (total > 0) progress.Report((int)Math.Min(90, received * 90 / total.Value));
                }
            }
            await using (var stream = File.OpenRead(archivePath))
            {
                string actual = Convert.ToHexString(await SHA256.HashDataAsync(stream, cancellationToken));
                if (!actual.Equals(match.Value, StringComparison.OrdinalIgnoreCase))
                    throw new InvalidDataException("SHA-256 diverso da quello pubblicato: file non installato.");
            }
            progress.Report(93);
            using (var archive = ZipFile.OpenRead(archivePath))
            {
                var executable = archive.Entries.SingleOrDefault(e => e.FullName.Replace('\\', '/').EndsWith("/bin/ffmpeg.exe", StringComparison.OrdinalIgnoreCase));
                if (executable == null || executable.Length == 0) throw new InvalidDataException("ffmpeg.exe non trovato nell'archivio verificato.");
                await using var source = executable.Open();
                await using var target = new FileStream(temporaryExe, FileMode.CreateNew, FileAccess.Write, FileShare.None, 81920, true);
                await source.CopyToAsync(target, cancellationToken);
            }
            cancellationToken.ThrowIfCancellationRequested();
            File.Move(temporaryExe, destination, overwrite: false);
            progress.Report(100);
            return destination;
        }
        finally
        {
            if (File.Exists(archivePath)) File.Delete(archivePath);
            if (File.Exists(temporaryExe)) File.Delete(temporaryExe);
        }
    }
}
