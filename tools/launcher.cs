using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

[assembly: System.Reflection.AssemblyTitle("符卡 Codex")]
[assembly: System.Reflection.AssemblyDescription("符卡 Codex · 两册秘典，一页一页翻开")]
[assembly: System.Reflection.AssemblyProduct("符卡 Codex")]
[assembly: System.Reflection.AssemblyCompany("Shinichi, Fastrof & 会哈气の祥")]
[assembly: System.Reflection.AssemblyVersion("2.0.0.0")]
[assembly: System.Reflection.AssemblyFileVersion("2.0.0.0")]

class Launcher
{
    [STAThread]
    static void Main()
    {
        string dir = Path.GetDirectoryName(Application.ExecutablePath);

        // 根目录测试启动器优先启动 PyInstaller 打包版。
        string packaged = Path.Combine(dir, @"dist\SpellCardCodex\SpellCardCodex.exe");
        if (File.Exists(packaged))
        {
            try
            {
                ProcessStartInfo info = new ProcessStartInfo(packaged);
                info.WorkingDirectory = Path.GetDirectoryName(packaged);
                info.UseShellExecute = true;
                Process.Start(info);
                return;
            }
            catch
            {
                // 打包版启动失败时退回源码入口。
            }
        }

        string app = Path.Combine(dir, "codex.pyw");
        if (!File.Exists(app))
        {
            Show("找不到 dist\\SpellCardCodex\\SpellCardCodex.exe 或 codex.pyw。\n\n请把本启动器放在 SpellCard_Codex 项目根目录，并先完成构建。", "符卡 Codex");
            return;
        }

        string pyw = FindPythonw(dir);
        if (pyw == null)
        {
            DialogResult r = MessageBox.Show(
                "没有找到 Python。\n\n请先安装 Python 3.10 或更高版本（安装时勾选 Add python.exe to PATH），然后重新运行本程序。\n\n要现在打开下载页面吗？",
                "符卡 Codex", MessageBoxButtons.YesNo, MessageBoxIcon.Warning);
            if (r == DialogResult.Yes)
            {
                try { Process.Start("https://www.python.org/downloads/"); }
                catch { }
            }
            return;
        }

        try
        {
            ProcessStartInfo psi = new ProcessStartInfo(pyw);
            psi.Arguments = "\"" + app + "\"";
            psi.WorkingDirectory = dir;
            psi.UseShellExecute = false;
            psi.CreateNoWindow = true;
            Process.Start(psi);
        }
        catch (Exception ex)
        {
            Show("启动失败：" + ex.Message, "符卡 Codex");
        }
    }

    static string FindPythonw(string dir)
    {
        string local = Path.Combine(dir, "pythonw.exe");
        if (File.Exists(local)) return local;

        string path = Environment.GetEnvironmentVariable("PATH");
        if (!String.IsNullOrEmpty(path))
        {
            foreach (string p in path.Split(';'))
            {
                if (p.Trim().Length == 0) continue;
                try
                {
                    string cand = Path.Combine(p.Trim(), "pythonw.exe");
                    if (File.Exists(cand)) return cand;
                }
                catch { }
            }
        }

        string la = Environment.GetEnvironmentVariable("LOCALAPPDATA");
        if (!String.IsNullOrEmpty(la))
        {
            string root = Path.Combine(la, "Programs", "Python");
            try
            {
                if (Directory.Exists(root))
                {
                    string best = null;
                    foreach (string d in Directory.GetDirectories(root))
                    {
                        string cand = Path.Combine(d, "pythonw.exe");
                        if (File.Exists(cand)) best = cand;
                    }
                    if (best != null) return best;
                }
            }
            catch { }
        }

        string[] roots = new string[] { @"SOFTWARE\Python\PythonCore", @"SOFTWARE\WOW6432Node\Python\PythonCore" };
        Microsoft.Win32.RegistryKey[] hives = new Microsoft.Win32.RegistryKey[] { Microsoft.Win32.Registry.CurrentUser, Microsoft.Win32.Registry.LocalMachine };
        foreach (Microsoft.Win32.RegistryKey hive in hives)
        {
            foreach (string r in roots)
            {
                try
                {
                    using (Microsoft.Win32.RegistryKey k = hive.OpenSubKey(r))
                    {
                        if (k == null) continue;
                        foreach (string ver in k.GetSubKeyNames())
                        {
                            using (Microsoft.Win32.RegistryKey ip = k.OpenSubKey(ver + @"\InstallPath"))
                            {
                                if (ip == null) continue;
                                string exe = ip.GetValue("ExecutablePath") as string;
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

    static void Show(string text, string title)
    {
        MessageBox.Show(text, title, MessageBoxButtons.OK, MessageBoxIcon.Error);
    }
}
