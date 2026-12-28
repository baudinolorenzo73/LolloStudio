using System.Diagnostics;
using System.Text;

namespace ScreenAI;

internal sealed class VideoRecorder : IDisposable
{
    private Process? _process;
    private readonly StringBuilder _errors = new();
    private Task? _errorReader;
    public string? OutputPath { get; private set; }
    public bool IsRecording => _process is { HasExited: false };

    public void Start(AppSettings settings)
    {
        if (_process != null) throw new InvalidOperationException("Registrazione già avviata.");
        string ffmpeg = FindFfmpeg(settings.FfmpegPath);
        Rectangle bounds = settings.CaptureMode == "All" ? SystemInformation.VirtualScreen : Screen.FromPoint(Cursor.Position).Bounds;
        if (bounds.Width < 2 || bounds.Height < 2) throw new InvalidOperationException("Dimensioni schermo non valide.");
        string directory = Path.GetFullPath(settings.EffectiveVideoDirectory);
        Directory.CreateDirectory(directory);
        string path = Path.Combine(directory, $"ScreenAI_{DateTime.Now:yyyy-MM-dd_HH-mm-ss-fff}_{Guid.NewGuid():N}.mp4");
        var start = new ProcessStartInfo(ffmpeg)
        {
            UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardInput = true, RedirectStandardError = true
        };
        void Arg(string value) => start.ArgumentList.Add(value);
        Arg("-hide_banner"); Arg("-loglevel"); Arg("error"); Arg("-y");
        Arg("-f"); Arg("gdigrab"); Arg("-framerate"); Arg(Math.Clamp(settings.VideoFps, 1, 60).ToString());
        Arg("-draw_mouse"); Arg("1");
        Arg("-offset_x"); Arg(bounds.Left.ToString()); Arg("-offset_y"); Arg(bounds.Top.ToString());
        Arg("-video_size"); Arg($"{bounds.Width}x{bounds.Height}"); Arg("-i"); Arg("desktop");
        bool mic = !string.IsNullOrWhiteSpace(settings.VideoAudioDevice);
        bool systemAudio = !string.IsNullOrWhiteSpace(settings.VideoSystemAudioDevice);
        if (mic)
        {
            Arg("-f"); Arg("dshow"); Arg("-i"); Arg("audio=" + settings.VideoAudioDevice.Trim());
        }
        if (systemAudio)
        {
            Arg("-f"); Arg("dshow"); Arg("-i"); Arg("audio=" + settings.VideoSystemAudioDevice.Trim());
        }
        Arg("-map"); Arg("0:v:0");
        if (mic && systemAudio)
        {
            Arg("-filter_complex"); Arg("[1:a][2:a]amix=inputs=2:duration=longest[aout]");
            Arg("-map"); Arg("[aout]");
        }
        else if (mic || systemAudio) { Arg("-map"); Arg("1:a:0"); }
        if (mic || systemAudio) { Arg("-c:a"); Arg("aac"); Arg("-b:a"); Arg("128k"); }
        Arg("-c:v"); Arg("libx264"); Arg("-preset"); Arg("veryfast");
        Arg("-crf"); Arg(Math.Clamp(settings.VideoCrf, 18, 30).ToString());
        Arg("-pix_fmt"); Arg("yuv420p"); Arg("-vf"); Arg("pad=ceil(iw/2)*2:ceil(ih/2)*2");
        Arg("-movflags"); Arg("+faststart"); Arg(path);
        var process = new Process { StartInfo = start };
        try
        {
            if (!process.Start()) throw new IOException("FFmpeg non si è avviato.");
            _process = process;
            OutputPath = path;
            _errorReader = Task.Run(async () =>
            {
                string error = await process.StandardError.ReadToEndAsync();
                lock (_errors) _errors.Append(error);
            });
        }
        catch { process.Dispose(); throw; }
    }

    public async Task<string> StopAsync()
    {
        var process = _process ?? throw new InvalidOperationException("Nessuna registrazione avviata.");
        if (!process.HasExited)
        {
            try { await process.StandardInput.WriteLineAsync("q"); process.StandardInput.Close(); }
            catch (IOException) { /* Processo già terminato. */ }
            using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(30));
            try { await process.WaitForExitAsync(timeout.Token); }
            catch (OperationCanceledException)
            {
                process.Kill(entireProcessTree: true);
                await process.WaitForExitAsync();
                throw new IOException("FFmpeg non ha concluso il file entro 30 secondi. Controlla il video prima di usarlo.");
            }
        }
        if (_errorReader != null) await _errorReader;
        int exitCode = process.ExitCode;
        string path = OutputPath!;
        process.Dispose();
        _process = null;
        OutputPath = null;
        if (exitCode != 0 || !File.Exists(path) || new FileInfo(path).Length == 0)
        {
            string details;
            lock (_errors) details = _errors.ToString();
            throw new IOException("Registrazione non riuscita: " + details.Trim());
        }
        return path;
    }

    private static string FindFfmpeg(string configured)
    {
        string local = Path.Combine(AppContext.BaseDirectory, "ffmpeg.exe");
        string candidate = string.IsNullOrWhiteSpace(configured) ? local : Path.GetFullPath(Environment.ExpandEnvironmentVariables(configured.Trim().Trim('"')));
        if (!File.Exists(candidate)) throw new FileNotFoundException("Indica ffmpeg.exe in Configurazione → Video oppure copialo accanto a ScreenAI.exe.", candidate);
        return candidate;
    }

    public void Dispose()
    {
        if (_process is { HasExited: false })
        {
            try { _process.Kill(entireProcessTree: true); } catch { }
        }
        _process?.Dispose();
    }
}
