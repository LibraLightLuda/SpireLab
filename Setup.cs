using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Windows.Forms;

sealed class Setup : Form
{
    readonly Label title = new Label();
    readonly Label detail = new Label();
    readonly ProgressBar progress = new ProgressBar();
    readonly Button close = new Button();
    readonly Button overlayGuide = new Button();
    readonly Button trainingGuide = new Button();
    readonly string destination;
    readonly string log;
    readonly bool test, cpu;
    bool finished;
    volatile bool waitingForGame;

    Setup(string[] args)
    {
        test = args.Length >= 2 && args[0] == "--test";
        cpu = Array.IndexOf(args, "--cpu") >= 0;
        destination = test ? Path.GetFullPath(args[1]) :
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "SpireLabStudio");
        log = Path.Combine(Path.GetTempPath(), "SpireLab-install-" + Process.GetCurrentProcess().Id + ".log");
        Text = "SpireLab 0.4.1  ·  원클릭 설치";
        Font = new Font("Malgun Gothic", 10);
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(530, 226);
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        title.SetBounds(24, 22, 482, 36);
        title.Font = new Font(Font.FontFamily, 14, FontStyle.Bold);
        title.Text = "설치 준비 중";
        progress.SetBounds(25, 72, 480, 12);
        progress.Style = ProgressBarStyle.Marquee;
        detail.SetBounds(24, 100, 482, 76);
        detail.Text = "Steam 게임 폴더를 확인하고 필요한 파일을 설치합니다.";
        close.SetBounds(396, 178, 110, 34);
        close.Text = "닫기";
        close.Enabled = false;
        close.Click += delegate { Close(); };
        ConfigureGuide(overlayGuide, 24, "오버레이 가이드", "overlay.html");
        ConfigureGuide(trainingGuide, 174, "학습 가이드", "training.html");
        Controls.AddRange(new Control[]{title, progress, detail, overlayGuide, trainingGuide, close});
        FormClosing += delegate(object sender, FormClosingEventArgs e) {
            if (!finished && !waitingForGame && e.CloseReason == CloseReason.UserClosing) {
                e.Cancel = true;
                WindowState = FormWindowState.Minimized;
            }
        };
        Shown += delegate { ThreadPool.QueueUserWorkItem(delegate { Install(); }); };
    }

    void ConfigureGuide(Button button, int left, string label, string filename)
    {
        button.SetBounds(left, 178, 140, 34);
        button.Text = label;
        button.Visible = false;
        button.Click += delegate
        {
            string path = Path.Combine(destination, "guides", filename);
            try
            {
                Process.Start(new ProcessStartInfo(path) { UseShellExecute = true });
            }
            catch (Exception)
            {
                MessageBox.Show(this, "설치 폴더에서 가이드 파일을 여세요.\n" + path, "SpireLab");
            }
        };
    }

    void Status(string heading, string message)
    {
        BeginInvoke(new Action(delegate {
            title.Text = heading;
            detail.Text = message;
        }));
    }

    void Extract()
    {
        Directory.CreateDirectory(destination);
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("payload"))
        using (var zip = new ZipArchive(stream, ZipArchiveMode.Read))
        {
            foreach (var file in zip.Entries)
            {
                string path = Path.GetFullPath(Path.Combine(destination, file.FullName));
                if (!path.StartsWith(destination + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
                    throw new InvalidDataException("설치 파일 경로 오류");
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                file.ExtractToFile(path, true);
            }
        }
    }

    void Bootstrap()
    {
        var start = new ProcessStartInfo(Path.Combine(destination, "cpython", "python.exe"),
            "-I -X utf8 -u bootstrap.py" + (test ? " --test" : "") + (cpu ? " --cpu" : ""));
        start.WorkingDirectory = destination;
        start.UseShellExecute = false;
        start.CreateNoWindow = true;
        start.RedirectStandardOutput = start.RedirectStandardError = true;
        start.StandardOutputEncoding = start.StandardErrorEncoding = Encoding.UTF8;
        start.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
        using (var writer = new StreamWriter(log, false, Encoding.UTF8))
        using (var child = new Process { StartInfo = start })
        {
            writer.AutoFlush = true;
            string reason = "설치 기록을 확인한 뒤 다시 실행하세요.";
            DataReceivedEventHandler output = delegate(object sender, DataReceivedEventArgs e) {
                string line = e.Data;
                if (String.IsNullOrEmpty(line)) return;
                lock (writer) {
                    writer.WriteLine(line);
                    if (line.StartsWith("RuntimeError: ")) reason = line.Substring(14);
                    if (line.Length > 4 && line.Substring(1,3) == "/5 ")
                        Status(line.Trim(), "인터넷 속도와 PC 성능에 따라 몇 분 이상 걸릴 수 있습니다.\n" + destination);
                }
            };
            child.OutputDataReceived += output;
            child.ErrorDataReceived += output;
            child.Start();
            child.BeginOutputReadLine();
            child.BeginErrorReadLine();
            child.WaitForExit();
            if (child.ExitCode != 0) throw new Exception(reason);
        }
    }

    void Install()
    {
        int result = 1;
        try
        {
            if (test && Directory.Exists(destination)) throw new Exception("Use a new test directory");
            if (!test) {
                foreach (var game in Process.GetProcessesByName("SlayTheSpire2"))
                using (game) {
                    waitingForGame = true;
                    Status("게임 종료 대기 중", "플레이를 마친 뒤 게임을 종료하세요. 설치가 자동으로 이어집니다.");
                    game.WaitForExit();
                    waitingForGame = false;
                }
            }
            Status("설치 파일 준비 중", destination);
            Extract();
            Bootstrap();
            result = 0;
            Status("설치 완료", "Steam에서 게임을 실행하세요. 첫 실행 시 모드 메뉴에서 SpireLab을 켜고 재시작하면 다음부터 자동으로 동작합니다.\nSpireLab 단독 사용 시 일반 세이브를 사용합니다.");
        }
        catch (Exception ex)
        {
            File.AppendAllText(log, ex.ToString());
            Status("설치를 완료하지 못했습니다", ex.Message + "\n" + log);
        }
        BeginInvoke(new Action(delegate {
            Environment.ExitCode = result;
            finished = true;
            progress.Style = ProgressBarStyle.Continuous;
            progress.Value = result == 0 ? 100 : 0;
            overlayGuide.Visible = trainingGuide.Visible = result == 0;
            close.Enabled = true;
            if (test) Close();
        }));
    }

    [STAThread]
    static void Main(string[] args)
    {
        bool created;
        using (var guard = new Mutex(true, @"Local\SpireLab.OneClick.Install", out created))
        {
            if (!created) return;
            Application.EnableVisualStyles();
            Application.Run(new Setup(args));
        }
    }
}
