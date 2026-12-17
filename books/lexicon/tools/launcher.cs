using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: System.Reflection.AssemblyTitle("符卡单词簿")]
[assembly: System.Reflection.AssemblyDescription("符卡单词簿 · 抽符 · 记词 · 收卷")]
[assembly: System.Reflection.AssemblyProduct("符卡单词簿")]
[assembly: System.Reflection.AssemblyCompany("SpellCard Lexicon")]
[assembly: System.Reflection.AssemblyVersion("0.2.0.0")]
[assembly: System.Reflection.AssemblyFileVersion("0.2.0.0")]

class Launcher
{
    [STAThread]
    static void Main()
    {
        string dir = Path.GetDirectoryName(Application.ExecutablePath);
        string[] args = Environment.GetCommandLineArgs();

        // 和符卡作业簿的启动器一样：如果以后放了一个独立的词书 exe，就优先启动它。
        // 当前版本没有这个文件，会直接走下面的 Python 源码启动方式。
        string bundled = Path.Combine(dir, "SpellCardLexicon.exe");
        if (File.Exists(bundled))
        {
            try
            {
                ProcessStartInfo bundledInfo = new ProcessStartInfo(bundled);
                bundledInfo.Arguments = BuildArguments(args, 1);
                Process.Start(bundledInfo);
                return;
            }
            catch
            {
                // 启动失败时继续尝试源码方式。
            }
        }

        string app = Path.Combine(dir, "app.pyw");
        if (!File.Exists(app))
        {
            Show("找不到 app.pyw，请把本程序和 app.pyw 放在同一个文件夹里。", "符卡单词簿");
            return;
        }

        string pythonw = FindPythonw(dir);
        if (pythonw == null)
        {
            DialogResult answer = MessageBox.Show(
                "没有找到 Python。\n\n请先安装 Python 3.10 或更高版本，安装时勾选 Add python.exe to PATH，然后重新运行本程序。\n\n要现在打开下载页面吗？",
                "符卡单词簿", MessageBoxButtons.YesNo, MessageBoxIcon.Warning);
            if (answer == DialogResult.Yes)
            {
                try { Process.Start("https://www.python.org/downloads/"); }
                catch { }
            }
            return;
        }

        try
        {
            ProcessStartInfo info = new ProcessStartInfo(pythonw);
            info.Arguments = "\"" + app + "\"" + BuildArguments(args, 1);
            info.WorkingDirectory = dir;
            info.UseShellExecute = false;
            info.CreateNoWindow = true;
            Process.Start(info);
        }
        catch (Exception error)
        {
            Show("启动失败：" + error.Message, "符卡单词簿");
        }
    }

    static string FindPythonw(string dir)
    {
        string local = Path.Combine(dir, "pythonw.exe");
        if (File.Exists(local)) return local;

        string path = Environment.GetEnvironmentVariable("PATH");
        if (!String.IsNullOrEmpty(path))
        {
            foreach (string folder in path.Split(';'))
            {
                if (folder.Trim().Length == 0) continue;
                try
                {
                    string candidate = Path.Combine(folder.Trim(), "pythonw.exe");
                    if (File.Exists(candidate)) return candidate;
                }
                catch { }
            }
        }

        string localAppData = Environment.GetEnvironmentVariable("LOCALAPPDATA");
        if (!String.IsNullOrEmpty(localAppData))
        {
            string root = Path.Combine(localAppData, "Programs", "Python");
            try
            {
                if (Directory.Exists(root))
                {
                    string best = null;
                    foreach (string folder in Directory.GetDirectories(root))
                    {
                        string candidate = Path.Combine(folder, "pythonw.exe");
                        if (File.Exists(candidate)) best = candidate;
                    }
                    if (best != null) return best;
                }
            }
            catch { }
        }

        string[] roots = new string[]
        {
            @"SOFTWARE\Python\PythonCore",
            @"SOFTWARE\WOW6432Node\Python\PythonCore"
        };
        RegistryKey[] hives = new RegistryKey[] { Registry.CurrentUser, Registry.LocalMachine };
        foreach (RegistryKey hive in hives)
        {
            foreach (string root in roots)
            {
                try
                {
                    using (RegistryKey key = hive.OpenSubKey(root))
                    {
                        if (key == null) continue;
                        foreach (string version in key.GetSubKeyNames())
                        {
                            using (RegistryKey install = key.OpenSubKey(version + @"\InstallPath"))
                            {
                                if (install == null) continue;
                                string exe = install.GetValue("ExecutablePath") as string;
                                if (!String.IsNullOrEmpty(exe) && File.Exists(exe))
                                {
                                    string pyw = Path.Combine(Path.GetDirectoryName(exe), "pythonw.exe");
                                    if (File.Exists(pyw)) return pyw;
                                    return exe;
                                }
                            }
                        }
                    }
                }
                catch { }
            }
        }
        return null;
    }

    static string BuildArguments(string[] args, int start)
    {
        StringBuilder builder = new StringBuilder();
        for (int i = start; i < args.Length; i++)
        {
            builder.Append(" \"");
            builder.Append(args[i].Replace("\"", "\\\""));
            builder.Append("\"");
        }
        return builder.ToString();
    }

    static void Show(string text, string title)
    {
        MessageBox.Show(text, title, MessageBoxButtons.OK, MessageBoxIcon.Error);
    }
}
