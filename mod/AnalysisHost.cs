using System.Diagnostics;

namespace Sts2Headless;

internal sealed class AnalysisHost
{
    private readonly string modDirectory;
    private readonly string session;
    private Process? worker;
    private long retryAfter;

    public AnalysisHost(string modDirectory, string session)
    {
        this.modDirectory = modDirectory;
        this.session = session;
    }

    public string? EnsureRunning()
    {
        if (worker is { HasExited: false }) return null;
        long now = Environment.TickCount64;
        if (worker != null)
        {
            // A character change may require another AlphaDefect protocol.
            bool switching = worker.ExitCode == 42;
            worker.Dispose();
            worker = null;
            retryAfter = switching ? now : now + 5000;
        }
        if (now < retryAfter) return "분석기 다시 연결 중";
        try
        {
            string root = File.ReadAllText(Path.Combine(modDirectory, ".lab-install")).Trim();
            if (!Path.IsPathFullyQualified(root) || root.StartsWith(@"\\"))
                throw new IOException("Invalid SpireLab installation directory");
            string python = Path.Combine(root, ".venv", "Scripts", "pythonw.exe");
            string script = Path.Combine(root, "overlay.py");
            if (!File.Exists(python) || !File.Exists(script))
                throw new IOException("SpireLab runtime missing");
            var start = new ProcessStartInfo(python)
            {
                WorkingDirectory = root,
                CreateNoWindow = true,
                UseShellExecute = false,
                ArgumentList = { "-E", "-s", "-X", "utf8", script, "--game", Environment.ProcessId.ToString(), session }
            };
            worker = Process.Start(start) ?? throw new IOException("SpireLab launch failed");
            return null;
        }
        catch (Exception ex)
        {
            retryAfter = now + 10000;
            Godot.GD.PushWarning("SpireLab: " + ex.Message);
            return "분석기 시작 실패 · SpireLab 설치 경로 확인";
        }
    }
}
