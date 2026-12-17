$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$target = Join-Path $root '符卡单词簿.exe'
$icon = Join-Path $root 'assets\icon.ico'
$programs = [Environment]::GetFolderPath('Programs')
$link = Join-Path $programs '符卡单词簿.lnk'
$appId = 'Shinichi.SpellCardLexicon'

if (-not (Test-Path -LiteralPath $target)) { exit 2 }

$protocolKey = 'HKCU:\Software\Classes\spellcard-lexicon'
$commandKey = Join-Path $protocolKey 'shell\open\command'
$expectedCommand = "`"$target`" --review `"%1`""

$shortcutOk = $false
if (Test-Path -LiteralPath $link) {
    try {
        $shell = New-Object -ComObject WScript.Shell
        $shortcut = $shell.CreateShortcut($link)
        if ($shortcut.TargetPath -eq $target) { $shortcutOk = $true }
    } catch { }
}

$protocolOk = $false
if (Test-Path -LiteralPath $commandKey) {
    try {
        $command = (Get-Item -LiteralPath $commandKey).GetValue('')
        if ($command -eq $expectedCommand) { $protocolOk = $true }
    } catch { }
}

# 快捷方式与协议都已就绪时，不编译 C#、不改系统状态。
if ($shortcutOk -and $protocolOk) { exit 0 }

if (-not $shortcutOk) {
$source = @'
using System;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Text;

namespace SclToast {
    [ComImport, Guid("00021401-0000-0000-C000-000000000046")]
    public class ShellLink {}

    [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown),
     Guid("000214F9-0000-0000-C000-000000000046")]
    public interface IShellLinkW {
        void GetPath(out IntPtr pszFile, int cchMaxPath, out IntPtr pfd, uint fFlags);
        void GetIDList(out IntPtr ppidl);
        void SetIDList(IntPtr pidl);
        void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszName, int cchMaxName);
        void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string pszName);
        void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszDir, int cchMaxPath);
        void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string pszDir);
        void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszArgs, int cchMaxPath);
        void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string pszArgs);
        void GetHotkey(out short pwHotkey);
        void SetHotkey(short wHotkey);
        void GetShowCmd(out int piShowCmd);
        void SetShowCmd(int iShowCmd);
        void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszIconPath, int cchIconPath, out int piIcon);
        void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string pszIconPath, int iIcon);
        void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string pszPathRel, int dwReserved);
        void Resolve(IntPtr hwnd, uint fFlags);
        void SetPath([MarshalAs(UnmanagedType.LPWStr)] string pszFile);
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct PROPERTYKEY {
        public Guid fmtid;
        public uint pid;
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct PROPVARIANT {
        public ushort vt;
        public ushort r1;
        public ushort r2;
        public ushort r3;
        public IntPtr p;
        public IntPtr p2;
    }

    [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown),
     Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")]
    public interface IPropertyStore {
        [PreserveSig] int GetCount(out uint cProps);
        [PreserveSig] int GetAt(uint iProp, out PROPERTYKEY pkey);
        [PreserveSig] int GetValue(ref PROPERTYKEY key, out PROPVARIANT pv);
        [PreserveSig] int SetValue(ref PROPERTYKEY key, ref PROPVARIANT pv);
        [PreserveSig] int Commit();
    }

    public static class Shortcut {
        public static void Create(string linkPath, string target, string workingDir,
                                  string iconPath, string description, string appId) {
            var link = (IShellLinkW)new ShellLink();
            link.SetPath(target);
            link.SetWorkingDirectory(workingDir);
            link.SetIconLocation(iconPath, 0);
            link.SetDescription(description);
            link.SetArguments("");
            var key = new PROPERTYKEY {
                fmtid = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"),
                pid = 5
            };
            var pv = new PROPVARIANT {
                vt = 31, r1 = 0, r2 = 0, r3 = 0,
                p = Marshal.StringToCoTaskMemUni(appId), p2 = IntPtr.Zero
            };
            try {
                var store = (IPropertyStore)link;
                int hr = store.SetValue(ref key, ref pv);
                if (hr != 0) throw new COMException("SetValue failed", hr);
                hr = store.Commit();
                if (hr != 0) throw new COMException("Commit failed", hr);
            } finally {
                Marshal.FreeCoTaskMem(pv.p);
            }
            ((IPersistFile)link).Save(linkPath, true);
        }
    }
}
'@

Add-Type -TypeDefinition $source -Language CSharp
[SclToast.Shortcut]::Create(
    $link, $target, $root, $icon, '符卡单词簿', $appId)
}

if (-not $protocolOk) {
    New-Item -Path $protocolKey -Force | Out-Null
    Set-ItemProperty -Path $protocolKey -Name 'URL Protocol' -Value ''
    New-Item -Path $commandKey -Force | Out-Null
    Set-Item -Path $commandKey -Value $expectedCommand
}
